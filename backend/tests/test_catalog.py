"""Catálogo propio: platos, ingredientes, reglas y que nada de eso use IA."""

import csv
import gzip
import os
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import catalog
from app.schemas import RecipeRequest, ShoppingRequest
from app.services.recipes import generate_recipe, stream_recipe

pytestmark = pytest.mark.catalog
DB_URL = os.environ.get("TEST_DATABASE_URL")
SAMPLE = Path(__file__).resolve().parents[1] / "sample_data"


class NoAI:
    """Modelo y embeddings que hacen fallar el test si alguien los usa."""

    def generate_structured(self, **kwargs):
        raise AssertionError("no debería preguntarle al modelo")

    def stream_structured(self, **kwargs):
        raise AssertionError("no debería preguntarle al modelo")

    def embed(self, texts):
        raise AssertionError("no debería pedir embeddings")


def test_every_dish_uses_known_ingredients_with_usda_food():
    with gzip.open(SAMPLE / "foods.csv.gz", "rt") as f:
        foods = {int(r["fdc_id"]) for r in csv.DictReader(f)}
    assert len(catalog.dishes()) >= 60  # 35 platos con sus otros nombres
    for name, recipe in catalog.dishes().items():
        assert recipe.ingredients, name
        for ing in recipe.ingredients:
            rules = catalog.ingredient(ing.name)
            assert rules is not None, (name, ing.name)
            assert rules.fdc_id in foods, (name, ing.name)
            assert ing.buy_quantity >= ing.quantity, (name, ing.name)
        # Los pasos no repiten cantidades: así se pueden escalar.
        assert not any(" g " in s or " ml " in s for s in recipe.steps), name


def test_dish_photos_exist():
    from app.services.images import DISH_DIR

    for name in set(catalog.dish_photos().values()):
        assert (DISH_DIR / name).exists(), name


@pytest.mark.parametrize(
    ("ingredient", "description", "score"),
    [
        ("pechuga de pollo", "SUPREMAS DE POLLO GRANJA DEL SOL BOLSA X 360 GRS", 5),
        ("pechuga de pollo", "PECH POLLO S/PIEL X KG", 5),
        ("pechuga de pollo", "MILANESA DE POLLO PREMIUM X 500 GRS", None),
        ("pechuga de pollo", "PECHUGA DE PAVO FET 150G", None),
        ("cebolla", "CEBOLLA X KG", 5),
        ("cebolla", "GRISINES DE CEBOLLA X 180 GRS", None),
        ("cebolla", "CEBOLLA DE VERDEO X ATADO", None),
        ("papa", "PAPA CEPILLADA X KG", 5),
        ("papa", "PAPAYA X KG", None),
        ("papa", "PAPAS FRITAS LAYS X 77 GRS", None),
        ("arroz", "ARROZ DOBLE GALLO X 500 GRS", 3),
        ("arroz", "ARROZ INTEGRAL GALLO CAJA X 1 KG", 4),
        ("arroz", "VINAGRE DE ARROZ CASALTA BOT 1 LTR", None),
        ("tapas para tarta", "TAPA PASCUALINA HOJALDRE CARREFOUR X 2 UNI", 2),
        ("tapas para tarta", "TAPAS PARA TARTA INTEGRALES X 400 GRS", 4),
        ("tomate", "PURE DE TOMATE ARCOR BRIK X 520 GRS", None),
        ("tomate triturado", "PURE DE TOMATE ARCOR BRIK X 520 GRS", 4),
    ],
)
def test_rules_decide_without_ai(ingredient, description, score):
    assert catalog.ingredient(ingredient).judge(description) == score


def test_catalog_recipe_without_ai():
    recipe = generate_recipe(NoAI(), RecipeRequest(dish="Tarta de Pollo", people=2))
    assert recipe.title == "Tarta de pollo" and recipe.people == 2
    assert recipe.makes == "1 tarta de 26 cm"
    six = generate_recipe(NoAI(), RecipeRequest(dish="tarta de pollo", people=6))
    assert six.makes == "2 tartas de 26 cm"
    events = list(stream_recipe(NoAI(), RecipeRequest(dish="Locro", people=4)))
    assert [e["type"] for e in events] == ["done"]


def test_other_names_find_the_dish():
    assert catalog.dish("Pascualina") is catalog.dish("Tarta pascualina")
    assert catalog.dish("tarta de alcauciles") is None


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_shopping_list_for_catalog_dish_without_ai(sepa_zip):
    from app.db import connect
    from app.ingest.load import load_sepa_zip
    from app.services.shopping import build_shopping_lists

    with connect(DB_URL) as conn:
        conn.execute("DROP TABLE IF EXISTS prices, products, stores CASCADE")
        conn.commit()
        load_sepa_zip(conn, sepa_zip, date(2026, 12, 9))
        conn.commit()
        recipe = generate_recipe(NoAI(), RecipeRequest(dish="tarta de pollo", people=4))
        resp = build_shopping_lists(
            conn, NoAI(), NoAI(), ShoppingRequest(recipe=recipe), cache=True
        )
    found = {
        item.ingredient: item.product
        for lists in resp.modes.values()
        for sl in lists
        for item in sl.items
    }
    assert "PECHUGA DE POLLO" in found["pechuga de pollo"]
    assert "TAPAS PARA TARTA" in found["tapas para tarta"]


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_catalog_macros_without_ai():
    from app.db import connect
    from app.ingest.load import ensure_schema
    from app.nutrition.service import compute_nutrition
    from app.seed import load_sample_foods

    with connect(DB_URL) as conn:
        ensure_schema(conn)
        conn.execute("TRUNCATE foods")
        conn.commit()
        load_sample_foods(conn)
        recipe = catalog.dish("tarta de pollo")
        resp = compute_nutrition(conn, NoAI(), NoAI(), recipe)
    assert resp.unmatched == []
    assert {i.ingredient for i in resp.items} >= {"pechuga de pollo", "cebolla", "huevo"}
    assert resp.per_serving.protein_g > 30


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_catalog_dish_photo_without_ai(monkeypatch):
    from app.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "app_api_key", "")
    monkeypatch.setattr(s, "database_url", DB_URL)
    monkeypatch.setattr(s, "openai_api_key", "")  # sin clave: si intentara la IA daría 503
    monkeypatch.setattr(s, "ai_dish_images", False)
    from app.main import app

    client = TestClient(app)
    assert client.get("/dish-image", params={"dish": "Locro"}).status_code == 200
    # Sin foto propia: la del ingrediente principal (el choclo... o lo primero con foto).
    assert client.get("/dish-image", params={"dish": "Tarta de choclo"}).status_code == 200
