"""Deja la base lista para probar la app con un solo comando.

    python -m app.seed

Es lo que corre `docker compose up` antes de levantar la API. No descarga nada:

1. Crea las tablas si no existen.
2. Si no hay precios cargados, carga los datos de ejemplo de `sample_data/`: precios reales
   de SEPA del 2026-12-10 de 8 sucursales cerca del Obelisco (una por cadena, más una
   segunda de Disco y otra de Vea para lo que les falta).
3. Si no hay tabla nutricional, carga la del USDA (SR Legacy, ya filtrada).
4. Si hay OPENAI_API_KEY, calcula los embeddings que falten (~49 mil textos: menos de
   USD 0,05 y unos 4 minutos la primera vez; después no hace nada).

Si la base ya tiene datos (por ejemplo, el SEPA completo cargado con `python -m
app.ingest`), no toca nada: los datos de ejemplo son solo para arrancar.
"""

from __future__ import annotations

import gzip
import logging
from pathlib import Path

import psycopg

from app.config import get_settings
from app.db import connect
from app.ingest.embed import embed_missing
from app.ingest.load import ensure_schema
from app.ingest.nutrition import embed_foods
from app.llm.openai_provider import OpenAIEmbedder

log = logging.getLogger(__name__)
SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"

# Orden de carga (por las claves foráneas) y columnas de cada archivo.
TABLES = {
    "stores": "store_id, chain, bandera_name, name, address, locality, province, lat, lon",
    "products": "product_id, is_ean, description, brand, size, size_unit, search_text",
    "prices": "price_date, store_id, product_id, list_price, promo_price, promo_text",
}
FOODS = "fdc_id, description, category, kcal, protein_g, carbs_g, fat_g, fiber_g"


def _copy_csv(conn: psycopg.Connection, table: str, columns: str, path: Path) -> None:
    with conn.cursor() as cur, gzip.open(path, "rb") as fh:
        with cur.copy(f"COPY {table} ({columns}) FROM STDIN WITH (FORMAT csv, HEADER)") as cp:
            while chunk := fh.read(1 << 20):
                cp.write(chunk)


def _is_empty(conn: psycopg.Connection, table: str) -> bool:
    return conn.execute(f"SELECT NOT EXISTS (SELECT 1 FROM {table})").fetchone()[0]


def load_sample_prices(conn: psycopg.Connection, sample_dir: Path = SAMPLE_DIR) -> bool:
    """Carga sucursales, productos y precios de ejemplo si no hay precios. True si cargó."""
    if not _is_empty(conn, "prices"):
        return False
    with conn.transaction():
        for table, columns in TABLES.items():
            _copy_csv(conn, table, columns, sample_dir / f"{table}.csv.gz")
        conn.execute(
            """
            UPDATE stores s SET catalog_size = c.n
            FROM (SELECT store_id, count(*) AS n FROM prices
                  WHERE price_date = (SELECT max(price_date) FROM prices)
                  GROUP BY store_id) c
            WHERE s.store_id = c.store_id
            """
        )
    return True


def load_sample_foods(conn: psycopg.Connection, sample_dir: Path = SAMPLE_DIR) -> bool:
    """Carga la tabla nutricional si está vacía. True si cargó."""
    if not _is_empty(conn, "foods"):
        return False
    with conn.transaction():
        _copy_csv(conn, "foods", FOODS, sample_dir / "foods.csv.gz")
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = get_settings()
    # Primero sin pgvector registrado: en una base nueva la extensión todavía no existe.
    with psycopg.connect(settings.database_url) as conn:
        ensure_schema(conn)
    with connect() as conn:
        if load_sample_prices(conn):
            log.info("Datos de ejemplo cargados: 8 sucursales cerca del Obelisco (SEPA)")
        else:
            log.info("Ya hay precios en la base: no se cargan los de ejemplo")
        if load_sample_foods(conn):
            log.info("Tabla nutricional cargada (USDA SR Legacy)")

        if not settings.openai_api_key:
            log.warning(
                "Falta OPENAI_API_KEY: la API arranca, pero no puede generar recetas ni "
                "buscar productos. Ponela en el archivo .env y volvé a correr docker compose up."
            )
            return
        embedder = OpenAIEmbedder(settings.openai_api_key, settings.openai_embedding_model)
        log.info("Calculando embeddings que falten (la primera vez tarda unos 4 minutos)...")
        products = embed_missing(conn, embedder)
        foods = embed_foods(conn, embedder)
        log.info("Embeddings nuevos: %d productos, %d alimentos", products, foods)


if __name__ == "__main__":
    main()
