"""Carga de SEPA en Postgres usando COPY (son millones de filas por día)."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import psycopg

from app.ingest.chains import DEFAULT_PROVINCES
from app.ingest.sepa import iter_company_zips, parse_company_zip
from app.matching.text import normalize_description

log = logging.getLogger(__name__)
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "db_schema.sql"


def ensure_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_PATH.read_text())


def load_sepa_zip(
    conn: psycopg.Connection,
    zip_path: Path,
    price_date: date,
    provinces: frozenset[str] = DEFAULT_PROVINCES,
) -> dict[str, int]:
    """Carga un zip diario. Reemplaza los precios de esa fecha. Devuelve filas por cadena."""
    ensure_schema(conn)
    counts: dict[str, int] = {}
    with conn.transaction():
        conn.execute("DELETE FROM prices WHERE price_date = %s", (price_date,))
        # Si la conexión ya estaba en una transacción, ON COMMIT DROP no corre todavía.
        conn.execute("DROP TABLE IF EXISTS tmp_prices, tmp_products")
        conn.execute("CREATE TEMP TABLE tmp_prices (LIKE prices INCLUDING DEFAULTS) ON COMMIT DROP")
        conn.execute(
            "CREATE TEMP TABLE tmp_products (LIKE products INCLUDING DEFAULTS) ON COMMIT DROP"
        )
        seen_products: set[str] = set()
        for company in iter_company_zips(zip_path):
            stores, prices = parse_company_zip(company, provinces)
            if not stores:
                continue
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO stores (store_id, chain, bandera_name, name, address,
                                        locality, province, lat, lon)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (store_id) DO UPDATE SET
                        chain = EXCLUDED.chain, bandera_name = EXCLUDED.bandera_name,
                        name = EXCLUDED.name, address = EXCLUDED.address,
                        locality = EXCLUDED.locality, province = EXCLUDED.province,
                        lat = EXCLUDED.lat, lon = EXCLUDED.lon
                    """,
                    [
                        (
                            s.store_id,
                            s.chain,
                            s.bandera_name,
                            s.name,
                            s.address,
                            s.locality,
                            s.province,
                            s.lat,
                            s.lon,
                        )
                        for s in stores
                    ],
                )
                new_products = []
                with cur.copy(
                    "COPY tmp_prices (price_date, store_id, product_id, list_price,"
                    " promo_price, promo_text) FROM STDIN"
                ) as price_copy:
                    for p in prices:
                        price_copy.write_row(
                            (
                                price_date,
                                p.store_id,
                                p.product_id,
                                p.list_price,
                                p.promo_price,
                                p.promo_text,
                            )
                        )
                        counts[p.chain] = counts.get(p.chain, 0) + 1
                        if p.product_id not in seen_products:
                            seen_products.add(p.product_id)
                            new_products.append(
                                (
                                    p.product_id,
                                    p.is_ean,
                                    p.description,
                                    p.brand,
                                    p.size,
                                    p.size_unit,
                                    normalize_description(p.description, p.brand),
                                )
                            )
                with cur.copy(
                    "COPY tmp_products (product_id, is_ean, description, brand, size, size_unit,"
                    " search_text)"
                    " FROM STDIN"
                ) as product_copy:
                    for row in new_products:
                        product_copy.write_row(row)
            chains = sorted({s.chain for s in stores})
            log.info("Cargadas %d sucursales de %s", len(stores), ", ".join(chains))

        conn.execute(
            """
            INSERT INTO products (product_id, is_ean, description, brand, size, size_unit,
                                  search_text)
            SELECT product_id, is_ean, description, brand, size, size_unit, search_text
            FROM tmp_products
            ON CONFLICT (product_id) DO UPDATE SET
                description = EXCLUDED.description, brand = EXCLUDED.brand,
                size = EXCLUDED.size, size_unit = EXCLUDED.size_unit,
                search_text = EXCLUDED.search_text,
                -- Si cambió el texto, el embedding viejo ya no sirve.
                embedding = CASE
                    WHEN products.search_text IS DISTINCT FROM EXCLUDED.search_text THEN NULL
                    ELSE products.embedding
                END
            """
        )
        # Si una sucursal repite un producto en el mismo día, nos quedamos con el más barato.
        conn.execute(
            """
            INSERT INTO prices
            SELECT DISTINCT ON (price_date, store_id, product_id) *
            FROM tmp_prices
            ORDER BY price_date, store_id, product_id, list_price
            """
        )
        conn.execute(
            """
            UPDATE stores s SET catalog_size = c.n
            FROM (SELECT store_id, count(*) AS n FROM prices WHERE price_date = %s
                  GROUP BY store_id) c
            WHERE s.store_id = c.store_id
            """,
            (price_date,),
        )
    return counts
