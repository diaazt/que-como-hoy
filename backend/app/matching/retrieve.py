"""Búsqueda híbrida de productos candidatos para un ingrediente.

Combina dos rankings dentro de los productos que tiene una sucursal ese día:
- semántico: distancia coseno entre embeddings (pgvector), entiende sinónimos;
- léxico: similitud de trigramas (pg_trgm), bueno con marcas y palabras exactas.
Se fusionan con Reciprocal Rank Fusion, que no necesita calibrar puntajes.
"""

from __future__ import annotations

from dataclasses import dataclass

import psycopg

from app.matching.text import is_sold_by_weight, normalize_description

RRF_K = 60


@dataclass(frozen=True)
class Candidate:
    product_id: str
    description: str
    brand: str
    size: float | None
    size_unit: str | None
    list_price: float
    promo_price: float | None
    promo_text: str | None

    @property
    def sold_by_weight(self) -> bool:
        return is_sold_by_weight(self.description, self.size, self.size_unit)


def rrf(rankings: list[list[str]], k: int = RRF_K) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores, key=lambda item: -scores[item])


def find_candidates(
    conn: psycopg.Connection,
    *,
    query: str,
    query_embedding: list[float] | None,
    store_id: str,
    price_date,
    limit: int = 8,
    per_ranking: int = 25,
) -> list[Candidate]:
    query_text = normalize_description(query)
    rankings: list[list[str]] = []

    if query_embedding is not None:
        rows = conn.execute(
            """
            SELECT p.product_id FROM prices pr JOIN products p USING (product_id)
            WHERE pr.store_id = %s AND pr.price_date = %s AND p.embedding IS NOT NULL
            ORDER BY p.embedding <=> %s::vector
            LIMIT %s
            """,
            (store_id, price_date, query_embedding, per_ranking),
        ).fetchall()
        rankings.append([r[0] for r in rows])

    # Con palabras cortas y comunes (huevo, leche, sal) Postgres estima mal y recorre los
    # 65 mil productos calculando la similitud (~350 ms). Con el índice GIN tarda ~30 ms.
    conn.execute("SET enable_seqscan = off")
    try:
        rows = conn.execute(
            """
            SELECT p.product_id FROM prices pr JOIN products p USING (product_id)
            WHERE pr.store_id = %s AND pr.price_date = %s
              AND %s <%% p.search_text  -- word_similarity > 0.3, usa el índice (ver db.connect)
            ORDER BY word_similarity(%s, p.search_text) DESC, length(p.search_text),
                     p.product_id  -- mismo orden siempre (así sirve el caché del LLM)
            LIMIT %s
            """,
            (store_id, price_date, query_text, query_text, per_ranking),
        ).fetchall()
    finally:
        conn.execute("RESET enable_seqscan")
    rankings.append([r[0] for r in rows])

    top_ids = rrf(rankings)[:limit]
    if not top_ids:
        return []
    details = conn.execute(
        """
        SELECT p.product_id, p.description, p.brand, p.size, p.size_unit,
               pr.list_price, pr.promo_price, pr.promo_text
        FROM prices pr JOIN products p USING (product_id)
        WHERE pr.store_id = %s AND pr.price_date = %s AND p.product_id = ANY(%s)
        """,
        (store_id, price_date, top_ids),
    ).fetchall()
    by_id = {
        r[0]: Candidate(
            product_id=r[0],
            description=r[1],
            brand=r[2],
            size=r[3],
            size_unit=r[4],
            list_price=float(r[5]),
            promo_price=float(r[6]) if r[6] is not None else None,
            promo_text=r[7],
        )
        for r in details
    }
    return [by_id[i] for i in top_ids if i in by_id]
