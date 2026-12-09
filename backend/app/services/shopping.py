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
from app.ingest.web_catalog import web_store_id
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


# Si una sucursal no informa un ingrediente, se busca en otra de la misma cadena con
# catálogo completo a esta distancia como máximo.
FALLBACK_MAX_KM = 10.0
FALLBACK_MIN_CATALOG_RATIO = 0.9


def _stores_by_chain(conn, chains, lat, lon, price_date) -> dict[str, list[tuple[float, tuple]]]:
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
    for stores in by_chain.values():
        stores.sort(key=lambda x: x[0])
    return by_chain


def _store_info(dist: float, r: tuple) -> StoreInfo:
    return StoreInfo(
        store_id=r[0],
        chain=r[1],
        chain_name=CHAIN_NAMES.get(r[1], r[1]),
        name=r[2],
        address=r[3],
        locality=r[4],
        distance_km=round(dist, 1),
    )


def nearest_stores(
    conn: psycopg.Connection, chains: list[str], lat: float, lon: float, price_date
) -> list[StoreInfo]:
    result = []
    for stores in _stores_by_chain(conn, chains, lat, lon, price_date).values():
        closest = stores[0][0]
        nearby = [x for x in stores if x[0] <= closest + NEARBY_SLACK_KM][:10]
        biggest = max(x[1][7] for x in nearby)
        # La más cercana entre las que tienen un catálogo cercano al más grande de la zona.
        dist, r = next(x for x in nearby if x[1][7] >= MIN_CATALOG_RATIO * biggest)
        result.append(_store_info(dist, r))
    return sorted(result, key=lambda st: st.chain)


def fallback_store(
    conn: psycopg.Connection, primary: StoreInfo, lat: float, lon: float, price_date
) -> StoreInfo | None:
    """Otra sucursal de la cadena, cerca y con catálogo grande, para lo que falte."""
    stores = _stores_by_chain(conn, [primary.chain], lat, lon, price_date).get(primary.chain, [])
    candidates = [x for x in stores if x[0] <= FALLBACK_MAX_KM and x[1][0] != primary.store_id]
    if not candidates:
        return None
    biggest = max(x[1][7] for x in candidates)
    dist, r = next(x for x in candidates if x[1][7] >= FALLBACK_MIN_CATALOG_RATIO * biggest)
    return _store_info(dist, r)


def web_store(conn: psycopg.Connection, primary: StoreInfo, price_date) -> StoreInfo | None:
    """La tienda online de la cadena (ver app/ingest/web_catalog.py), si se cargó."""
    store_id = web_store_id(primary.chain)
    row = conn.execute(
        """
        SELECT s.name FROM stores s
        WHERE s.store_id = %s
          AND EXISTS (SELECT 1 FROM prices p WHERE p.store_id = s.store_id
                      AND p.price_date = %s)
        """,
        (store_id, price_date),
    ).fetchone()
    if row is None:
        return None
    return StoreInfo(
        store_id=store_id,
        chain=primary.chain,
        chain_name=primary.chain_name,
        name=row[0],
        address="",
        locality="Online",
        distance_km=0.0,
        online=True,
    )


def build_shopping_lists(
    conn: psycopg.Connection,
    llm: LLMProvider,
    embedder: Embedder | None,
    request: ShoppingRequest,
    web_prices: bool = False,
) -> ShoppingResponse:
    price_date = conn.execute("SELECT max(price_date) FROM prices").fetchone()[0]
    if price_date is None:
        raise NoPriceData("Todavía no hay precios cargados (correr python -m app.ingest)")

    chains = request.chains or [c.slug for c in CHAINS]
    stores = nearest_stores(conn, chains, request.lat, request.lon, price_date)
    ingredients = [i for i in request.recipe.ingredients if not i.pantry_staple]
    queries = [expand_query(i.search_query or i.name) for i in ingredients]
    embeddings = embedder.embed(queries) if embedder and queries else [None] * len(queries)

    def candidates_at(store: StoreInfo, indices: list[int]):
        return [
            find_candidates(
                conn,
                query=queries[i],
                query_embedding=embeddings[i],
                store_id=store.store_id,
                price_date=price_date,
            )
            for i in indices
        ]

    def rate_all(jobs):
        """jobs: lista de (índices de ingredientes, candidatos). Una consulta por job."""
        with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as pool:
            return list(
                pool.map(lambda j: rate_candidates(llm, [ingredients[i] for i in j[0]], j[1]), jobs)
            )

    # La búsqueda usa la conexión (no es thread-safe), así que va en serie; las consultas
    # al LLM, una por cadena, van en paralelo.
    all_idx = list(range(len(ingredients)))
    rated = rate_all([(all_idx, candidates_at(store, all_idx)) for store in stores])

    # Lo que la sucursal no tiene se busca primero en otra sucursal de la misma cadena y,
    # si está activado, en el precio online de la cadena.
    sources = [lambda st: fallback_store(conn, st, request.lat, request.lon, price_date)]
    if web_prices:
        sources.append(lambda st: web_store(conn, st, price_date))
    backups: dict[int, list[tuple[StoreInfo, dict[int, list]]]] = {}
    for source in sources:
        jobs, owners = [], []
        for s_idx, store in enumerate(stores):
            found = {i for _, opts in backups.get(s_idx, []) for i, o in opts.items() if o}
            missing = [i for i in all_idx if not rated[s_idx][i] and i not in found]
            if not missing:
                continue
            backup = source(store)
            if backup is None:
                continue
            jobs.append((missing, candidates_at(backup, missing)))
            owners.append((s_idx, backup, missing))
        for (s_idx, backup, missing), result in zip(
            owners, rate_all(jobs) if jobs else [], strict=True
        ):
            backups.setdefault(s_idx, []).append((backup, dict(zip(missing, result, strict=True))))

    modes = {
        mode.value: _lists_for_mode(mode, stores, ingredients, rated, backups) for mode in Mode
    }
    return ShoppingResponse(price_date=price_date.isoformat(), modes=modes)


def _lists_for_mode(mode, stores, ingredients, rated, backups) -> list[ChainShoppingList]:
    lists = []
    for s_idx, (store, per_ingredient) in enumerate(zip(stores, rated, strict=True)):
        items, missing = [], []
        for i, (ingredient, options) in enumerate(zip(ingredients, per_ingredient, strict=True)):
            choice = pick(options, mode)
            other_store = None
            for backup, backup_options in backups.get(s_idx, []):
                if choice is None and backup_options.get(i):
                    choice = pick(backup_options[i], mode)
                    options = backup_options[i]
                    other_store = backup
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
                    other_store=other_store,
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
