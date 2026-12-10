"""Fotos de los platos, generadas con IA y guardadas para no generarlas dos veces.

La primera vez que se pide un plato tarda unos 6 s (en paralelo con la receta);
después sale de la base al instante.
"""

import base64
import logging
import threading
from collections import defaultdict

import psycopg
from openai import OpenAI

from app.services.recipes import dish_key

log = logging.getLogger(__name__)

# Cambiar si cambia el estilo, así se regeneran.
IMAGE_VERSION = 1

PROMPT = (
    "Fotografía de comida editorial de {dish}, receta casera argentina en versión sana, "
    "una porción servida en un plato de cerámica claro, luz natural suave, fondo crema liso, "
    "vista a 45 grados, colores cálidos, estilo minimalista, sin texto ni manos."
)

_locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS dish_images (
            dish_key   text NOT NULL,
            version    integer NOT NULL,
            image      bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (dish_key, version)
        )
        """
    )
    conn.commit()


def _cached(conn: psycopg.Connection, key: str) -> bytes | None:
    row = conn.execute(
        "SELECT image FROM dish_images WHERE dish_key = %s AND version = %s",
        (key, IMAGE_VERSION),
    ).fetchone()
    return bytes(row[0]) if row else None


def generate_image(client: OpenAI, model: str, dish: str) -> bytes:
    resp = client.images.generate(
        model=model,
        prompt=PROMPT.format(dish=dish),
        size="1024x1024",
        quality="low",
        output_format="jpeg",
        output_compression=75,
    )
    return base64.b64decode(resp.data[0].b64_json)


def dish_image(conn: psycopg.Connection, client: OpenAI, model: str, dish: str) -> bytes:
    """La foto del plato: de la base si ya existe, si no la genera y la guarda."""
    key = dish_key(dish)
    _ensure_table(conn)
    hit = _cached(conn, key)
    if hit is not None:
        return hit
    # Si la app pide la misma foto dos veces seguidas, se genera una sola.
    with _locks[key]:
        hit = _cached(conn, key)
        if hit is not None:
            return hit
        image = generate_image(client, model, dish)
        conn.execute(
            "INSERT INTO dish_images (dish_key, version, image) VALUES (%s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (key, IMAGE_VERSION, image),
        )
        conn.commit()
        return image
