"""Catálogo propio: platos con su receta e ingredientes con todo lo que hace falta saber.

Para lo que está acá la app no le pregunta nada a la IA:

- `platos.json`: la receta de cada plato, escrita una vez a mano (para 4 personas o un
  molde) y escalada con código para otra cantidad de personas.
- `ingredientes.json`: para cada ingrediente, cómo se busca en el súper, qué palabras tiene
  que tener un producto para servir (`si`) y cuáles lo descartan (`no`), qué tan sano es
  (`salud`, con `mas_sano` y `menos_sano` para variantes) y su alimento en la tabla del
  USDA (`fdc_id`) para los macros.

La IA solo entra para un plato que no está en el catálogo, o para un ingrediente de esa
receta que no está acá.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from app.matching.text import normalize_description, strip_accents
from app.schemas import Ingredient, Recipe, Unit

DIR = Path(__file__).resolve().parent


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


def key(name: str) -> str:
    """'Morrón', 'morron ' y 'MORRÓN' son el mismo ingrediente o plato."""
    return re.sub(r"[^a-z0-9 ]+", " ", _norm(name)).strip()


@dataclass(frozen=True)
class CatalogIngredient:
    name: str
    search: str
    usda: str
    fdc_id: int | None
    pantry: bool
    yes: tuple[str, ...]
    no: tuple[str, ...]
    health: int
    healthier: tuple[str, ...]
    less_healthy: tuple[str, ...]

    def judge(self, description: str, brand: str = "") -> int | None:
        """Puntaje de salud si el producto sirve para este ingrediente, o None si no sirve."""
        text = " " + normalize_description(description, brand) + " "
        # Las descripciones de SEPA empiezan por lo que es el producto ("CEBOLLA X KG",
        # "GRISINES DE CEBOLLA"): lo que tiene que tener va al principio.
        if not any(text.startswith(" " + w) for w in self.yes) or any(
            _has(text, w) for w in self.no
        ):
            return None
        score = self.health
        if any(_has(text, w) for w in self.healthier):
            score += 1
        if any(_has(text, w) for w in self.less_healthy):
            score -= 1
        return max(1, min(5, score))


def _has(text: str, phrase: str) -> bool:
    # Al principio de una palabra: "papa" encuentra "papas" pero no "chipa"; las que
    # podrían confundirse ("papaya") van en la lista de descartes.
    return re.search(r"[\s(/-]" + re.escape(phrase), text) is not None


@cache
def ingredients() -> dict[str, CatalogIngredient]:
    raw = json.loads((DIR / "ingredientes.json").read_text())
    return {
        key(name): CatalogIngredient(
            name=name,
            search=e["busqueda"],
            usda=e["usda"],
            fdc_id=e["fdc_id"],
            pantry=e["despensa"],
            yes=tuple(_norm(w) for w in e["si"]),
            no=tuple(_norm(w) for w in e["no"]),
            health=e["salud"],
            healthier=tuple(_norm(w) for w in e.get("mas_sano", [])),
            less_healthy=tuple(_norm(w) for w in e.get("menos_sano", [])),
        )
        for name, e in raw.items()
    }


def ingredient(name: str) -> CatalogIngredient | None:
    return ingredients().get(key(name))


def _recipe(entry: dict) -> Recipe:
    items = []
    for i in entry["ingredientes"]:
        ing = ingredients()[key(i["nombre"])]
        quantity = i["cantidad"]
        items.append(
            Ingredient(
                name=ing.name,
                quantity=quantity,
                unit=Unit(i["unidad"]),
                buy_quantity=i.get("comprar", quantity),
                search_query=ing.search,
                pantry_staple=ing.pantry,
                grams=i["gramos"],
                name_en=ing.usda,
            )
        )
    return Recipe(
        title=entry["titulo"],
        people=entry["personas"],
        servings=entry["porciones"],
        makes=entry["rinde"],
        prep_minutes=entry["minutos"],
        ingredients=items,
        steps=entry["pasos"],
        healthy_changes=entry["mas_sano"],
    )


@cache
def dishes() -> dict[str, Recipe]:
    """Plato (y sus otros nombres) -> receta base."""
    out: dict[str, Recipe] = {}
    for entry in json.loads((DIR / "platos.json").read_text()):
        recipe = _recipe(entry)
        for name in [entry["plato"], *entry.get("otros_nombres", [])]:
            out[key(name)] = recipe
    return out


def dish(name: str) -> Recipe | None:
    return dishes().get(key(name))


@cache
def dish_photos() -> dict[str, str]:
    """Plato -> archivo de foto en app/assets/dishes, para los que tienen una."""
    out: dict[str, str] = {}
    for entry in json.loads((DIR / "platos.json").read_text()):
        if entry.get("foto"):
            for name in [entry["plato"], *entry.get("otros_nombres", [])]:
                out[key(name)] = entry["foto"]
    return out
