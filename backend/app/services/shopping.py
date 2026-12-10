"""Arma la lista de compras de una receta en cada cadena.

Flujo: sucursal más cercana por cadena -> candidatos por búsqueda híbrida ->
el LLM marca los que sirven y qué tan sanos son -> se elige según la preferencia
(más barato, equilibrado o más sano) y se calcula cuánto comprar y el total.

Con `cache`, primero se juntan los candidatos de todas las cadenas y se le pregunta al
modelo una sola vez por los productos que nunca vio (el mismo código de barras se vende en
varias cadenas). Lo que contesta queda en la memoria de productos (app/matching/memory.py)
y cada cadena arma su lista con eso, casi siempre sin más consultas.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import psycopg

from app import catalog
from app.ingest.chains import CHAINS
from app.ingest.web_catalog import web_store_id
from app.llm.base import Embedder, LLMProvider
from app.matching.memory import MatchMemory
from app.matching.retrieve import Candidate, find_candidates
from app.matching.select import HEALTH_POINT_VALUE, Mode, pick, rate_candidates
from app.matching.text import expand_query
from app.schemas import (
    ChainShoppingList,
    ShoppingItem,
    ShoppingRequest,
    ShoppingResponse,
    StoreInfo,
)

log = logging.getLogger(__name__)

CATALOG_CANDIDATES = 20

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
        lat=r[5],
        lon=r[6],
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


# Embeddings de las búsquedas ya hechas (un plato repetido no vuelve a ir a OpenAI).
_EMBEDDINGS: dict[tuple[str, str], list[float]] = {}
_EMBEDDINGS_MAX = 5000


def _embed_cached(embedder: Embedder, queries: list[str]) -> list[list[float]]:
    model = getattr(embedder, "model", type(embedder).__name__)
    known = {q: _EMBEDDINGS.get((model, q)) for q in set(queries)}
    new = sorted(q for q, v in known.items() if v is None)
    if new:
        known.update(zip(new, embedder.embed(new), strict=True))
        if len(_EMBEDDINGS) > _EMBEDDINGS_MAX:
            _EMBEDDINGS.clear()
        _EMBEDDINGS.update({(model, q): known[q] for q in new})
    return [known[q] for q in queries]


def iter_shopping_lists(
    conn: psycopg.Connection,
    llm: LLMProvider,
    embedder: Embedder | None,
    request: ShoppingRequest,
    web_prices: bool = False,
    connect: Callable[[], psycopg.Connection] | None = None,
    cache: bool = False,
) -> Iterator[dict[str, Any]]:
    """Arma las listas de todas las cadenas y las va devolviendo a medida que salen.

    Eventos, en orden:
    - {"type": "start", "price_date", "stores"}: las sucursales que se van a consultar;
    - {"type": "chain", "store", "modes": {modo: ChainShoppingList}}: una por cadena, en
      el orden en que terminan (la app las muestra apenas llegan);
    - {"type": "skipped", "store"}: una cadena que falló (se sigue con las demás);
    - {"type": "done", "timings"}: cuánto tardó cada etapa, en segundos.

    Con `connect`, cada cadena trabaja en paralelo con su propia conexión: busca
    candidatos, los evalúa con el LLM y, si le falta algo, prueba en otra sucursal, sin
    esperar a las demás cadenas. Sin `connect` (tests) hace lo mismo en serie.
    Con `cache`, lo que dice el LLM de cada producto se guarda para siempre (ver
    app/matching/memory.py) y las cadenas se evalúan juntas antes de armar cada lista.
    """
    t0 = time.perf_counter()
    timings: dict[str, float] = {}
    price_date = conn.execute("SELECT max(price_date) FROM prices").fetchone()[0]
    if price_date is None:
        raise NoPriceData("Todavía no hay precios cargados (correr python -m app.ingest)")

    chains = request.chains or [c.slug for c in CHAINS]
    ingredients = [i for i in request.recipe.ingredients if not i.pantry_staple]
    queries = [expand_query(i.search_query or i.name) for i in ingredients]
    # Los del catálogo se buscan por texto y se juzgan con sus reglas: sin OpenAI.
    in_catalog = [catalog.ingredient(i.name) is not None for i in ingredients]
    to_embed = [q for q, known in zip(queries, in_catalog, strict=True) if not known]

    # Los embeddings (un viaje a OpenAI) se piden mientras se buscan las sucursales.
    with ThreadPoolExecutor(max_workers=1) as pre:
        embedding_job = (
            pre.submit(_embed_cached, embedder, to_embed)
            if embedder is not None and to_embed
            else None
        )
        stores = nearest_stores(conn, chains, request.lat, request.lon, price_date)
        timings["sucursales"] = time.perf_counter() - t0
        new_vectors = iter(embedding_job.result() if embedding_job else [None] * len(to_embed))
        embeddings = [None if known else next(new_vectors) for known in in_catalog]
    timings["embeddings"] = time.perf_counter() - t0
    yield {"type": "start", "price_date": price_date.isoformat(), "stores": stores}
    all_idx = list(range(len(ingredients)))

    # Lo que la sucursal no tiene se busca primero en otra sucursal de la misma cadena y,
    # si está activado, en el precio online de la cadena.
    sources = [lambda c, st: fallback_store(c, st, request.lat, request.lon, price_date)]
    if web_prices:
        sources.append(lambda c, st: web_store(c, st, price_date))

    def search(c, store: StoreInfo, indices: list[int]) -> list[list[Candidate]]:
        return [
            find_candidates(
                c,
                query=queries[i],
                query_embedding=embeddings[i],
                store_id=store.store_id,
                price_date=price_date,
                # Sin embeddings hacen falta más candidatos; las reglas descartan lo que sobra.
                **({"limit": CATALOG_CANDIDATES} if in_catalog[i] else {}),
            )
            for i in indices
        ]

    # Candidatos de la sucursal principal de cada cadena, buscados una sola vez.
    found_at: dict[str, list[list[Candidate]]] = {}
    if cache and stores:
        t = time.perf_counter()
        found_at = dict(_map_stores(stores, connect, conn, lambda c, st: search(c, st, all_idx)))
        timings["busqueda_todas"] = time.perf_counter() - t
        t = time.perf_counter()
        _rate_all_chains(conn, llm, ingredients, list(found_at.values()))
        timings["llm_todas"] = time.perf_counter() - t

    def rate_at(c, store: StoreInfo, indices: list[int], timing: dict[str, float]):
        t = time.perf_counter()
        if indices == all_idx and store.store_id in found_at:
            candidates = found_at[store.store_id]
        else:
            candidates = search(c, store, indices)
        timing["busqueda"] = timing.get("busqueda", 0.0) + time.perf_counter() - t
        t = time.perf_counter()
        memory = MatchMemory(c) if cache else None
        result = rate_candidates(llm, [ingredients[i] for i in indices], candidates, memory=memory)
        timing["llm"] = timing.get("llm", 0.0) + time.perf_counter() - t
        return result

    def one_chain(store: StoreInfo):
        own = connect() if connect else None
        c = own or conn
        timing: dict[str, float] = {}
        try:
            rated = rate_at(c, store, all_idx, timing)
            backups: list[tuple[StoreInfo, dict[int, list]]] = []
            found: set[int] = set()
            for source in sources:
                missing = [i for i in all_idx if not rated[i] and i not in found]
                if not missing:
                    break
                backup = source(c, store)
                if backup is None:
                    continue
                try:
                    backup_rated = rate_at(c, backup, missing, timing)
                except Exception:  # noqa: BLE001 - lo de la sucursal principal ya sirve
                    log.warning("Falló la sucursal alternativa de %s", store.chain, exc_info=True)
                    continue
                options = dict(zip(missing, backup_rated, strict=True))
                backups.append((backup, options))
                found |= {i for i, o in options.items() if o}
            modes = {
                mode.value: _chain_list(mode, store, ingredients, rated, backups) for mode in Mode
            }
            timing["total"] = time.perf_counter() - t0
            return store, modes, timing
        finally:
            if own is not None:
                own.close()

    def chain_event(store, modes, timing):
        timings[store.chain] = timing
        log.info("lista de %s en %.1f s %s", store.chain, timing["total"], timing)
        return {"type": "chain", "store": store, "modes": modes}

    # Si una cadena falla (el modelo no respondió), se sigue con las demás; solo si fallan
    # todas se corta con el error.
    errors: list[Exception] = []

    def failed(store: StoreInfo, exc: Exception):
        log.warning("No se pudo armar la lista de %s", store.chain, exc_info=exc)
        errors.append(exc)
        return {"type": "skipped", "store": store}

    if connect and stores:
        with ThreadPoolExecutor(max_workers=len(stores)) as pool:
            futures = {pool.submit(one_chain, store): store for store in stores}
            for future in as_completed(futures):
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001
                    yield failed(futures[future], exc)
                else:
                    yield chain_event(*result)
    else:
        for store in stores:
            try:
                result = one_chain(store)
            except Exception as exc:  # noqa: BLE001
                yield failed(store, exc)
            else:
                yield chain_event(*result)
    if errors and len(errors) == len(stores):
        raise errors[0]
    timings["total"] = time.perf_counter() - t0
    yield {"type": "done", "timings": timings}


def _map_stores(stores, connect, conn, fn):
    """(store_id, fn(conexión, sucursal)) de cada sucursal; en paralelo si hay `connect`."""

    def run(store):
        own = connect() if connect else None
        try:
            return store.store_id, fn(own or conn, store)
        finally:
            if own is not None:
                own.close()

    if not connect:
        return [run(st) for st in stores]
    with ThreadPoolExecutor(max_workers=len(stores)) as pool:
        return list(pool.map(run, stores))


def _rate_all_chains(conn, llm, ingredients, per_store: list[list[list[Candidate]]]) -> None:
    """Una sola ronda de consultas para los productos nuevos de todas las cadenas.

    Solo llena la memoria de productos: si falla, cada cadena vuelve a preguntar lo suyo.
    """
    merged: list[list[Candidate]] = []
    for i in range(len(ingredients)):
        seen: dict[str, Candidate] = {}
        for cands in per_store:
            for c in cands[i]:
                seen.setdefault(c.product_id, c)
        merged.append(list(seen.values()))
    try:
        rate_candidates(llm, ingredients, merged, memory=MatchMemory(conn))
    except Exception:  # noqa: BLE001 - las cadenas lo intentan por su cuenta
        log.warning("Falló la evaluación conjunta de las cadenas", exc_info=True)


def build_shopping_lists(
    conn: psycopg.Connection,
    llm: LLMProvider,
    embedder: Embedder | None,
    request: ShoppingRequest,
    web_prices: bool = False,
    connect: Callable[[], psycopg.Connection] | None = None,
    cache: bool = False,
) -> ShoppingResponse:
    """Todas las listas juntas (ver iter_shopping_lists)."""
    price_date = ""
    per_mode: dict[str, list[ChainShoppingList]] = {mode.value: [] for mode in Mode}
    for event in iter_shopping_lists(conn, llm, embedder, request, web_prices, connect, cache):
        if event["type"] == "start":
            price_date = event["price_date"]
        elif event["type"] == "chain":
            for mode, chain_list in event["modes"].items():
                per_mode[mode].append(chain_list)
    modes = {}
    for mode in Mode:
        lists = per_mode[mode.value]
        modes[mode.value] = sorted(lists, key=lambda sl, m=mode, al=lists: _list_rank(sl, m, al))
    return ShoppingResponse(price_date=price_date, modes=modes)


def _chain_list(mode, store, ingredients, per_ingredient, backups) -> ChainShoppingList:
    items, missing = [], []
    for i, (ingredient, options) in enumerate(zip(ingredients, per_ingredient, strict=True)):
        choice = pick(options, mode)
        other_store = None
        for backup, backup_options in backups:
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
    return ChainShoppingList(
        store=store,
        items=items,
        missing=missing,
        total=round(sum(i.cost for i in items), 2),
        avg_health=(round(sum(i.health_score for i in items) / len(items), 1) if items else None),
    )


def _list_rank(sl: ChainShoppingList, mode: Mode, all_lists: list[ChainShoppingList]):
    """Primero las cadenas que tienen todo; después según la preferencia."""
    health = sl.avg_health or 0.0
    if mode is Mode.cheapest:
        return (len(sl.missing), sl.total)
    if mode is Mode.healthiest:
        return (len(sl.missing), -health, sl.total)
    cheapest = min((x.total for x in all_lists if x.total), default=1.0)
    return (len(sl.missing), sl.total / cheapest - HEALTH_POINT_VALUE * (health - 1), sl.total)
