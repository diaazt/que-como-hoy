import json
from collections.abc import Iterator
from typing import Annotated

import httpx
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAI, OpenAIError

from app.config import get_settings
from app.db import connect, get_conn
from app.llm.base import Embedder, LLMProvider
from app.llm.openai_provider import BudgetExceeded, LLMError, OpenAIEmbedder, OpenAIProvider
from app.nutrition.service import compute_nutrition
from app.promos.api import router as promos_router
from app.schemas import (
    DISH_MAX,
    NutritionRequest,
    NutritionResponse,
    Recipe,
    RecipeRequest,
    ShoppingRequest,
    ShoppingResponse,
)
from app.security import rate_limit, require_app_key, warn_if_open
from app.services.images import dish_image, ingredient_image, product_photo
from app.services.recipes import generate_recipe, stream_recipe
from app.services.shopping import NoPriceData, build_shopping_lists, iter_shopping_lists

app = FastAPI(title="¿Qué como hoy?", version="0.2.0", dependencies=[Depends(require_app_key)])
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-App-Key"],
)
app.include_router(promos_router, dependencies=[Depends(rate_limit("promos"))])
warn_if_open()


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
        budget=True,
    )


def get_recipe_llm() -> LLMProvider:
    settings = get_settings()
    return OpenAIProvider(
        api_key=_require_key(),
        model=settings.openai_model,
        reasoning_effort=settings.openai_recipe_reasoning_effort or None,
        budget=True,
    )


def get_optional_conn() -> Iterator[psycopg.Connection | None]:
    """Conexión para el caché de recetas; si la base no está, la receta se genera igual."""
    try:
        conn = connect()
    except psycopg.Error:
        yield None
        return
    with conn:
        yield conn


def get_embedder() -> Embedder:
    return OpenAIEmbedder(
        api_key=_require_key(), model=get_settings().openai_embedding_model, budget=True
    )


def _llm_http_error(exc: LLMError) -> HTTPException:
    # El tope diario no es una falla del modelo: 429 para que la app muestre el aviso tal cual.
    status = 429 if isinstance(exc, BudgetExceeded) else 502
    return HTTPException(status_code=status, detail=str(exc))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/recipes", response_model=Recipe, dependencies=[Depends(rate_limit("recipes"))])
def create_recipe(
    request: RecipeRequest,
    llm: Annotated[LLMProvider, Depends(get_recipe_llm)],
    conn: Annotated[psycopg.Connection | None, Depends(get_optional_conn)],
) -> Recipe:
    try:
        return generate_recipe(llm, request, conn)
    except LLMError as exc:
        raise _llm_http_error(exc) from exc


@app.post("/recipes/stream", dependencies=[Depends(rate_limit("recipes"))])
def create_recipe_stream(
    request: RecipeRequest,
    llm: Annotated[OpenAIProvider, Depends(get_recipe_llm)],
    conn: Annotated[psycopg.Connection | None, Depends(get_optional_conn)],
) -> StreamingResponse:
    """La receta en NDJSON a medida que se escribe (ver stream_recipe)."""

    def lines():
        try:
            for event in stream_recipe(llm, request, conn):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except Exception as exc:  # el stream ya empezó: el error va como evento
            detail = str(exc) if isinstance(exc, LLMError) else "No pudimos generar la receta"
            yield json.dumps({"type": "error", "detail": detail}, ensure_ascii=False) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.get("/dish-image", dependencies=[Depends(rate_limit("images"))])
def get_dish_image(
    dish: Annotated[str, Query(min_length=2, max_length=DISH_MAX)],
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
) -> Response:
    """Foto del plato en JPEG. La primera vez se genera (~6 s); después sale de la base.

    Con las fotos con IA apagadas o el tope del día alcanzado, un plato nuevo da 404 y la
    app lo muestra sin foto.
    """
    settings = get_settings()
    # Sin clave igual salen las fotos del catálogo y las ya guardadas.
    use_ai = settings.ai_dish_images and settings.openai_api_key
    client = OpenAI(api_key=settings.openai_api_key) if use_ai else None
    try:
        image = dish_image(conn, client, settings.openai_image_model, dish)
    except BudgetExceeded:
        image = None
    except OpenAIError as exc:
        raise HTTPException(status_code=502, detail="No pudimos generar la foto") from exc
    if image is None:
        raise HTTPException(status_code=404, detail="Todavía no hay foto de este plato")
    return Response(
        image, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=604800"}
    )


@app.get("/product-image", dependencies=[Depends(rate_limit("images"))])
def get_product_image(
    ingredient: Annotated[str, Query(min_length=2, max_length=DISH_MAX)],
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
    ean: Annotated[str | None, Query(max_length=14)] = None,
) -> Response:
    """Foto del producto: la del envase (Open Food Facts) si existe, si no la del ingrediente.

    No usa IA: si no hay ninguna de las dos, 404 y la app deja el recuadro vacío.
    """
    image = None
    if ean:
        with httpx.Client(timeout=4.0, follow_redirects=True) as http:
            image = product_photo(conn, http, ean)
    if image is None:
        image = ingredient_image(conn, ingredient)
    if image is None:
        raise HTTPException(status_code=404, detail="No hay foto de este producto")
    return Response(
        image, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=604800"}
    )


@app.post(
    "/shopping-list",
    response_model=ShoppingResponse,
    dependencies=[Depends(rate_limit("shopping"))],
)
def create_shopping_list(
    request: ShoppingRequest,
    llm: Annotated[LLMProvider, Depends(get_llm)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
) -> ShoppingResponse:
    try:
        return build_shopping_lists(
            conn,
            llm,
            embedder,
            request,
            web_prices=get_settings().enable_web_prices,
            connect=connect,
            cache=True,
        )
    except NoPriceData as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMError as exc:
        raise _llm_http_error(exc) from exc


@app.post("/shopping-list/stream", dependencies=[Depends(rate_limit("shopping"))])
def create_shopping_list_stream(
    request: ShoppingRequest,
    llm: Annotated[LLMProvider, Depends(get_llm)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
) -> StreamingResponse:
    """Las listas en NDJSON: una línea por cadena apenas termina (ver iter_shopping_lists).

    La conexión se abre dentro del stream: las dependencias de FastAPI se cierran antes de
    que termine una StreamingResponse.
    """

    def lines():
        try:
            with connect() as conn:
                events = iter_shopping_lists(
                    conn,
                    llm,
                    embedder,
                    request,
                    web_prices=get_settings().enable_web_prices,
                    connect=connect,
                    cache=True,
                )
                for event in events:
                    yield json.dumps(jsonable_encoder(event), ensure_ascii=False) + "\n"
        except Exception as exc:  # el stream ya empezó: el error va como evento
            if isinstance(exc, NoPriceData | LLMError):
                detail = str(exc)
            else:
                detail = "No pudimos buscar precios"
            yield json.dumps({"type": "error", "detail": detail}, ensure_ascii=False) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.post(
    "/nutrition", response_model=NutritionResponse, dependencies=[Depends(rate_limit("nutrition"))]
)
def create_nutrition(
    request: NutritionRequest,
    llm: Annotated[LLMProvider, Depends(get_llm)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
) -> NutritionResponse:
    try:
        return compute_nutrition(conn, llm, embedder, request.recipe)
    except LLMError as exc:
        raise _llm_http_error(exc) from exc
