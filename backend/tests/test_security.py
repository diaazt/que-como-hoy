import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app, get_optional_conn, get_recipe_llm
from app.schemas import MAX_INGREDIENTS, NutritionRequest, ShoppingRequest
from app.security import RateLimiter, limiter
from app.services import images

RECIPE = {
    "title": "Tarta de pollo",
    "people": 1,
    "servings": 4,
    "makes": "1 tarta",
    "prep_minutes": 40,
    "ingredients": [
        {
            "name": "pechuga de pollo",
            "quantity": 400,
            "unit": "g",
            "buy_quantity": 400,
            "search_query": "pechuga de pollo",
            "pantry_staple": False,
            "grams": 400,
            "name_en": "chicken, breast, raw",
        }
    ],
    "steps": ["Cocinar"],
    "healthy_changes": [],
}


@pytest.fixture
def settings(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "app_api_key", "clave-de-prueba")
    limiter.reset()
    yield s
    limiter.reset()


def test_app_key_is_required_when_configured(settings):
    client = TestClient(app)
    assert client.get("/promos/entities").status_code == 401
    assert client.get("/promos/entities", headers={"X-App-Key": "otra"}).status_code == 401
    ok = client.get("/promos/entities", headers={"X-App-Key": "clave-de-prueba"})
    assert ok.status_code == 200
    # Las fotos la pueden mandar en la URL.
    assert client.get("/promos/entities?key=clave-de-prueba").status_code == 200


def test_api_is_open_without_key(monkeypatch):
    monkeypatch.setattr(get_settings(), "app_api_key", "")
    assert TestClient(app).get("/promos/entities").status_code == 200


def test_rate_limit_answers_429(settings, monkeypatch):
    monkeypatch.setattr(settings, "rate_limits", {"promos": 2})
    client = TestClient(app, headers={"X-App-Key": "clave-de-prueba"})
    codes = [client.get("/promos/entities").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_rate_limiter_window():
    rl = RateLimiter()
    assert rl.check("g", "ip", 1, window=0.0)
    assert rl.check("g", "ip", 1, window=0.0)  # ventana vencida
    assert rl.check("g", "otra", 1)
    assert not rl.check("g", "otra", 1)


def test_long_dish_is_rejected(settings):
    app.dependency_overrides[get_recipe_llm] = lambda: None
    app.dependency_overrides[get_optional_conn] = lambda: None
    try:
        client = TestClient(app, headers={"X-App-Key": "clave-de-prueba"})
        resp = client.post("/recipes", json={"dish": "x" * 5000})
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_inflated_recipes_are_rejected():
    ShoppingRequest(recipe=RECIPE)
    NutritionRequest(recipe=RECIPE)
    big = {**RECIPE, "ingredients": RECIPE["ingredients"] * (MAX_INGREDIENTS + 1)}
    with pytest.raises(ValueError):
        ShoppingRequest(recipe=big)
    with pytest.raises(ValueError):
        NutritionRequest(recipe=big)
    long_name = {**RECIPE["ingredients"][0], "search_query": "a" * 5000}
    with pytest.raises(ValueError):
        ShoppingRequest(recipe={**RECIPE, "ingredients": [long_name]})
    huge = {**RECIPE["ingredients"][0], "grams": float("inf")}
    with pytest.raises(ValueError):
        NutritionRequest(recipe={**RECIPE, "ingredients": [huge]})
    with pytest.raises(ValueError):
        ShoppingRequest(recipe=RECIPE, chains=["coto"] * 100)


@pytest.mark.parametrize(
    "url",
    [
        "http://images.openfoodfacts.org/a.jpg",  # sin https
        "https://169.254.169.254/latest/meta-data",  # red interna
        "https://openfoodfacts.org.malo.com/a.jpg",
        "file:///etc/passwd",
    ],
)
def test_off_photo_only_from_open_food_facts(url):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if "api/v2/product" in request.url.path:
            return httpx.Response(200, json={"product": {"image_front_url": url}})
        return httpx.Response(200, content=b"x", headers={"content-type": "image/jpeg"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        assert images.fetch_off_photo(http, "7790742034502") is None
    assert len(seen) == 1  # nunca pidió la URL de afuera


def test_off_photo_too_big_is_skipped(monkeypatch):
    monkeypatch.setattr(images, "MAX_PHOTO_BYTES", 10)

    def handler(request: httpx.Request) -> httpx.Response:
        if "api/v2/product" in request.url.path:
            url = "https://images.openfoodfacts.org/a.jpg"
            return httpx.Response(200, json={"product": {"image_front_url": url}})
        return httpx.Response(200, content=b"x" * 100, headers={"content-type": "image/jpeg"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        assert images.fetch_off_photo(http, "7790742034502") is None


def test_cors_preflight_allows_web_app_without_key(settings):
    # El navegador no manda la clave en el preflight: tiene que pasar igual.
    resp = TestClient(app).options(
        "/recipes/stream",
        headers={
            "Origin": "http://localhost:8081",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-app-key",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://localhost:8081"


def test_cors_rejects_other_origins(settings):
    resp = TestClient(app).options(
        "/recipes/stream",
        headers={"Origin": "https://otro-sitio.com", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in resp.headers
