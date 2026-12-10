from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_embedding_model: str = "text-embedding-3-small"
    # Esfuerzo de razonamiento para modelos que lo soportan. "low" baja mucho la latencia
    # y en los evals no perdió precisión. Vacío = valor por defecto del modelo.
    openai_reasoning_effort: str = "low"
    # La receta no necesita razonar: sin razonamiento baja de ~8 s a ~5 s y sale igual.
    openai_recipe_reasoning_effort: str = "none"
    database_url: str = "postgresql://qch:qch@localhost:5432/quecomohoy"
    # Precios online de Disco y Vea para lo que sus sucursales no informan a SEPA.
    # Solo para uso personal (términos de uso de esos sitios): apagado por defecto.
    enable_web_prices: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
