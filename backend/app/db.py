from collections.abc import Iterator

import psycopg
from pgvector.psycopg import register_vector

from app.config import get_settings


def connect(url: str | None = None) -> psycopg.Connection:
    conn = psycopg.connect(url or get_settings().database_url)
    register_vector(conn)
    # Búsqueda por trigramas con el índice GIN (operador <%): 10 veces más rápida que
    # calcular word_similarity contra todos los productos.
    conn.execute("SET pg_trgm.word_similarity_threshold = 0.3")
    # El índice HNSW devuelve los vecinos de todo el catálogo y después se filtra por
    # sucursal: con el valor por defecto (40) muchas veces no quedaba ninguno.
    conn.execute("SET hnsw.ef_search = 200")
    try:
        # pgvector >= 0.8 sigue buscando hasta llenar el LIMIT después del filtro.
        conn.execute("SET hnsw.iterative_scan = relaxed_order")
    except psycopg.Error:
        conn.rollback()
        conn.execute("SET pg_trgm.word_similarity_threshold = 0.3")
        conn.execute("SET hnsw.ef_search = 200")
    conn.commit()
    return conn


def get_conn() -> Iterator[psycopg.Connection]:
    """Dependencia de FastAPI: una conexión por request."""
    with connect() as conn:
        yield conn
