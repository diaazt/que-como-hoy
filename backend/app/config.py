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
    database_url: str = "postgresql://qch:qch@localhost:5432/quecomohoy"


@lru_cache
def get_settings() -> Settings:
    return Settings()
