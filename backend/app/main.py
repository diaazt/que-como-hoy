from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException

from app.config import get_settings
from app.llm.base import LLMProvider
from app.llm.openai_provider import LLMError, OpenAIProvider
from app.schemas import Recipe, RecipeRequest
from app.services.recipes import generate_recipe

app = FastAPI(title="¿Qué como hoy?", version="0.1.0")


def get_llm() -> LLMProvider:
    settings = get_settings()
    if not settings.openai_api_key:
        raise HTTPException(status_code=503, detail="Falta configurar OPENAI_API_KEY")
    return OpenAIProvider(api_key=settings.openai_api_key, model=settings.openai_model)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/recipes", response_model=Recipe)
def create_recipe(request: RecipeRequest, llm: Annotated[LLMProvider, Depends(get_llm)]) -> Recipe:
    try:
        return generate_recipe(llm, request)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
