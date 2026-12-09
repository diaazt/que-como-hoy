"""Precios online de Disco y Vea (opcional, solo para uso personal).

Las sucursales de Disco y Vea casi no informan verdulería, carnicería ni pescadería a
SEPA. Este módulo completa esos rubros con el precio que publican sus sitios (ambos
corren sobre VTEX y exponen la misma API pública de catálogo).

Está APAGADO por defecto: los términos de uso de esos sitios limitan el contenido a uso
personal, así que solo se activa con ENABLE_WEB_PRICES=true. Se guardan nombre, EAN y
precio (nada de fotos ni descripciones), los pedidos van espaciados y los datos bajados
no se versionan ni se publican.

Uso:
    ENABLE_WEB_PRICES=true python -m app.ingest.web_catalog
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date

import httpx
import psycopg

from app.config import get_settings
from app.matching.text import normalize_description, size_from_description

log = logging.getLogger(__name__)

SITES = {
    "disco": "https://www.disco.com.ar",
    "vea": "https://www.vea.com.ar",
}

# Subcategorías del árbol VTEX de Cencosud (iguales en Disco y Vea). Se recorren de a una
# porque la API no deja paginar más allá del resultado 2500.
CATEGORIES = {
    "3/48": "Frutas",
    "3/49": "Verduras",
    "3/50": "Especias y Hierbas Aromáticas",
    "3/51": "Huevos",
    "3/52": "Legumbres, Granos y Semillas",
    "4/54": "Carne de Cerdo",
    "4/55": "Carne Vacuna",
    "4/59": "Menudencias",
    "4/60": "Pollos",
    "5/62": "Pescados",
    "5/63": "Mariscos",
}

PAGE_SIZE = 50
MAX_RESULTS = 2500
REQUEST_PAUSE_S = 0.5
USER_AGENT = "que-como-hoy/0.1 (uso personal)"


def web_store_id(chain: str) -> str:
    return f"web-{chain}"


@dataclass(frozen=True)
class WebProduct:
    product_id: str  # EAN
    description: str
    brand: str
    size: float | None
    size_unit: str | None
    list_price: float
    on_sale: bool = False


def parse_product(raw: dict) -> WebProduct | None:
    """Un producto de /api/catalog_system/pub/products/search -> WebProduct (o None)."""
    items = raw.get("items") or []
    if not items:
        return None
    item = items[0]
    ean = (item.get("ean") or "").strip()
    sellers = item.get("sellers") or []
    if not ean or not sellers:
        return None
    offer = sellers[0].get("commertialOffer") or {}
    price = offer.get("Price") or 0
    regular = offer.get("PriceWithoutDiscount") or price
    if not offer.get("IsAvailable") or price <= 0:
        return None

    name = (item.get("nameComplete") or raw.get("productName") or "").strip()
    brand = (raw.get("brand") or "").strip()
    if (item.get("measurementUnit") or "").lower() == "kg":
        # Precio por kilo. El texto termina en "X KG" para que se reconozca como venta
        # por peso (ver is_sold_by_weight).
        description = name if name.lower().endswith(("kg", "kilo")) else f"{name} X KG"
        size, unit = 1000.0, "g"
    else:
        description = name
        size, unit = size_from_description(name) or (1.0, "unidad")
    return WebProduct(
        product_id=ean,
        description=description,
        brand=brand,
        size=size,
        size_unit=unit,
        # El precio del sitio ya es el que se paga (a diferencia de las promos de SEPA, que
        # suelen ser condicionales), así que va como precio de lista.
        list_price=round(float(price), 2),
        on_sale=price < regular,
    )


def _get_json(client: httpx.Client, url: str, params: dict, retries: int = 3):
    """GET con reintentos espaciados: el sitio devuelve 500 de vez en cuando."""
    for attempt in range(retries + 1):
        try:
            resp = client.get(url, params=params)
            if resp.status_code < 500:
                resp.raise_for_status()
                return resp.json()
        except httpx.TransportError:
            if attempt == retries:
                raise
        if attempt == retries:
            resp.raise_for_status()
        time.sleep(2 * (attempt + 1))


def fetch_category(client: httpx.Client, base_url: str, category: str) -> Iterator[dict]:
    start = 0
    while start < MAX_RESULTS:
        page = _get_json(
            client,
            f"{base_url}/api/catalog_system/pub/products/search",
            {"fq": f"C:/{category}/", "_from": start, "_to": start + PAGE_SIZE - 1},
        )
        yield from page
        if len(page) < PAGE_SIZE:
            return
        start += PAGE_SIZE
        time.sleep(REQUEST_PAUSE_S)


def fetch_site(chain: str, client: httpx.Client | None = None) -> list[WebProduct]:
    own = client is None
    client = client or httpx.Client(
        timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True
    )
    try:
        products: dict[str, WebProduct] = {}
        for category in CATEGORIES:
            for raw in fetch_category(client, SITES[chain], category):
                p = parse_product(raw)
                if p:
                    products.setdefault(p.product_id, p)
            time.sleep(REQUEST_PAUSE_S)
        return list(products.values())
    finally:
        if own:
            client.close()


def load_web_products(
    conn: psycopg.Connection, chain: str, products: Iterable[WebProduct], price_date: date
) -> int:
    """Guarda los productos en una sucursal virtual "web-<cadena>" (sin ubicación)."""
    products = list(products)
    store_id = web_store_id(chain)
    with conn.transaction():
        conn.execute(
            """
            INSERT INTO stores (store_id, chain, bandera_name, name, address, locality,
                                province, lat, lon)
            VALUES (%s, %s, %s, %s, '', 'Online', '', NULL, NULL)
            ON CONFLICT (store_id) DO NOTHING
            """,
            (store_id, chain, chain.capitalize(), f"{chain.capitalize()} online"),
        )
        with conn.cursor() as cur:
            # Los productos que ya vinieron de SEPA mantienen su descripción.
            cur.executemany(
                """
                INSERT INTO products (product_id, is_ean, description, brand, size, size_unit,
                                      search_text)
                VALUES (%s, true, %s, %s, %s, %s, %s)
                ON CONFLICT (product_id) DO NOTHING
                """,
                [
                    (
                        p.product_id,
                        p.description,
                        p.brand,
                        p.size,
                        p.size_unit,
                        normalize_description(p.description, p.brand),
                    )
                    for p in products
                ],
            )
            cur.execute(
                "DELETE FROM prices WHERE store_id = %s AND price_date = %s",
                (store_id, price_date),
            )
            cur.executemany(
                """
                INSERT INTO prices (price_date, store_id, product_id, list_price, promo_price,
                                    promo_text)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        price_date,
                        store_id,
                        p.product_id,
                        p.list_price,
                        None,
                        "Oferta online" if p.on_sale else None,
                    )
                    for p in products
                ],
            )
        conn.execute(
            "UPDATE stores SET catalog_size = %s WHERE store_id = %s", (len(products), store_id)
        )
    return len(products)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = get_settings()
    if not settings.enable_web_prices:
        raise SystemExit(
            "Los precios online están apagados. Son solo para uso personal: activalos con "
            "ENABLE_WEB_PRICES=true."
        )
    with psycopg.connect(settings.database_url) as conn:
        # Se guardan con la fecha del último SEPA cargado para que se usen junto a esos precios.
        price_date = conn.execute("SELECT max(price_date) FROM prices").fetchone()[0]
        if price_date is None:
            raise SystemExit("Primero cargá SEPA (python -m app.ingest)")
        for chain in SITES:
            n = load_web_products(conn, chain, fetch_site(chain), price_date)
            log.info("%s online: %d productos", chain, n)
    log.info("Faltan los embeddings de los productos nuevos: python -m app.ingest.embed")


if __name__ == "__main__":
    main()
