"""Prueba de carga contra un Postgres real con pgvector.

Se saltea si no está definida TEST_DATABASE_URL, por ejemplo:
    TEST_DATABASE_URL=postgresql://qch:qch@localhost:5432/quecomohoy pytest
"""

import os
from datetime import date

import pytest

psycopg = pytest.importorskip("psycopg")
DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")


@pytest.fixture
def conn():
    with psycopg.connect(DB_URL) as c:
        c.execute("DROP TABLE IF EXISTS prices, products, stores CASCADE")
        c.commit()
        yield c


def test_load_is_idempotent(conn, sepa_zip):
    from app.ingest.load import load_sepa_zip

    day = date(2026, 12, 9)
    counts = load_sepa_zip(conn, sepa_zip, day)
    assert counts == {"vea": 1, "disco": 3}
    # Cargar el mismo día dos veces no duplica precios.
    load_sepa_zip(conn, sepa_zip, day)
    conn.commit()
    rows = conn.execute(
        "SELECT s.chain, p.description, pr.list_price, pr.promo_price FROM prices pr"
        " JOIN stores s USING (store_id) JOIN products p USING (product_id)"
        " ORDER BY s.chain, p.description"
    ).fetchall()
    assert [(r[0], r[1], float(r[2])) for r in rows] == [
        ("disco", "TAPAS PARA TARTA HOJALDRE X 400 GRS", 2150.5),
        ("disco", "TAPAS PARA TARTA INTEGRALES X 400 GRS", 2900.0),
        ("disco", "VINO MALBEC BOT-750-ml.", 9000.0),
        ("vea", "PECHUGA DE POLLO S/PIEL X KG", 8990.0),
    ]
    assert float(rows[3][3]) == 7990.0
    sizes = dict(conn.execute("SELECT store_id, catalog_size FROM stores").fetchall())
    assert sizes == {"9-1-180": 1, "9-2-200": 3}
