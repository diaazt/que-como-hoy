from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_embedding_model: str = "text-embedding-3-small"
    # Esfuerzo de razonamiento para el matching. En los evals con datos reales "none" dio
    # la misma precisión que "low" y baja cada consulta de ~7 s a ~4 s.
    # Vacío = valor por defecto del modelo.
    openai_reasoning_effort: str = "none"
    # La receta no necesita razonar: sin razonamiento baja de ~8 s a ~5 s y sale igual.
    openai_recipe_reasoning_effort: str = "none"
    # Fotos de los platos. "flare" tarda ~6 s y sale muy bien en calidad "low".
    openai_image_model: str = "gpt-image-2.6-flare"
    # "low" cuesta varias veces menos que "medium" y cada foto se genera una sola vez.
    openai_image_quality: str = "low"
    # Fotos nuevas de platos con IA. Apagado, el plato sin foto guardada se ve sin foto.
    # Los ingredientes nunca generan foto: usan las de app/assets, Open Food Facts o nada.
    ai_dish_images: bool = True
    # Tope de llamadas a OpenAI por día desde la API (0 = sin tope). Una búsqueda nueva
    # usa ~1 receta + ~4 de productos + 1 de macros; repetida o con productos ya vistos,
    # casi nada. Ver app/llm/budget.py.
    daily_openai_limits: dict[str, int] = {"texto": 120, "embeddings": 120, "fotos": 15}
    database_url: str = "postgresql://qch:qch@localhost:5432/quecomohoy"
    # Precios online de Disco y Vea para lo que sus sucursales no informan a SEPA.
    # Solo para uso personal (términos de uso de esos sitios): apagado por defecto.
    enable_web_prices: bool = False
    # Clave que la app manda en X-App-Key. Vacía = API abierta (solo para probar en tu
    # compu). Generá una con: python -c "import secrets; print(secrets.token_urlsafe(32))"
    app_api_key: str = ""
    # Orígenes web que pueden llamar a la API desde el navegador (la versión web de la app
    # que levanta docker compose). La app del celular no usa CORS.
    cors_origins: list[str] = ["http://localhost:8081", "http://127.0.0.1:8081"]
    # Pedidos por minuto por IP en cada grupo de endpoints (0 = sin límite). Una búsqueda
    # normal en la app pide 1 receta, 1 lista, 1 cálculo de macros y ~15 fotos.
    rate_limits: dict[str, int] = {
        "recipes": 20,
        "shopping": 20,
        "nutrition": 20,
        "images": 300,
        "promos": 60,
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()
