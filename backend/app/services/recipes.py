import json
import logging
import re
import unicodedata

import psycopg

from app.llm.base import LLMProvider
from app.schemas import Recipe, RecipeRequest

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
Sos un cocinero y nutricionista argentino. Te piden un plato y devolvés una versión
más sana, rica y fácil de hacer en casa.

Reglas:
- Usá ingredientes que se consigan en supermercados de Buenos Aires (Coto, Carrefour,
  Día, ChangoMás, Vea, Disco). Nombres como se dicen en Argentina (zapallito, choclo,
  tapas de tarta, queso cremoso).
- Más sano significa: más verduras y proteína magra, menos fritura, menos azúcar y
  harinas refinadas, porciones razonables. No sacrifiques el sabor.
- Cantidades para la receta completa, en g, ml o unidad. Nada de "a gusto" salvo en
  sal y especias, que van como pantry_staple.
- Verduras y frutas que se compran por pieza (cebolla, morrón, tomate, zapallito, papa,
  zanahoria, limón, lechuga, palta) y los huevos van en unidad, aunque se use una parte
  (0.25 de morrón). Las tapas de tarta o empanada van en unidad = 1 paquete.
- quantity es lo que se usa; buy_quantity es lo que hay que comprar, SIEMPRE en la misma
  unidad que quantity (si unit es g, buy_quantity son gramos). Nadie compra 1/4 de morrón:
  en unidades redondeá para arriba (0.25 -> 1). En g o ml poné lo mínimo que se suele
  vender en un súper argentino: pechuga o carne 500 g, queso 200 g, ricota 250 g,
  espinaca 300 g, legumbres 400 g, leche o caldo 1000 ml, aceite 500 ml. Si lo que se usa
  ya es una cantidad que se vende, repetila.
- Para cada ingrediente estimá su peso total en gramos (crudo, de lo que se usa) y dale un
  nombre en inglés con el estilo de la tabla del USDA: de lo general a lo particular
  separado por comas y con el estado al final (ej. "chicken, broilers or fryers, breast,
  meat only, raw", "onions, raw", "beans, black, mature seeds, canned").
- Pasos cortos y claros, en español rioplatense.
"""

# Cambiar cuando cambie el prompt o el esquema, así no se sirven recetas viejas.
CACHE_VERSION = 3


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
            hit = _cached(conn, key, request.servings)
            if hit is not None:
                return hit
        except psycopg.Error:
            log.warning("No se pudo leer el caché de recetas", exc_info=True)
            conn.rollback()
    user = f"Plato: {request.dish}\nPorciones: {request.servings}"
    recipe = llm.generate_structured(system=SYSTEM_PROMPT, user=user, schema=Recipe)
    if conn is not None:
        try:
            _store(conn, key, request.servings, recipe)
        except psycopg.Error:
            log.warning("No se pudo guardar la receta en el caché", exc_info=True)
            conn.rollback()
    return recipe
