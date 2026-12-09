from collections.abc import Iterator

import psycopg
from pgvector.psycopg import register_vector

from app.config import get_settings


def connect(url: str | None = None) -> psycopg.Connection:
    conn = psycopg.connect(url or get_settings().database_url)
    register_vector(conn)
    return conn


def get_conn() -> Iterator[psycopg.Connection]:
    """Dependencia de FastAPI: una conexión por request."""
    with connect() as conn:
        yield conn
