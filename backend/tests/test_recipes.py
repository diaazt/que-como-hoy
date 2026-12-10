import json
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_optional_conn, get_recipe_llm
from app.schemas import Ingredient, Recipe, RecipeRequest, Unit
from app.services.recipes import dish_key, generate_recipe, stream_recipe

FAKE_RECIPE = Recipe(
    title="Tarta de pollo liviana",
    people=2,
    servings=4,
    makes="1 tarta de 26 cm",
    prep_minutes=45,
    ingredients=[
        Ingredient(
            name="pechuga de pollo",
            quantity=400,
            unit=Unit.g,
            buy_quantity=500,
            search_query="pechuga de pollo",
            pantry_staple=False,
            grams=400,
            name_en="chicken breast, raw",
        ),
        Ingredient(
            name="sal",
            quantity=5,
            unit=Unit.g,
            buy_quantity=5,
            search_query="sal fina",
            pantry_staple=True,
            grams=5,
            name_en="salt, table",
        ),
    ],
    steps=["Cocinar el pollo", "Armar la tarta"],
    healthy_changes=["Pollo a la plancha en lugar de frito"],
)


class FakeLLM:
    def __init__(self):
        self.calls = []

    def generate_structured(self, *, system, user, schema):
        self.calls.append((system, user, schema))
        return FAKE_RECIPE

    def stream_structured(self, *, system, user, schema):
        """Simula al modelo escribiendo el JSON de a poco."""
        self.calls.append((system, user, schema))
        full = FAKE_RECIPE.model_dump(mode="json")
        ing = full["ingredients"]
        yield {"title": "Tarta de po"}
        yield {"title": full["title"], "servings": 2, "prep_minutes": 45}
        yield {
            **{k: full[k] for k in ("title", "servings", "prep_minutes")},
            "ingredients": [ing[0]],
        }
        yield {
            **{k: full[k] for k in ("title", "servings", "prep_minutes")},
            "ingredients": ing,
            "steps": ["Cocinar"],
        }
        yield {**full, "healthy_changes": []}
        yield FAKE_RECIPE


def test_generate_recipe_passes_dish_and_people():
    llm = FakeLLM()
    recipe = generate_recipe(llm, RecipeRequest(dish="tarta de pollo", people=3))
    assert recipe == FAKE_RECIPE.model_copy(update={"people": 3})
    _, user, schema = llm.calls[0]
    assert "tarta de pollo" in user and "3 personas" in user
    assert "Referencias para este plato" in user and "tarta" in user
    assert schema is Recipe


def test_recipes_endpoint():
    app.dependency_overrides[get_recipe_llm] = FakeLLM
    app.dependency_overrides[get_optional_conn] = lambda: None
    try:
        client = TestClient(app)
        resp = client.post("/recipes", json={"dish": "tarta de pollo"})
        assert resp.status_code == 200
        assert resp.json()["title"] == "Tarta de pollo liviana"
        assert client.post("/recipes", json={"dish": ""}).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_dish_key_ignores_case_accents_and_spaces():
    assert dish_key("  Tarta de POLLO ") == dish_key("tarta de pollo")
    assert dish_key("Guiso de lentejas!") == dish_key("guiso de lentéjas")
    assert dish_key("ñoquis") == "noquis"


def test_default_is_one_person_and_old_apps_still_work():
    assert RecipeRequest(dish="tarta de pollo").people == 1
    assert RecipeRequest.model_validate({"dish": "tarta", "servings": 3}).people == 3


DB_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_same_dish_comes_from_cache():
    from app.db import connect

    with connect(DB_URL) as conn:
        conn.execute("DROP TABLE IF EXISTS recipe_cache")
        llm = FakeLLM()
        first = generate_recipe(llm, RecipeRequest(dish="Tarta de pollo", people=2), conn)
        again = generate_recipe(llm, RecipeRequest(dish="tarta de  pollo", people=2), conn)
        other = generate_recipe(llm, RecipeRequest(dish="tarta de pollo", people=3), conn)
        more = generate_recipe(llm, RecipeRequest(dish="tarta de pollo", people=6), conn)
        assert first == again == FAKE_RECIPE
        assert len(llm.calls) == 1  # otra cantidad de personas se escala sin el modelo
        # Una tarta rinde 4: para 3 es la misma tarta, para 6 son dos.
        assert other.people == 3 and other.makes == "1 tarta de 26 cm"
        assert other.ingredients == FAKE_RECIPE.ingredients
        assert more.people == 6 and more.makes == "2 tartas de 26 cm"
        assert more.ingredients[0].quantity == 800 and more.ingredients[0].buy_quantity == 800


def test_scale_per_person_dish():
    from app.services.recipes import scale_recipe

    bife = FAKE_RECIPE.model_copy(
        update={
            "title": "Bife con ensalada",
            "people": 2,
            "servings": 2,
            "makes": "2 bifes de chorizo",
            "ingredients": [
                FAKE_RECIPE.ingredients[0].model_copy(
                    update={
                        "name": "bife de chorizo",
                        "quantity": 600,
                        "buy_quantity": 600,
                        "grams": 600,
                    }
                ),
                Ingredient(
                    name="queso rallado",
                    quantity=40,
                    unit=Unit.g,
                    buy_quantity=150,
                    search_query="queso rallado",
                    pantry_staple=False,
                    grams=40,
                    name_en="cheese, parmesan, grated",
                ),
                Ingredient(
                    name="morrón",
                    quantity=0.5,
                    unit=Unit.unidad,
                    buy_quantity=1,
                    search_query="morron",
                    pantry_staple=False,
                    grams=75,
                    name_en="peppers, sweet, red, raw",
                ),
            ],
        }
    )
    one = scale_recipe(bife, "bife de chorizo con ensalada", 1)
    assert one.people == 1 and one.servings == 1 and one.makes == "1 bifes de chorizo"
    by_name = {i.name: i for i in one.ingredients}
    assert by_name["bife de chorizo"].quantity == 300
    assert by_name["queso rallado"].quantity == 20
    assert by_name["queso rallado"].buy_quantity == 150  # lo mínimo que se vende
    assert by_name["morrón"].quantity == 0.5 and by_name["morrón"].buy_quantity == 1
    four = scale_recipe(bife, "bife de chorizo con ensalada", 4)
    by_name = {i.name: i for i in four.ingredients}
    assert by_name["bife de chorizo"].quantity == 1200
    assert by_name["morrón"].quantity == 1 and by_name["morrón"].buy_quantity == 1
    assert four.makes == "4 bifes de chorizo"


def test_stream_sends_only_finished_parts_and_ingredients_once():
    events = list(stream_recipe(FakeLLM(), RecipeRequest(dish="tarta de pollo", people=2)))
    types = [e["type"] for e in events]
    assert types[-1] == "done" and events[-1]["recipe"]["title"] == "Tarta de pollo liviana"
    assert types.count("ingredients") == 1
    ready = next(e["recipe"] for e in events if e["type"] == "ingredients")
    assert [i["name"] for i in ready["ingredients"]] == ["pechuga de pollo", "sal"]
    # Antes de cerrar la lista, el último ingrediente (a medio escribir) no se manda.
    first = events[0]["recipe"]
    assert first["title"] == "Tarta de pollo liviana" and "ingredients" not in first


def test_stream_endpoint_is_ndjson():
    app.dependency_overrides[get_recipe_llm] = FakeLLM
    app.dependency_overrides[get_optional_conn] = lambda: None
    try:
        resp = TestClient(app).post("/recipes/stream", json={"dish": "tarta de pollo"})
        lines = [json.loads(line) for line in resp.text.splitlines()]
        assert resp.headers["content-type"].startswith("application/x-ndjson")
        assert lines[-1]["type"] == "done"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_dish_image_is_generated_once(monkeypatch):
    from app.db import connect
    from app.services import images

    calls = []

    def fake_generate(client, model, dish):
        calls.append(dish)
        return b"\xff\xd8jpeg"

    monkeypatch.setattr(images, "generate_image", fake_generate)
    with connect(DB_URL) as conn:
        conn.execute("DROP TABLE IF EXISTS dish_images")
        assert images.dish_image(conn, object(), "m", "Tarta de pollo") == b"\xff\xd8jpeg"
        assert images.dish_image(conn, object(), "m", "tarta de  pollo") == b"\xff\xd8jpeg"
    assert calls == ["Tarta de pollo"]
