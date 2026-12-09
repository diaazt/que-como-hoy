"""Elección del producto con un LLM a partir de los candidatos de la búsqueda.

Se manda una sola consulta por cadena con todos los ingredientes, para gastar menos.
El modelo solo puede elegir ids de la lista; lo que invente se descarta.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.llm.base import LLMProvider
from app.matching.retrieve import Candidate
from app.schemas import Ingredient

SYSTEM_PROMPT = """\
Ayudás a armar una lista de compras en un supermercado argentino. Para cada ingrediente
de una receta sana te paso productos candidatos del súper. Elegí el que mejor sirve:
- que sea el ingrediente en sí y no un derivado (pechuga de pollo, no nuggets de pollo);
- si hay varios equivalentes, el más básico y saludable (sin rebozar, sin azúcar agregada);
- entre equivalentes, el de mejor precio para la cantidad que hace falta.
Si ninguno sirve, devolvé product_id null. Usá solo ids de la lista.
"""


class IngredientChoice(BaseModel):
    ingredient_index: int
    product_id: str | None
    reason: str = Field(description="Una frase corta")


class Choices(BaseModel):
    choices: list[IngredientChoice]


def _format(ingredients: list[Ingredient], candidates: list[list[Candidate]]) -> str:
    lines = []
    for i, (ing, cands) in enumerate(zip(ingredients, candidates, strict=True)):
        lines.append(f"[{i}] {ing.name}: {ing.quantity:g} {ing.unit.value}")
        for c in cands:
            size = f"{c.size:g} {c.size_unit}" if c.size else "s/d"
            lines.append(
                f"    - id={c.product_id} | {c.description} | {size} | ${c.list_price:,.2f}"
            )
        if not cands:
            lines.append("    (sin candidatos)")
    return "\n".join(lines)


def choose_products(
    llm: LLMProvider, ingredients: list[Ingredient], candidates: list[list[Candidate]]
) -> list[Candidate | None]:
    if not any(candidates):
        return [None] * len(ingredients)
    result = llm.generate_structured(
        system=SYSTEM_PROMPT, user=_format(ingredients, candidates), schema=Choices
    )
    chosen: list[Candidate | None] = [None] * len(ingredients)
    for choice in result.choices:
        if not 0 <= choice.ingredient_index < len(ingredients) or choice.product_id is None:
            continue
        valid = {c.product_id: c for c in candidates[choice.ingredient_index]}
        chosen[choice.ingredient_index] = valid.get(choice.product_id)
    return chosen
