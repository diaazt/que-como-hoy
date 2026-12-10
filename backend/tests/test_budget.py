"""Tope diario de OpenAI y fotos sin IA. Nada de esto llama a OpenAI."""

import os

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.llm import budget
from app.llm.openai_provider import BudgetExceeded, OpenAIProvider
from app.main import app

DB_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(autouse=True)
def vector_extension():
    """app.db.connect necesita pgvector instalado; en una base nueva todavía no está."""
    if DB_URL:
        import psycopg

        with psycopg.connect(DB_URL, autocommit=True) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            conn.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")


class NoNetworkClient:
    """Cliente falso: si alguien intenta llamar a OpenAI, el test falla."""

    def __getattr__(self, name):
        raise AssertionError("no debería llamar a OpenAI")


def test_budget_counts_in_memory_without_db(monkeypatch):
    monkeypatch.setattr(get_settings(), "daily_openai_limits", {"texto": 2})
    monkeypatch.setattr(get_settings(), "database_url", "postgresql://x:x@127.0.0.1:1/x")
    budget._memory.clear()
    budget.charge("texto")
    budget.charge("texto")
    with pytest.raises(BudgetExceeded):
        budget.charge("texto")
    budget.charge("fotos")  # sin tope


def test_provider_stops_before_calling_openai(monkeypatch):
    monkeypatch.setattr(get_settings(), "daily_openai_limits", {"texto": 1})
    monkeypatch.setattr(get_settings(), "database_url", "postgresql://x:x@127.0.0.1:1/x")
    budget._memory.clear()
    budget.charge("texto")
    llm = OpenAIProvider(api_key="x", model="m", client=NoNetworkClient(), budget=True)
    with pytest.raises(BudgetExceeded):
        llm.generate_structured(system="s", user="u", schema=None)


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_budget_is_stored_per_day(monkeypatch):
    from app.db import connect

    monkeypatch.setattr(get_settings(), "daily_openai_limits", {"texto": 2})
    monkeypatch.setattr(get_settings(), "database_url", DB_URL)
    with connect(DB_URL) as conn:
        conn.execute("DROP TABLE IF EXISTS openai_usage")
        conn.commit()
    budget.charge("texto")
    budget.charge("texto")
    with pytest.raises(BudgetExceeded):
        budget.charge("texto")
    with connect(DB_URL) as conn:
        assert conn.execute("SELECT calls FROM openai_usage").fetchone()[0] == 3


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_unknown_ingredient_photo_is_404_without_ai(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "app_api_key", "")
    monkeypatch.setattr(s, "database_url", DB_URL)
    monkeypatch.setattr(s, "openai_api_key", "")  # sin clave: si intentara la IA daría 503
    client = TestClient(app)
    assert client.get("/product-image", params={"ingredient": "cebolla"}).status_code == 200
    resp = client.get("/product-image", params={"ingredient": "fruta del dragón"})
    assert resp.status_code == 404


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_dish_photo_is_404_when_ai_photos_are_off(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "app_api_key", "")
    monkeypatch.setattr(s, "database_url", DB_URL)
    monkeypatch.setattr(s, "openai_api_key", "x")
    monkeypatch.setattr(s, "ai_dish_images", False)
    resp = TestClient(app).get("/dish-image", params={"dish": "plato que no existe"})
    assert resp.status_code == 404
