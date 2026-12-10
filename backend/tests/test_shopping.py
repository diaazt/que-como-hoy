"""Flujo completo contra Postgres: carga SEPA -> embeddings -> lista de compras."""

import os
from datetime import date

import pytest

from app.ingest.embed import embed_missing
from app.ingest.load import load_sepa_zip
from app.schemas import Ingredient, Recipe, ShoppingRequest, Unit
from app.services.shopping import build_shopping_lists, iter_shopping_lists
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
    return Ingredient(
        name=name,
        quantity=qty,
        unit=unit,
        buy_quantity=qty,
        search_query=name,
        pantry_staple=pantry,
        grams=qty,
        name_en=name,
    )


RECIPE = Recipe(
    title="Tarta de pollo",
    people=2,
    servings=4,
    makes="1 tarta de 26 cm",
    prep_minutes=40,
    ingredients=[
        ing("pechuga de pollo", 420, Unit.g),
        ing("tapas para tarta", 400, Unit.g),
        ing("sal", 5, Unit.g, pantry=True),
    ],
    steps=["..."],
    healthy_changes=["..."],
)


HEALTH = {"integral": 5, "hojaldre": 2, "pechuga": 5}


def lists(resp, mode):
    return {sl.store.chain: sl for sl in resp.modes[mode]}


def test_shopping_lists_per_chain(conn):
    llm = KeywordChooserLLM(HEALTH)
    resp = build_shopping_lists(conn, llm, HashEmbedder(), ShoppingRequest(recipe=RECIPE))
    assert resp.price_date == "2026-12-09"
    assert set(resp.modes) == {"cheapest", "balanced", "healthiest"}
    assert llm.calls == 2  # una consulta por cadena (2 ingredientes), sirve para los tres modos

    vea = lists(resp, "balanced")["vea"]
    assert vea.store.name == "Vea Caballito"
    assert [(i.ingredient, i.quantity, i.unit_label, i.cost) for i in vea.items] == [
        ("pechuga de pollo", 0.45, "kg", 4045.5)
    ]
    assert vea.items[0].promo_text == "2x1 jueves"
    assert vea.missing == ["tapas para tarta"]  # la sal se asume que está en casa


def test_modes_trade_price_for_health(conn):
    resp = build_shopping_lists(
        conn, KeywordChooserLLM(HEALTH), HashEmbedder(), ShoppingRequest(recipe=RECIPE)
    )
    picks = {
        mode: [(i.product, i.cost, i.health_score) for i in lists(resp, mode)["disco"].items]
        for mode in resp.modes
    }
    hojaldre = ("TAPAS PARA TARTA HOJALDRE X 400 GRS", 2150.5, 2)
    integral = ("TAPAS PARA TARTA INTEGRALES X 400 GRS", 2900.0, 5)
    assert picks["cheapest"] == [hojaldre]
    # 35 % más caras pero 3 puntos más sanas: en equilibrado conviene la integral.
    assert picks["balanced"] == [integral]
    assert picks["healthiest"] == [integral]
    disco = lists(resp, "cheapest")["disco"]
    assert disco.items[0].alternatives == 1
    assert disco.avg_health == 2.0


def test_filter_chains(conn):
    req = ShoppingRequest(recipe=RECIPE, chains=["disco"])
    resp = build_shopping_lists(conn, KeywordChooserLLM(), HashEmbedder(), req)
    assert [sl.store.chain for sl in resp.modes["balanced"]] == ["disco"]


def test_prefers_bigger_store_nearby(conn):
    """Una sucursal chica más cerca pierde contra una completa a pocas cuadras."""
    from app.services.shopping import nearest_stores

    conn.execute(
        "INSERT INTO stores VALUES ('9-2-999', 'disco', 'Disco', 'Disco Express', 'Corrientes 1',"
        " 'CABA', 'AR-C', -34.5812, -58.4108, 1)"
    )
    conn.execute(
        "INSERT INTO prices VALUES ('2026-12-09', '9-2-999', '7790000000028', 2000, NULL, NULL)"
    )
    stores = nearest_stores(conn, ["disco"], -34.5815, -58.4110, date(2026, 12, 9))
    assert [s.store_id for s in stores] == ["9-2-200"]
    # Pero si la completa queda lejos, gana la cercana.
    conn.execute("UPDATE stores SET lat = -34.9, lon = -57.9 WHERE store_id = '9-2-200'")
    stores = nearest_stores(conn, ["disco"], -34.5815, -58.4110, date(2026, 12, 9))
    assert [s.store_id for s in stores] == ["9-2-999"]


def test_missing_items_come_from_another_store_of_the_chain(conn):
    """Vea Caballito no tiene tapas; otra Vea cercana con catálogo grande sí."""
    conn.execute(
        "INSERT INTO stores VALUES ('9-1-777', 'vea', 'Vea', 'Vea Almagro', 'Rivadavia 4000',"
        " 'CABA', 'AR-C', -34.6000, -58.3800, 500)"
    )
    conn.execute(
        "INSERT INTO prices VALUES ('2026-12-09', '9-1-777', '7790000000028', 2300, NULL, NULL)"
    )
    req = ShoppingRequest(recipe=RECIPE, chains=["vea"], lat=-34.6100, lon=-58.4300)
    resp = build_shopping_lists(conn, KeywordChooserLLM(HEALTH), HashEmbedder(), req)
    vea = resp.modes["balanced"][0]
    assert vea.store.store_id == "9-1-180"
    assert vea.missing == []
    by_ing = {i.ingredient: i for i in vea.items}
    assert by_ing["pechuga de pollo"].other_store is None
    assert by_ing["tapas para tarta"].other_store.store_id == "9-1-777"
    assert by_ing["tapas para tarta"].cost == 2300


def test_online_price_is_the_last_fallback(conn):
    """Sin otra sucursal que lo tenga, se usa el precio online, solo si está activado."""
    from app.ingest.web_catalog import WebProduct, load_web_products

    tapas = WebProduct(
        product_id="7790000009999",
        description="Tapas Para Tarta Pascualina Integral",
        brand="La Salteña",
        size=400.0,
        size_unit="g",
        list_price=2400.0,
    )
    load_web_products(conn, "vea", [tapas], date(2026, 12, 9))
    embed_missing(conn, HashEmbedder())
    req = ShoppingRequest(recipe=RECIPE, chains=["vea"], lat=-34.6100, lon=-58.4300)

    off = build_shopping_lists(conn, KeywordChooserLLM(HEALTH), HashEmbedder(), req)
    assert off.modes["balanced"][0].missing == ["tapas para tarta"]

    on = build_shopping_lists(conn, KeywordChooserLLM(HEALTH), HashEmbedder(), req, web_prices=True)
    vea = on.modes["balanced"][0]
    assert vea.store.store_id == "9-1-180"
    assert vea.missing == []
    item = {i.ingredient: i for i in vea.items}["tapas para tarta"]
    assert item.other_store.online is True
    assert item.other_store.store_id == "web-vea"
    assert item.cost == 2400


def test_stream_sends_each_chain_as_it_finishes(conn):
    from app.db import connect

    llm = KeywordChooserLLM(HEALTH)
    events = list(
        iter_shopping_lists(
            conn,
            llm,
            HashEmbedder(),
            ShoppingRequest(recipe=RECIPE),
            connect=lambda: connect(DB_URL),
        )
    )
    assert events[0]["type"] == "start"
    assert events[0]["price_date"] == "2026-12-09"
    assert {st.chain for st in events[0]["stores"]} == {"vea", "disco"}
    chains = [e for e in events if e["type"] == "chain"]
    assert {e["store"].chain for e in chains} == {"vea", "disco"}
    for e in chains:
        assert set(e["modes"]) == {"cheapest", "balanced", "healthiest"}
        assert all(sl.store == e["store"] for sl in e["modes"].values())
    assert events[-1]["type"] == "done"
    assert events[-1]["timings"]["total"] >= 0


def test_same_question_comes_from_the_cache(conn):
    conn.execute("DROP TABLE IF EXISTS match_memory")
    conn.commit()
    llm = KeywordChooserLLM(HEALTH)
    request = ShoppingRequest(recipe=RECIPE)
    first = build_shopping_lists(conn, llm, HashEmbedder(), request, cache=True)
    assert llm.calls == 1  # una sola consulta para las dos cadenas
    again = build_shopping_lists(conn, llm, HashEmbedder(), request, cache=True)
    assert llm.calls == 1  # no volvió a preguntar
    assert again == first


def test_product_memory_survives_price_changes(conn):
    """Lo que el modelo dijo de un producto vale aunque cambie el precio o el día."""
    conn.execute("DROP TABLE IF EXISTS match_memory")
    conn.commit()
    request = ShoppingRequest(recipe=RECIPE)
    build_shopping_lists(conn, KeywordChooserLLM(HEALTH), HashEmbedder(), request, cache=True)
    conn.execute("UPDATE prices SET list_price = list_price * 1.1")
    conn.commit()
    llm = KeywordChooserLLM(HEALTH)
    later = build_shopping_lists(conn, llm, HashEmbedder(), request, cache=True)
    assert llm.calls == 0
    assert any(
        item.product_id for lists in later.modes.values() for sl in lists for item in sl.items
    )


class FailsForLLM(KeywordChooserLLM):
    """Falla siempre que la consulta mencione `word`."""

    def __init__(self, word):
        super().__init__(HEALTH)
        self.word = word

    def generate_structured(self, *, system, user, schema):
        if self.word in user:
            raise RuntimeError("el modelo no respondió")
        return super().generate_structured(system=system, user=user, schema=schema)


def test_one_chain_failing_does_not_lose_the_others(conn):
    llm = FailsForLLM("HOJALDRE")  # solo Disco vende tapas de hojaldre
    events = list(iter_shopping_lists(conn, llm, HashEmbedder(), ShoppingRequest(recipe=RECIPE)))
    kinds = {(e["type"], e["store"].chain) for e in events if "store" in e}
    assert kinds == {("chain", "vea"), ("skipped", "disco")}


def test_all_chains_failing_raises(conn):
    with pytest.raises(RuntimeError):
        build_shopping_lists(
            conn, FailsForLLM("id="), HashEmbedder(), ShoppingRequest(recipe=RECIPE)
        )
