"""Arma la lista de compras de una receta en cada cadena.

Flujo: sucursal más cercana por cadena -> candidatos por búsqueda híbrida ->
el LLM elige uno por ingrediente -> se calcula cuánto comprar y el total.
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor

import psycopg

from app.ingest.chains import CHAINS
from app.llm.base import Embedder, LLMProvider
from app.matching.quantity import plan_purchase
from app.matching.retrieve import find_candidates
from app.matching.select import choose_products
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


def nearest_stores(
    conn: psycopg.Connection, chains: list[str], lat: float, lon: float, price_date
) -> list[StoreInfo]:
    rows = conn.execute(
        """
        SELECT DISTINCT ON (s.chain) s.store_id, s.chain, s.name, s.address, s.locality,
               s.lat, s.lon
        FROM stores s
        WHERE s.chain = ANY(%s) AND s.lat IS NOT NULL AND s.lon IS NOT NULL
          AND EXISTS (SELECT 1 FROM prices p
                      WHERE p.store_id = s.store_id AND p.price_date = %s)
        ORDER BY s.chain,
                 power(s.lat - %s, 2) + power((s.lon - %s) * cos(radians(%s)), 2)
        """,
        (chains, price_date, lat, lon, lat),
    ).fetchall()
    return [
        StoreInfo(
            store_id=r[0],
            chain=r[1],
            chain_name=CHAIN_NAMES.get(r[1], r[1]),
            name=r[2],
            address=r[3],
            locality=r[4],
            distance_km=round(haversine_km(lat, lon, r[5], r[6]), 1),
        )
        for r in rows
    ]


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
    queries = [i.search_query or i.name for i in ingredients]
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
        choices = list(pool.map(lambda c: choose_products(llm, ingredients, c), per_store))

    lists = []
    for store, chosen in zip(stores, choices, strict=True):
        items, missing = [], []
        for ingredient, product in zip(ingredients, chosen, strict=True):
            if product is None:
                missing.append(ingredient.name)
                continue
            purchase = plan_purchase(ingredient.quantity, ingredient.unit.value, product)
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
                )
            )
        lists.append(
            ChainShoppingList(
                store=store,
                items=items,
                missing=missing,
                total=round(sum(i.cost for i in items), 2),
            )
        )
    # Primero las que tienen todo, y entre esas la más barata.
    lists.sort(key=lambda sl: (len(sl.missing), sl.total))
    return ShoppingResponse(price_date=price_date.isoformat(), lists=lists)
