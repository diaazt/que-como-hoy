"""Datos de ejemplo de `docker compose up` contra un Postgres real.

Se saltea si no está definida TEST_DATABASE_URL.
"""

import os

import pytest

psycopg = pytest.importorskip("psycopg")
DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")


@pytest.fixture
def conn():
    from app.ingest.load import ensure_schema

    with psycopg.connect(DB_URL) as c:
        c.execute("DROP TABLE IF EXISTS prices, products, stores, foods CASCADE")
        ensure_schema(c)
        c.commit()
        yield c


def test_sample_data_loads_once(conn):
    from app.seed import load_sample_foods, load_sample_prices

    assert load_sample_prices(conn) is True
    assert load_sample_foods(conn) is True
    chains = conn.execute(
        "SELECT chain, count(*), min(catalog_size) FROM stores GROUP BY chain ORDER BY chain"
    ).fetchall()
    assert [c[0] for c in chains] == ["carrefour", "changomas", "coto", "dia", "disco", "vea"]
    assert all(c[2] > 1000 for c in chains), "cada sucursal tiene su catálogo contado"
    assert conn.execute("SELECT count(*) FROM foods").fetchone()[0] > 6000

    # Si ya hay datos (ej. el SEPA completo), no se pisan.
    assert load_sample_prices(conn) is False
    assert load_sample_foods(conn) is False


def test_sample_data_answers_from_the_obelisco(conn):
    from datetime import date

    from app.seed import load_sample_prices
    from app.services.shopping import nearest_stores

    load_sample_prices(conn)
    stores = nearest_stores(
        conn,
        ["carrefour", "changomas", "coto", "dia", "disco", "vea"],
        -34.6037,
        -58.3816,
        date(2026, 12, 10),
    )
    assert len(stores) == 6
