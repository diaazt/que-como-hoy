"""Arma la lista de compras de una receta en cada cadena.

Flujo: sucursal más cercana por cadena -> candidatos por búsqueda híbrida ->
el LLM marca los que sirven y qué tan sanos son -> se elige según la preferencia
(más barato, equilibrado o más sano) y se calcula cuánto comprar y el total.
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor

import psycopg

from app.ingest.chains import CHAINS
from app.llm.base import Embedder, LLMProvider
from app.matching.retrieve import find_candidates
from app.matching.select import HEALTH_POINT_VALUE, Mode, pick, rate_candidates
from app.matching.text import expand_query
from app.schemas import (
    ChainShoppingList,
    ShoppingItem,
    ShoppingRequest,
    ShoppingResponse,
    StoreInfo,
)

CHAIN_NAMES = {c.slug: c.display_name for c in CHAINS}


class NoPriceData(RuntimeError):
    pass


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# Entre las sucursales de una cadena a hasta esta distancia extra de la más cercana,
# se elige la de catálogo más grande (las chicas suelen no tener verdulería ni carnicería).
NEARBY_SLACK_KM = 2.0
MIN_CATALOG_RATIO = 0.6


def nearest_stores(
    conn: psycopg.Connection, chains: list[str], lat: float, lon: float, price_date
) -> list[StoreInfo]:
    rows = conn.execute(
        """
        SELECT s.store_id, s.chain, s.name, s.address, s.locality, s.lat, s.lon,
               s.catalog_size
        FROM stores s
        WHERE s.chain = ANY(%s) AND s.lat IS NOT NULL AND s.lon IS NOT NULL
          AND s.catalog_size > 0
          AND EXISTS (SELECT 1 FROM prices p
                      WHERE p.store_id = s.store_id AND p.price_date = %s)
        """,
        (chains, price_date),
    ).fetchall()
    by_chain: dict[str, list[tuple[float, tuple]]] = {}
    for r in rows:
        by_chain.setdefault(r[1], []).append((haversine_km(lat, lon, r[5], r[6]), r))

    result = []
    for stores in by_chain.values():
        stores.sort(key=lambda x: x[0])
        closest = stores[0][0]
        nearby = [x for x in stores if x[0] <= closest + NEARBY_SLACK_KM][:10]
        biggest = max(x[1][7] for x in nearby)
        # La más cercana entre las que tienen un catálogo cercano al más grande de la zona.
        dist, r = next(x for x in nearby if x[1][7] >= MIN_CATALOG_RATIO * biggest)
        result.append(
            StoreInfo(
                store_id=r[0],
                chain=r[1],
                chain_name=CHAIN_NAMES.get(r[1], r[1]),
                name=r[2],
                address=r[3],
                locality=r[4],
                distance_km=round(dist, 1),
            )
        )
    return sorted(result, key=lambda st: st.chain)


def build_shopping_lists(
    conn: psycopg.Connection,
    llm: LLMProvider,
    embedder: Embedder | None,
    request: ShoppingRequest,
) -> ShoppingResponse:
    price_date = conn.execute("SELECT max(price_date) FROM prices").fetchone()[0]
    if price_date is None:
        raise NoPriceData("Todavía no hay precios cargados (correr python -m app.ingest)")

    chains = request.chains or [c.slug for c in CHAINS]
    stores = nearest_stores(conn, chains, request.lat, request.lon, price_date)
    ingredients = [i for i in request.recipe.ingredients if not i.pantry_staple]
    queries = [expand_query(i.search_query or i.name) for i in ingredients]
    embeddings = embedder.embed(queries) if embedder and queries else [None] * len(queries)

    # La búsqueda usa la conexión (no es thread-safe), así que va primero y en serie.
    per_store = [
        [
            find_candidates(
                conn, query=q, query_embedding=e, store_id=store.store_id, price_date=price_date
            )
            for q, e in zip(queries, embeddings, strict=True)
        ]
        for store in stores
    ]
    # Las consultas al LLM, una por cadena, van en paralelo.
    with ThreadPoolExecutor(max_workers=max(1, len(stores))) as pool:
        rated = list(pool.map(lambda c: rate_candidates(llm, ingredients, c), per_store))

    modes = {mode.value: _lists_for_mode(mode, stores, ingredients, rated) for mode in Mode}
    return ShoppingResponse(price_date=price_date.isoformat(), modes=modes)


def _lists_for_mode(mode, stores, ingredients, rated) -> list[ChainShoppingList]:
    lists = []
    for store, per_ingredient in zip(stores, rated, strict=True):
        items, missing = [], []
        for ingredient, options in zip(ingredients, per_ingredient, strict=True):
            choice = pick(options, mode)
            if choice is None:
                missing.append(ingredient.name)
                continue
            product, purchase = choice.candidate, choice.purchase
            items.append(
                ShoppingItem(
                    ingredient=ingredient.name,
                    product_id=product.product_id,
                    product=product.description,
                    brand=product.brand,
                    quantity=purchase.quantity,
                    unit_label=purchase.unit_label,
                    cost=purchase.cost,
                    promo_text=product.promo_text,
                    exact_quantity=purchase.covers_recipe,
                    health_score=choice.health_score,
                    alternatives=len(options) - 1,
                )
            )
        lists.append(
            ChainShoppingList(
                store=store,
                items=items,
                missing=missing,
                total=round(sum(i.cost for i in items), 2),
                avg_health=(
                    round(sum(i.health_score for i in items) / len(items), 1) if items else None
                ),
            )
        )
    return sorted(lists, key=lambda sl: _list_rank(sl, mode, lists))


def _list_rank(sl: ChainShoppingList, mode: Mode, all_lists: list[ChainShoppingList]):
    """Primero las cadenas que tienen todo; después según la preferencia."""
    health = sl.avg_health or 0.0
    if mode is Mode.cheapest:
        return (len(sl.missing), sl.total)
    if mode is Mode.healthiest:
        return (len(sl.missing), -health, sl.total)
    cheapest = min((x.total for x in all_lists if x.total), default=1.0)
    return (len(sl.missing), sl.total / cheapest - HEALTH_POINT_VALUE * (health - 1), sl.total)
