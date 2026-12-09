from fastapi.testclient import TestClient

from app.main import app, get_llm
from app.schemas import Ingredient, Recipe, RecipeRequest, Unit
from app.services.recipes import generate_recipe

FAKE_RECIPE = Recipe(
    title="Tarta de pollo liviana",
    servings=2,
    prep_minutes=45,
    ingredients=[
        Ingredient(
            name="pechuga de pollo",
            quantity=400,
            unit=Unit.g,
            search_query="pechuga de pollo",
            pantry_staple=False,
            grams=400,
            name_en="chicken breast, raw",
        ),
        Ingredient(
            name="sal",
            quantity=5,
            unit=Unit.g,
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


def test_generate_recipe_passes_dish_and_servings():
    llm = FakeLLM()
    recipe = generate_recipe(llm, RecipeRequest(dish="tarta de pollo", servings=3))
    assert recipe == FAKE_RECIPE
    _, user, schema = llm.calls[0]
    assert "tarta de pollo" in user and "3" in user
    assert schema is Recipe


def test_recipes_endpoint():
    app.dependency_overrides[get_llm] = FakeLLM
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
