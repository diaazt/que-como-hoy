from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_embedding_model: str = "text-embedding-3-small"
    database_url: str = "postgresql://qch:qch@localhost:5432/quecomohoy"


@lru_cache
def get_settings() -> Settings:
    return Settings()
