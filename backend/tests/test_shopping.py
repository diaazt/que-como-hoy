"""Flujo completo contra Postgres: carga SEPA -> embeddings -> lista de compras."""

import os
from datetime import date

import pytest

from app.ingest.embed import embed_missing
from app.ingest.load import load_sepa_zip
from app.schemas import Ingredient, Recipe, ShoppingRequest, Unit
from app.services.shopping import build_shopping_lists
from tests.fakes import HashEmbedder, KeywordChooserLLM

DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")


@pytest.fixture
def conn(sepa_zip):
    from app.db import connect

    with connect(DB_URL) as c:
        c.execute("DROP TABLE IF EXISTS prices, products, stores CASCADE")
        c.commit()
        load_sepa_zip(c, sepa_zip, date(2026, 12, 9))
        c.commit()
        from pgvector.psycopg import register_vector

        register_vector(c)
        embed_missing(c, HashEmbedder())
        yield c


def ing(name, qty, unit, pantry=False):
    return Ingredient(name=name, quantity=qty, unit=unit, search_query=name, pantry_staple=pantry)


RECIPE = Recipe(
    title="Tarta de pollo",
    servings=2,
    prep_minutes=40,
    ingredients=[
        ing("pechuga de pollo", 420, Unit.g),
        ing("tapas para tarta", 400, Unit.g),
        ing("sal", 5, Unit.g, pantry=True),
    ],
    steps=["..."],
    healthy_changes=["..."],
)


def test_shopping_lists_per_chain(conn):
    llm = KeywordChooserLLM()
    resp = build_shopping_lists(conn, llm, HashEmbedder(), ShoppingRequest(recipe=RECIPE))
    assert resp.price_date == "2026-12-09"
    by_chain = {sl.store.chain: sl for sl in resp.lists}
    assert set(by_chain) == {"vea", "disco"}
    assert llm.calls == 2  # una consulta por cadena

    vea = by_chain["vea"]
    assert vea.store.name == "Vea Caballito"
    assert [(i.ingredient, i.quantity, i.unit_label, i.cost) for i in vea.items] == [
        ("pechuga de pollo", 0.45, "kg", 4045.5)
    ]
    assert vea.items[0].promo_text == "2x1 jueves"
    assert vea.missing == ["tapas para tarta"]  # la sal se asume que está en casa

    disco = by_chain["disco"]
    assert [(i.ingredient, i.quantity, i.cost) for i in disco.items] == [
        ("tapas para tarta", 1, 2150.5)
    ]
    assert disco.missing == ["pechuga de pollo"]


def test_filter_chains(conn):
    req = ShoppingRequest(recipe=RECIPE, chains=["disco"])
    resp = build_shopping_lists(conn, KeywordChooserLLM(), HashEmbedder(), req)
    assert [sl.store.chain for sl in resp.lists] == ["disco"]
