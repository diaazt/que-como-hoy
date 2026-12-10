from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, HTTPException

from app.config import get_settings
from app.db import get_conn
from app.llm.base import Embedder, LLMProvider
from app.llm.openai_provider import LLMError, OpenAIEmbedder, OpenAIProvider
from app.nutrition.service import compute_nutrition
from app.promos.api import router as promos_router
from app.schemas import (
    NutritionRequest,
    NutritionResponse,
    Recipe,
    RecipeRequest,
    ShoppingRequest,
    ShoppingResponse,
)
from app.services.recipes import generate_recipe
from app.services.shopping import NoPriceData, build_shopping_lists

app = FastAPI(title="¿Qué como hoy?", version="0.2.0")
app.include_router(promos_router)


def _require_key() -> str:
    settings = get_settings()
    if not settings.openai_api_key:
        raise HTTPException(status_code=503, detail="Falta configurar OPENAI_API_KEY")
    return settings.openai_api_key


def get_llm() -> LLMProvider:
    return OpenAIProvider(
        api_key=_require_key(),
        model=get_settings().openai_model,
        reasoning_effort=get_settings().openai_reasoning_effort or None,
    )


def get_embedder() -> Embedder:
    return OpenAIEmbedder(api_key=_require_key(), model=get_settings().openai_embedding_model)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/recipes", response_model=Recipe)
def create_recipe(request: RecipeRequest, llm: Annotated[LLMProvider, Depends(get_llm)]) -> Recipe:
    try:
        return generate_recipe(llm, request)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/shopping-list", response_model=ShoppingResponse)
def create_shopping_list(
    request: ShoppingRequest,
    llm: Annotated[LLMProvider, Depends(get_llm)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
) -> ShoppingResponse:
    try:
        return build_shopping_lists(
            conn, llm, embedder, request, web_prices=get_settings().enable_web_prices
        )
    except NoPriceData as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/nutrition", response_model=NutritionResponse)
def create_nutrition(
    request: NutritionRequest,
    llm: Annotated[LLMProvider, Depends(get_llm)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
) -> NutritionResponse:
    try:
        return compute_nutrition(conn, llm, embedder, request.recipe)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
