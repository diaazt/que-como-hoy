"""Evaluación de candidatos con un LLM y elección según la preferencia del usuario.

El LLM no elige un único producto: marca cuáles candidatos sirven para el ingrediente y
les pone un puntaje de qué tan sanos son (1 a 5). Con eso el código elige, sin más
consultas, la opción más barata, la más sana o un equilibrio entre ambas. Así la app puede
cambiar de modo al instante.

Se manda una consulta por cada grupo de hasta BATCH_SIZE ingredientes, en paralelo.
Los ids que el modelo invente se descartan.

Los ingredientes del catálogo (app/catalog) se juzgan con sus reglas, sin modelo. Para el
resto, con `memory` (app/matching/memory.py), lo que el modelo ya juzgó no se vuelve a
mandar: solo van los productos nuevos, y si no hay ninguno no hay consulta.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, Field

from app import catalog
from app.llm.base import LLMProvider
from app.llm.errors import BudgetExceeded
from app.matching.memory import MatchMemory, Verdict, ingredient_key
from app.matching.quantity import Purchase, plan_purchase
from app.matching.retrieve import Candidate
from app.schemas import Ingredient

SYSTEM_PROMPT = """\
Ayudás a armar una lista de compras en un supermercado argentino. Para cada ingrediente
de una receta te paso productos candidatos del súper.

Para cada ingrediente devolvé SOLO los candidatos que sirven, es decir que son el
ingrediente en sí y no un derivado (pechuga de pollo sí, nuggets de pollo no; tomate sí,
ketchup no). También tiene que ser la misma presentación: si el ingrediente es fresco
(verdura, fruta, carne) no aceptes deshidratado, en polvo, en sopa o rebozado; si dice
"triturado", "en lata" o "congelado", aceptá solo esa presentación. Los nombres de góndola
argentinos cuentan como equivalentes (tapa para pascualina = tapas para tarta,
suprema = pechuga deshuesada). Las variantes del mismo producto también sirven: si la
receta dice "magro", "light", "descremado", "integral" o una marca, aceptá igual la
versión común o de otra marca, y que la diferencia se vea en el health_score. Es mucho
peor dejar a alguien sin queso cremoso que darle uno que no es light. Si ninguno sirve,
devolvé la lista vacía. Usá solo ids de la lista.

A cada candidato que sirve ponele health_score de 1 a 5:
5 = alimento sin procesar o mínimamente procesado (verdura fresca, carne magra, legumbre seca);
4 = procesado simple sin agregados problemáticos (yogur natural, integral, al natural);
3 = intermedio (versión común: harina refinada, queso entero);
2 = con agregados (azúcar, mucho sodio, grasas), o versión más grasa del mismo corte;
1 = ultraprocesado o muy alto en azúcar, sodio o grasas.

Marcá sold_by_weight si el producto se vende al peso y el precio es por kilo, aunque la
descripción no lo diga (ej. "CEBOLLA COMERCIAL" de 1 kg en verdulería).
"""


class Mode(StrEnum):
    cheapest = "cheapest"
    balanced = "balanced"
    healthiest = "healthiest"


# En modo equilibrado, cada punto de salud vale como pagar un 25 % más.
HEALTH_POINT_VALUE = 0.25


class RatedOption(BaseModel):
    product_id: str
    health_score: int = Field(ge=1, le=5)
    sold_by_weight: bool = Field(
        description="True si el precio es por kilo (verdulería, carnicería, fiambres al corte)"
    )


class IngredientRating(BaseModel):
    ingredient_index: int
    options: list[RatedOption]


class Ratings(BaseModel):
    ratings: list[IngredientRating]


@dataclass(frozen=True)
class RatedCandidate:
    candidate: Candidate
    health_score: int
    purchase: Purchase


def _format(ingredients: list[Ingredient], candidates: list[list[Candidate]]) -> str:
    lines = []
    for i, (ing, cands) in enumerate(zip(ingredients, candidates, strict=True)):
        lines.append(f"[{i}] {ing.name}: {max(ing.buy_quantity, ing.quantity):g} {ing.unit.value}")
        for c in cands:
            size = f"{c.size:g} {c.size_unit}" if c.size else "s/d"
            lines.append(
                f"    - id={c.product_id} | {c.description} | {size} | ${c.list_price:,.2f}"
            )
        if not cands:
            lines.append("    (sin candidatos)")
    return "\n".join(lines)


log = logging.getLogger(__name__)

# Ingredientes por consulta. Varias consultas chicas en paralelo terminan antes que una
# grande: con datos reales, 6 ingredientes de a 3 bajan de ~4 s a ~2,5 s y el modelo
# acepta los mismos productos.
BATCH_SIZE = 3


def rate_candidates(
    llm: LLMProvider,
    ingredients: list[Ingredient],
    candidates: list[list[Candidate]],
    batch_size: int = BATCH_SIZE,
    memory: MatchMemory | None = None,
) -> list[list[RatedCandidate]]:
    """Por ingrediente, los candidatos que sirven con su puntaje de salud y su costo."""
    rated: list[list[RatedCandidate]] = [[] for _ in ingredients]
    keys = [ingredient_key(i.name) for i in ingredients]
    known: dict[tuple[str, str], Verdict] = {}
    if memory is not None:
        known = memory.lookup(
            {
                (keys[i], c.product_id)
                for i, cands in enumerate(candidates)
                if catalog.ingredient(ingredients[i].name) is None
                for c in cands
            }
        )
    # Lo ya juzgado sale de la memoria; al modelo van solo los candidatos nuevos.
    remembered: list[list[RatedOption]] = [[] for _ in ingredients]
    to_ask: list[list[Candidate]] = [[] for _ in ingredients]
    for i, cands in enumerate(candidates):
        rules = catalog.ingredient(ingredients[i].name)
        if rules is not None:
            for c in cands:
                score = rules.judge(c.description, c.brand)
                if score is not None:
                    remembered[i].append(
                        RatedOption(
                            product_id=c.product_id,
                            health_score=score,
                            sold_by_weight=c.sold_by_weight,
                        )
                    )
            continue
        for c in cands:
            verdict = known.get((keys[i], c.product_id))
            if verdict is None:
                to_ask[i].append(c)
            elif verdict.ok:
                remembered[i].append(
                    RatedOption(
                        product_id=c.product_id,
                        health_score=verdict.health_score,
                        sold_by_weight=verdict.sold_by_weight,
                    )
                )

    asked = [i for i in range(len(ingredients)) if to_ask[i]]
    batches = [asked[start : start + batch_size] for start in range(0, len(asked), batch_size)]

    def ask(batch: list[int]) -> Ratings | None:
        user = _format([ingredients[i] for i in batch], [to_ask[i] for i in batch])
        for attempt in range(2):
            try:
                return llm.generate_structured(system=SYSTEM_PROMPT, user=user, schema=Ratings)
            except BudgetExceeded:
                raise
            except Exception:  # noqa: BLE001 - cualquier falla del proveedor
                # A veces el proveedor rechaza una consulta normal o se corta: se reintenta
                # una vez y, si vuelve a fallar, esos ingredientes quedan como "no
                # encontrados" en lugar de perder la lista entera.
                log.warning("Falló la evaluación de %s (intento %d)", batch, attempt + 1)
                if len(batches) == 1 and attempt == 1:
                    raise
        return None

    if len(batches) == 1:
        results = [ask(batches[0])]
    elif batches:
        with ThreadPoolExecutor(max_workers=len(batches)) as pool:
            results = list(pool.map(ask, batches))
    else:
        results = []

    new_verdicts: dict[tuple[str, str], Verdict] = {}
    for batch, result in zip(batches, results, strict=True):
        if result is None:  # falló: no se guarda nada, se vuelve a preguntar la próxima
            continue
        answered: dict[int, list[RatedOption]] = {i: [] for i in batch}
        for rating in result.ratings:
            if 0 <= rating.ingredient_index < len(batch):
                answered[batch[rating.ingredient_index]].extend(rating.options)
        for idx, options in answered.items():
            remembered[idx].extend(options)
            accepted = {o.product_id: o for o in options}
            for c in to_ask[idx]:
                o = accepted.get(c.product_id)
                new_verdicts[(keys[idx], c.product_id)] = (
                    Verdict(True, o.health_score, o.sold_by_weight)
                    if o is not None
                    else Verdict(False, 0, False)
                )
    if memory is not None:
        memory.save(new_verdicts)

    for idx, options in enumerate(remembered):
        _add_options(rated[idx], ingredients[idx], candidates[idx], options)
    return rated


def _add_options(
    out: list[RatedCandidate],
    ing: Ingredient,
    candidates: list[Candidate],
    options: list[RatedOption],
) -> None:
    valid = {c.product_id: c for c in candidates}
    seen = {r.candidate.product_id for r in out}
    for option in options:
        cand = valid.get(option.product_id)
        if cand is None or cand.product_id in seen:
            continue
        seen.add(cand.product_id)
        # Se compra lo que se vende (1 morrón entero), no lo que usa la receta (1/4).
        buy = max(ing.buy_quantity, ing.quantity)
        purchase = plan_purchase(
            buy,
            ing.unit.value,
            cand,
            sold_by_weight=option.sold_by_weight,
            grams=ing.grams * buy / ing.quantity if ing.quantity > 0 else ing.grams,
        )
        out.append(RatedCandidate(cand, option.health_score, purchase))


def pick(options: list[RatedCandidate], mode: Mode) -> RatedCandidate | None:
    if not options:
        return None
    if mode is Mode.cheapest:
        return min(options, key=lambda o: (o.purchase.cost, -o.health_score))
    if mode is Mode.healthiest:
        return min(options, key=lambda o: (-o.health_score, o.purchase.cost))
    cheapest = min(o.purchase.cost for o in options) or 1.0
    return min(
        options,
        key=lambda o: (
            o.purchase.cost / cheapest - HEALTH_POINT_VALUE * (o.health_score - 1),
            o.purchase.cost,
        ),
    )
