import json
import logging
import re
import unicodedata
from collections.abc import Iterator
from typing import Any

import psycopg

from app.cooking.reference import fix_ingredients, fix_recipe, guidance
from app.llm.base import LLMProvider, StreamingLLMProvider
from app.schemas import Ingredient, Recipe, RecipeRequest

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
Sos un cocinero y nutricionista argentino. Te piden un plato y devolvés una versión
más sana, rica y fácil de hacer en casa.

Reglas:
- Respetá el plato que pidieron. El título es ese plato (podés sumar el relleno o la
  guarnición), sin agregar "individual", "integral", "light" ni "fit" si no lo pidieron.
  Si piden "tarta integral" usá tapas integrales; si piden "tarta", tapas comunes.
- Lo hacés más sano con el relleno, las cantidades y la cocción (horno en vez de fritura,
  más verdura), no cambiando el plato ni pidiendo productos difíciles de conseguir.
- Usá ingredientes que se consigan en cualquier supermercado de Buenos Aires (Coto,
  Carrefour, Día, ChangoMás, Vea, Disco). Nombres como se dicen en Argentina (zapallito,
  choclo, tapas de tarta, queso cremoso).
- search_query es el nombre genérico de góndola, sin adjetivos que achiquen la búsqueda:
  "queso cremoso" (no "queso cremoso magro"), "tapas para tarta", "espinaca",
  "pechuga de pollo". Solo agregá "integral", "light" o "descremado" en search_query si
  el plato lo pidió o si es la única forma en que se vende.
- Más sano significa: más verduras y proteína magra, menos fritura, menos azúcar y
  harinas refinadas, porciones razonables. No sacrifiques el sabor.
- Te dicen cuántas personas comen. Las cantidades son de comida casera argentina real,
  para adultos con hambre, no porciones de dieta: un bife de chorizo es de 300 g por
  persona, 1 suprema o 1 milanesa por persona, 100 a 120 g de fideos secos por persona.
- Los platos de molde o de olla se cocinan enteros: una tarta, una tortilla, un budín, una
  pizza, una docena de empanadas, un pastel de papas. Si come una sola persona igual se
  hace la tarta entera (y sobra): quantity y grams son del plato completo, nunca de una
  porción. servings son las porciones que rinde lo que se cocina y makes dice qué sale
  ("1 tarta de 26 cm", "1 tortilla grande", "2 bifes de chorizo").
- Si te paso "Referencias para este plato", respetá esas cantidades: salen de recetas y
  tablas reales. Podés hacerlo más sano cambiando el relleno o la cocción, no achicando.
- Cantidades en g, ml o unidad. Nada de "a gusto" salvo en
  sal y especias, que van como pantry_staple.
- Verduras y frutas que se compran por pieza (cebolla, morrón, tomate, zapallito, papa,
  zanahoria, limón, lechuga, palta) y los huevos van en unidad y se usan ENTEROS: nadie
  usa un cuarto de zanahoria ni medio zapallito. Solo morrón, limón o palta pueden ir por
  la mitad. Las tapas de tarta o empanada van en unidad = 1 paquete.
- quantity es lo que se usa; buy_quantity es lo que hay que comprar, SIEMPRE en la misma
  unidad que quantity (si unit es g, buy_quantity son gramos). En unidades es un número
  entero. En g o ml poné lo mínimo que se suele vender en un súper argentino si lo que se
  usa es menos (queso 200 g, ricota 250 g, legumbres 400 g, leche o caldo 1000 ml, aceite
  500 ml); la carne y la verdura se compran al peso, así que alcanza con lo que se usa
  redondeado. Si lo que se usa ya es una cantidad que se vende, repetila.
- Para cada ingrediente estimá su peso total en gramos (crudo, de lo que se usa) y dale un
  nombre en inglés con el estilo de la tabla del USDA: de lo general a lo particular
  separado por comas y con el estado al final (ej. "chicken, broilers or fryers, breast,
  meat only, raw", "onions, raw", "beans, black, mature seeds, canned").
- Pasos cortos y claros, en español rioplatense.
"""

# Cambiar cuando cambie el prompt o el esquema, así no se sirven recetas viejas.
CACHE_VERSION = 6


def dish_key(dish: str) -> str:
    """'  Tarta de POLLO ' y 'tarta de pollo' son el mismo pedido."""
    text = unicodedata.normalize("NFKD", dish.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9ñ]+", " ", text).strip()


def _ensure_cache(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS recipe_cache (
            dish_key   text NOT NULL,
            servings   integer NOT NULL,
            version    integer NOT NULL,
            recipe     jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (dish_key, servings, version)
        )
        """
    )


def _cached(conn: psycopg.Connection, key: str, servings: int) -> Recipe | None:
    _ensure_cache(conn)
    row = conn.execute(
        "SELECT recipe FROM recipe_cache WHERE dish_key = %s AND servings = %s AND version = %s",
        (key, servings, CACHE_VERSION),
    ).fetchone()
    return Recipe.model_validate(row[0]) if row else None


def _store(conn: psycopg.Connection, key: str, servings: int, recipe: Recipe) -> None:
    conn.execute(
        """
        INSERT INTO recipe_cache (dish_key, servings, version, recipe)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT DO NOTHING
        """,
        (key, servings, CACHE_VERSION, json.dumps(recipe.model_dump(mode="json"))),
    )
    conn.commit()


def generate_recipe(
    llm: LLMProvider, request: RecipeRequest, conn: psycopg.Connection | None = None
) -> Recipe:
    """Genera la receta, o la devuelve al instante si ya se pidió el mismo plato.

    El caché es opcional: si la base no responde, se genera igual.
    """
    key = dish_key(request.dish)
    if conn is not None:
        try:
            hit = _cached(conn, key, request.people)
            if hit is not None:
                return hit
        except psycopg.Error:
            log.warning("No se pudo leer el caché de recetas", exc_info=True)
            conn.rollback()
    recipe = llm.generate_structured(
        system=SYSTEM_PROMPT, user=user_message(request), schema=Recipe
    )
    recipe = fix_recipe(recipe, request.dish, request.people)
    if conn is not None:
        try:
            _store(conn, key, request.people, recipe)
        except psycopg.Error:
            log.warning("No se pudo guardar la receta en el caché", exc_info=True)
            conn.rollback()
    return recipe


def user_message(request: RecipeRequest) -> str:
    people = f"{request.people} {'persona' if request.people == 1 else 'personas'}"
    text = f"Plato: {request.dish}\nComen: {people}"
    ref = guidance(request.dish, request.people)
    return f"{text}\n\nReferencias para este plato:\n{ref}" if ref else text


def _fixed_part(part: dict[str, Any], request: RecipeRequest, complete: bool) -> dict[str, Any]:
    """Aplica las mismas reglas que a la receta final a lo que ya se puede mostrar.

    Con la lista a medias solo se corrigen las piezas; el mínimo por persona se aplica
    cuando la lista está completa (necesita el total).
    """
    items = part.get("ingredients")
    if not items:
        return {**part, "people": request.people}
    try:
        ings = [Ingredient.model_validate(i) for i in items]
    except ValueError:
        return part
    if complete:
        ings = fix_ingredients(ings, request.dish, request.people)
    else:
        ings = fix_ingredients(ings, "", request.people)
    return {
        **part,
        "people": request.people,
        "ingredients": [i.model_dump(mode="json") for i in ings],
    }


def _complete_part(partial: dict[str, Any]) -> dict[str, Any] | None:
    """Lo que ya se puede mostrar de una receta a medio escribir.

    Solo se manda lo terminado: el título cuando el modelo pasó al campo siguiente, y de
    cada lista los elementos que ya tienen otro después (o la lista entera si cerró).
    """
    keys = list(partial)
    if "servings" not in keys:
        return None
    head = ("title", "people", "servings", "makes", "prep_minutes")
    out: dict[str, Any] = {k: partial[k] for k in head if k in keys}
    for field, next_field in (("ingredients", "steps"), ("steps", "healthy_changes")):
        items = partial.get(field)
        if not isinstance(items, list):
            break
        out[field] = items if next_field in keys else items[:-1]
    return out


def stream_recipe(
    llm: StreamingLLMProvider, request: RecipeRequest, conn: psycopg.Connection | None = None
) -> Iterator[dict[str, Any]]:
    """Eventos para la app, en orden:

    - {"type": "partial", "recipe": {...}}: lo que ya está escrito, cada vez que crece.
    - {"type": "ingredients", "recipe": {...}}: una vez, cuando la lista de ingredientes
      está completa, para que la app empiece a buscar precios y macros sin esperar los pasos.
    - {"type": "done", "recipe": {...}}: la receta completa y validada.
    """
    key = dish_key(request.dish)
    if conn is not None:
        try:
            hit = _cached(conn, key, request.people)
            if hit is not None:
                yield {"type": "done", "recipe": hit.model_dump(mode="json")}
                return
        except psycopg.Error:
            log.warning("No se pudo leer el caché de recetas", exc_info=True)
            conn.rollback()

    user = user_message(request)
    last: dict[str, Any] | None = None
    ingredients_sent = False
    for chunk in llm.stream_structured(system=SYSTEM_PROMPT, user=user, schema=Recipe):
        if isinstance(chunk, Recipe):
            chunk = fix_recipe(chunk, request.dish, request.people)
            if conn is not None:
                try:
                    _store(conn, key, request.people, chunk)
                except psycopg.Error:
                    log.warning("No se pudo guardar la receta en el caché", exc_info=True)
                    conn.rollback()
            yield {"type": "done", "recipe": chunk.model_dump(mode="json")}
            return
        part = _complete_part(chunk)
        if part is None or part == last:
            continue
        last = part
        complete = "steps" in chunk
        part = _fixed_part(part, request, complete)
        if not ingredients_sent and complete and part.get("ingredients"):
            ingredients_sent = True
            yield {"type": "ingredients", "recipe": part}
        else:
            yield {"type": "partial", "recipe": part}
