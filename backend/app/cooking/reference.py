"""Cuánto come una persona y cuánto rinde un plato de molde, para no inventar cantidades.

La tabla está en cocina_ar.json (con sus fuentes). Se usa en dos lugares:
- `guidance`: el texto que se le pasa al modelo con las referencias del plato pedido;
- `fix_recipe`: reglas fijas después del modelo (piezas enteras, mínimo de carne por
  persona, rinde suficiente), por si el modelo igual se queda corto.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from app.cooking.pieces import find_piece, normalize
from app.schemas import Ingredient, Recipe, Unit

DATA_PATH = Path(__file__).with_name("cocina_ar.json")

# Ingredientes que nombran la proteína pero no son la proteína ("caldo de pollo").
_NOT_MAIN = {"caldo", "salsa", "cubo", "pure", "jugo", "pan", "harina", "fecula", "pulpa"}


@dataclass(frozen=True)
class PerPerson:
    name: str
    dish_words: tuple[str, ...]
    ingredient_words: tuple[str, ...]
    target_g: float
    min_g: float
    note: str


@dataclass(frozen=True)
class WholeDish:
    name: str
    dish_words: tuple[str, ...]
    serves: int
    base: str


def _words(items: list[str]) -> tuple[str, ...]:
    return tuple(normalize(w) for w in items)


@cache
def _data() -> tuple[list[PerPerson], list[WholeDish]]:
    raw = json.loads(DATA_PATH.read_text())
    per_person = [
        PerPerson(
            e["nombre"],
            _words(e["plato"]),
            _words(e["ingrediente"]),
            e["objetivo_g"],
            e["minimo_g"],
            e["nota"],
        )
        for e in raw["por_persona"]
    ]
    whole = [
        WholeDish(e["nombre"], _words(e["plato"]), e["rinde"], e["base"])
        for e in raw["platos_enteros"]
    ]
    return per_person, whole


def _has(text: str, word: str) -> bool:
    return re.search(rf"(^|\s){re.escape(word)}", text) is not None


def per_person_rules(dish: str) -> list[PerPerson]:
    text = normalize(dish)
    return [r for r in _data()[0] if any(_has(text, w) for w in r.dish_words)]


def whole_dish(dish: str) -> WholeDish | None:
    text = normalize(dish)
    for d in _data()[1]:
        if any(_has(text, w) for w in d.dish_words):
            return d
    return None


def units_to_cook(dish: str, people: int) -> int:
    """Cuántos moldes (tartas, tortillas, docenas) hay que hacer; 0 si no es de molde."""
    d = whole_dish(dish)
    return math.ceil(people / d.serves) if d else 0


def guidance(dish: str, people: int) -> str:
    """Referencias del plato para el modelo, en castellano llano."""
    lines: list[str] = []
    d = whole_dish(dish)
    if d:
        n = units_to_cook(dish, people)
        lines.append(
            f"- Es un plato que se cocina entero ({d.name}): uno rinde {d.serves} porciones. "
            f"Para {people} {'persona' if people == 1 else 'personas'} hacé {n} "
            f"entero{'s' if n > 1 else ''}, con las cantidades del plato completo "
            f"(servings = {n * d.serves}). Lo que sobra queda para otra comida."
        )
        lines.append(f"- Receta base de referencia: {d.base}")
    for r in per_person_rules(dish):
        lines.append(
            f"- {r.name}: {r.target_g:g} g crudos por persona "
            f"(nunca menos de {r.min_g:g} g), o sea {r.target_g * people:g} g en total. {r.note}."
        )
    return "\n".join(lines)


def _is_main(ing: Ingredient, rule: PerPerson) -> bool:
    text = normalize(ing.name)
    if not text or text.split()[0] in _NOT_MAIN or ing.pantry_staple:
        return False
    return any(_has(text, w) for w in rule.ingredient_words)


def _scale(ing: Ingredient, factor: float) -> Ingredient:
    if ing.unit == Unit.unidad:
        quantity = math.ceil(ing.quantity * factor - 1e-9)
        real = quantity / ing.quantity if ing.quantity else factor
        buy = max(ing.buy_quantity, quantity)
        return ing.model_copy(
            update={"quantity": quantity, "grams": round(ing.grams * real), "buy_quantity": buy}
        )
    quantity = math.ceil(ing.quantity * factor / 10) * 10
    real = quantity / ing.quantity if ing.quantity else factor
    return ing.model_copy(
        update={
            "quantity": quantity,
            "grams": round(ing.grams * real),
            "buy_quantity": max(ing.buy_quantity, quantity),
        }
    )


def fix_pieces(ing: Ingredient) -> Ingredient:
    """Nadie usa un cuarto de zanahoria: las piezas se usan enteras (o por la mitad si es
    un morrón, un limón o una palta), con gramos que correspondan a esas piezas."""
    update: dict = {}
    hit = find_piece(ing.name)
    if hit and ing.unit == Unit.unidad:
        _, piece = hit
        quantity = max(piece.step, math.ceil(ing.quantity / piece.step - 1e-9) * piece.step)
        expected_old = ing.quantity * piece.grams
        coherent = ing.quantity > 0 and expected_old / 2.2 <= ing.grams <= expected_old * 2.2
        grams = ing.grams * quantity / ing.quantity if coherent else quantity * piece.grams
        update = {
            "quantity": quantity,
            "grams": round(grams),
            "buy_quantity": math.ceil(max(ing.buy_quantity, quantity) - 1e-9),
        }
    if ing.buy_quantity < ing.quantity and "buy_quantity" not in update:
        update["buy_quantity"] = ing.quantity
    return ing.model_copy(update=update) if update else ing


def fix_ingredients(ingredients: list[Ingredient], dish: str, people: int) -> list[Ingredient]:
    items = [fix_pieces(i) for i in ingredients]
    for rule in per_person_rules(dish):
        main = [i for i, ing in enumerate(items) if _is_main(ing, rule)]
        total = sum(items[i].grams for i in main)
        if not main or total <= 0 or total >= rule.min_g * people:
            continue
        factor = rule.target_g * people / total
        for i in main:
            items[i] = _scale(items[i], factor)
    return items


def fix_recipe(recipe: Recipe, dish: str, people: int) -> Recipe:
    servings = max(recipe.servings, people)
    n = units_to_cook(dish, people)
    if n:
        servings = max(servings, n * whole_dish(dish).serves)  # type: ignore[union-attr]
    return recipe.model_copy(
        update={
            "people": people,
            "servings": servings,
            "ingredients": fix_ingredients(recipe.ingredients, dish, people),
        }
    )
