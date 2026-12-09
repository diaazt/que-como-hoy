"""Macros de una receta.

Para cada ingrediente: búsqueda híbrida en la tabla del USDA con su nombre en inglés
(embeddings + trigramas), y un LLM elige el alimento que corresponde en una sola consulta
para toda la receta. Los números los calcula el código, nunca el modelo.
"""

from __future__ import annotations

import psycopg
from pydantic import BaseModel

from app.llm.base import Embedder, LLMProvider
from app.matching.retrieve import rrf
from app.schemas import Ingredient, Macros, NutritionItem, NutritionResponse, Recipe

SOURCE = "USDA FoodData Central (SR Legacy)"

SYSTEM_PROMPT = """\
Para cada ingrediente de una receta te paso alimentos candidatos de la tabla del USDA.
Elegí el que mejor representa el ingrediente tal como se compra (crudo si se cocina en la
receta). Si no hay uno idéntico pero sí uno equivalente en nutrientes (misma comida,
otra variedad o corte parecido), elegilo. Devolvé fdc_id null solo si ninguno se parece.
Usá solo ids de la lista.
"""

FIELDS = ("kcal", "protein_g", "carbs_g", "fat_g", "fiber_g")


class FoodChoice(BaseModel):
    ingredient_index: int
    fdc_id: int | None


class FoodChoices(BaseModel):
    choices: list[FoodChoice]


def find_foods(
    conn: psycopg.Connection, query: str, embedding: list[float] | None, limit: int = 12
) -> list[tuple]:
    rankings = []
    if embedding is not None:
        rows = conn.execute(
            "SELECT fdc_id FROM foods WHERE embedding IS NOT NULL"
            " ORDER BY embedding <=> %s::vector LIMIT 30",
            (embedding,),
        ).fetchall()
        rankings.append([r[0] for r in rows])
    rows = conn.execute(
        "SELECT fdc_id FROM foods WHERE word_similarity(%s, lower(description)) > 0.3"
        " ORDER BY word_similarity(%s, lower(description)) DESC, length(description) LIMIT 30",
        (query.lower(), query.lower()),
    ).fetchall()
    rankings.append([r[0] for r in rows])
    # La tabla del USDA nombra de lo general a lo particular ("Lentils, raw"): priorizamos
    # los alimentos que empiezan con la primera palabra de la búsqueda.
    head = query.split(",")[0].strip().lower()
    if head:
        rows = conn.execute(
            "SELECT fdc_id FROM foods WHERE lower(description) LIKE %s"
            " ORDER BY similarity(lower(description), %s) DESC LIMIT 30",
            (head + "%", query.lower()),
        ).fetchall()
        rankings.append([r[0] for r in rows])
    ids = rrf(rankings)[:limit]
    if not ids:
        return []
    rows = conn.execute(
        f"SELECT fdc_id, description, {', '.join(FIELDS)} FROM foods WHERE fdc_id = ANY(%s)",
        (ids,),
    ).fetchall()
    by_id = {r[0]: r for r in rows}
    return [by_id[i] for i in ids if i in by_id]


def _format(ingredients: list[Ingredient], candidates: list[list[tuple]]) -> str:
    lines = []
    for i, (ing, cands) in enumerate(zip(ingredients, candidates, strict=True)):
        lines.append(f"[{i}] {ing.name} ({ing.name_en}), {ing.grams:g} g")
        lines.extend(f"    - fdc_id={c[0]} | {c[1]}" for c in cands)
        if not cands:
            lines.append("    (sin candidatos)")
    return "\n".join(lines)


def _scale(row: tuple, grams: float) -> Macros:
    values = dict(zip(FIELDS, row[2:], strict=True))
    return Macros(**{k: round(v * grams / 100, 1) for k, v in values.items()})


def _sum(items: list[Macros], divisor: float = 1) -> Macros:
    return Macros(**{k: round(sum(getattr(m, k) for m in items) / divisor, 1) for k in FIELDS})


def compute_nutrition(
    conn: psycopg.Connection, llm: LLMProvider, embedder: Embedder | None, recipe: Recipe
) -> NutritionResponse:
    ingredients = [i for i in recipe.ingredients if i.grams > 0]
    queries = [i.name_en or i.name for i in ingredients]
    embeddings = embedder.embed(queries) if embedder and queries else [None] * len(queries)
    candidates = [find_foods(conn, q, e) for q, e in zip(queries, embeddings, strict=True)]

    chosen: list[tuple | None] = [None] * len(ingredients)
    if any(candidates):
        result = llm.generate_structured(
            system=SYSTEM_PROMPT, user=_format(ingredients, candidates), schema=FoodChoices
        )
        for choice in result.choices:
            idx = choice.ingredient_index
            if 0 <= idx < len(ingredients) and choice.fdc_id is not None:
                chosen[idx] = next((c for c in candidates[idx] if c[0] == choice.fdc_id), None)

    items, unmatched = [], []
    for ing, row in zip(ingredients, chosen, strict=True):
        if row is None:
            unmatched.append(ing.name)
            continue
        items.append(
            NutritionItem(
                ingredient=ing.name,
                grams=ing.grams,
                food=row[1],
                fdc_id=row[0],
                macros=_scale(row, ing.grams),
            )
        )
    unmatched += [i.name for i in recipe.ingredients if i.grams <= 0]
    total = _sum([i.macros for i in items])
    return NutritionResponse(
        per_serving=_sum([i.macros for i in items], max(recipe.servings, 1)),
        total=total,
        items=items,
        unmatched=unmatched,
        source=SOURCE,
    )
