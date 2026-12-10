"""Macros de una receta.

Para cada ingrediente: búsqueda híbrida en la tabla del USDA con su nombre en inglés
(embeddings + trigramas), y un LLM elige el alimento que corresponde en una sola consulta
para toda la receta. Los números los calcula el código, nunca el modelo.

Lo que el modelo eligió para cada ingrediente se guarda (`nutrition_memory`): la próxima
receta con "onions, raw" ya sabe qué alimento es y solo pregunta por los nuevos.
"""

from __future__ import annotations

import psycopg
from pydantic import BaseModel

from app import catalog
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

# Cambiar si cambia el prompt o la tabla de alimentos, así se vuelve a elegir.
MEMORY_VERSION = 1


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


def _memory_key(ing: Ingredient) -> str:
    return " ".join((ing.name_en or ing.name).lower().split())


def _ensure_memory(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS nutrition_memory (
            query   text NOT NULL,
            version integer NOT NULL,
            fdc_id  integer,  -- NULL = el modelo dijo que ninguno se parece
            PRIMARY KEY (query, version)
        )
        """
    )


def _remembered(conn: psycopg.Connection, keys: list[str]) -> dict[str, tuple | None]:
    """Lo ya elegido antes: query -> fila del alimento (o None si no había ninguno)."""
    _ensure_memory(conn)
    rows = conn.execute(
        "SELECT query, fdc_id FROM nutrition_memory WHERE query = ANY(%s) AND version = %s",
        (keys, MEMORY_VERSION),
    ).fetchall()
    ids = [r[1] for r in rows if r[1] is not None]
    foods = {
        f[0]: f
        for f in conn.execute(
            f"SELECT fdc_id, description, {', '.join(FIELDS)} FROM foods WHERE fdc_id = ANY(%s)",
            (ids,),
        ).fetchall()
    }
    out: dict[str, tuple | None] = {}
    for query, fdc_id in rows:
        if fdc_id is None:
            out[query] = None
        elif fdc_id in foods:
            out[query] = foods[fdc_id]
    return out


def _remember(conn: psycopg.Connection, choices: dict[str, int | None]) -> None:
    for query, fdc_id in choices.items():
        conn.execute(
            "INSERT INTO nutrition_memory (query, version, fdc_id) VALUES (%s, %s, %s)"
            " ON CONFLICT DO NOTHING",
            (query, MEMORY_VERSION, fdc_id),
        )
    conn.commit()


def compute_nutrition(
    conn: psycopg.Connection, llm: LLMProvider, embedder: Embedder | None, recipe: Recipe
) -> NutritionResponse:
    ingredients = [i for i in recipe.ingredients if i.grams > 0]
    keys = [_memory_key(i) for i in ingredients]
    known = _remembered(conn, keys)
    # Los del catálogo ya traen su alimento del USDA: ni embeddings ni modelo.
    fixed = {
        k: rules.fdc_id
        for k, ing in zip(keys, ingredients, strict=True)
        if (rules := catalog.ingredient(ing.name)) is not None and rules.fdc_id is not None
    }
    if fixed:
        rows = conn.execute(
            f"SELECT fdc_id, description, {', '.join(FIELDS)} FROM foods WHERE fdc_id = ANY(%s)",
            (list(fixed.values()),),
        ).fetchall()
        by_id = {r[0]: r for r in rows}
        known.update({k: by_id[f] for k, f in fixed.items() if f in by_id})
    chosen: list[tuple | None] = [known.get(k) for k in keys]

    # Solo los ingredientes que nunca se eligieron van a embeddings y al modelo.
    new = [i for i, k in enumerate(keys) if k not in known]
    queries = [ingredients[i].name_en or ingredients[i].name for i in new]
    embeddings = embedder.embed(queries) if embedder and queries else [None] * len(queries)
    candidates = [find_foods(conn, q, e) for q, e in zip(queries, embeddings, strict=True)]
    if any(candidates):
        result = llm.generate_structured(
            system=SYSTEM_PROMPT,
            user=_format([ingredients[i] for i in new], candidates),
            schema=FoodChoices,
        )
        picks: dict[str, int | None] = {}
        for choice in result.choices:
            pos = choice.ingredient_index
            if not 0 <= pos < len(new) or not candidates[pos]:
                continue
            row = next((c for c in candidates[pos] if c[0] == choice.fdc_id), None)
            chosen[new[pos]] = row
            picks[keys[new[pos]]] = row[0] if row else None
        _remember(conn, picks)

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
