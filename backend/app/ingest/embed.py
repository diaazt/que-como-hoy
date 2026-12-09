"""Calcula embeddings de los productos que todavía no tienen.

    python -m app.ingest.embed

Con text-embedding-3-small, ~60 mil productos cuestan centavos de dólar.
"""

import logging

import psycopg

from app.config import get_settings
from app.db import connect
from app.llm.base import Embedder
from app.llm.openai_provider import OpenAIEmbedder

log = logging.getLogger(__name__)


def embed_missing(conn: psycopg.Connection, embedder: Embedder, batch_size: int = 1000) -> int:
    total = 0
    while True:
        rows = conn.execute(
            "SELECT product_id, search_text FROM products"
            " WHERE embedding IS NULL AND search_text IS NOT NULL"
            " ORDER BY product_id LIMIT %s",
            (batch_size,),
        ).fetchall()
        if not rows:
            return total
        vectors = embedder.embed([r[1] for r in rows])
        with conn.cursor() as cur:
            cur.executemany(
                "UPDATE products SET embedding = %s WHERE product_id = %s",
                [(v, r[0]) for r, v in zip(rows, vectors, strict=True)],
            )
        conn.commit()
        total += len(rows)
        log.info("Embeddings calculados: %d", total)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = get_settings()
    embedder = OpenAIEmbedder(settings.openai_api_key, settings.openai_embedding_model)
    with connect() as conn:
        n = embed_missing(conn, embedder)
    log.info("Listo: %d productos nuevos", n)


if __name__ == "__main__":
    main()
