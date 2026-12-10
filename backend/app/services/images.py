"""Fotos de platos y productos.

- Platos del catálogo: la foto que viene con la app (app/assets/dishes) o, si no tiene,
  la de su ingrediente principal. Gratis.
- Otros platos: generadas con IA la primera vez (~6 s, en paralelo con la receta) y
  guardadas. Cuentan para el tope diario (app/llm/budget.py) y se pueden apagar con
  ai_dish_images.
- Productos: la foto real del envase en Open Food Facts (base abierta, por código de
  barras). Si no está, la foto ya hecha del ingrediente (app/assets/ingredients, o una
  generada antes y guardada). Los ingredientes ya no generan fotos nuevas con IA: eran
  ~10 fotos pagas por receta nueva para una miniatura de 46 px.
"""

import base64
import io
import logging
import re
import threading
import time
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

import httpx
import psycopg
from openai import OpenAI, RateLimitError
from PIL import Image

from app import catalog
from app.config import get_settings
from app.llm import budget
from app.services.recipes import dish_key

log = logging.getLogger(__name__)

# Cambiar si cambia el estilo, así se regeneran. v2: cenital sobre blanco, estilo catálogo.
IMAGE_VERSION = 2

PROMPT = (
    "Fotografía cenital (desde arriba) de {dish}, receta casera argentina en versión sana, "
    "con la forma exacta que tiene ese plato en Argentina, sin mezclarlo con otro "
    "(por ejemplo: una tarta lleva base y borde de masa en molde redondo y bajo; una "
    "tortilla de papas es redonda, gruesa y sin masa; un pastel de papas va en fuente con "
    "puré gratinado arriba; un budín es alargado, de molde), "
    "servida en un plato blanco liso sobre fondo blanco puro sin costuras, luz de estudio "
    "pareja y brillante, sombra mínima y suave, colores naturales y nítidos, estilo foto de "
    "catálogo de supermercado, plato centrado ocupando dos tercios del cuadro, "
    "sin texto, sin manos, sin cubiertos."
)

SEED_DIR = Path(__file__).resolve().parent.parent / "assets" / "ingredients"
DISH_DIR = Path(__file__).resolve().parent.parent / "assets" / "dishes"
THUMB_SIZE = 384

OFF_URL = "https://world.openfoodfacts.org/api/v2/product/{ean}.json"
# Open Food Facts pide identificarse; nombre genérico de la app, sin datos personales.
OFF_HEADERS = {"User-Agent": "QueComoHoy/0.2 (app de recetas)"}

# La URL de la foto viene en la respuesta de Open Food Facts: solo se baja si es de sus
# servidores, por https y de un tamaño razonable.
OFF_IMAGE_HOSTS = ("openfoodfacts.org", "openfoodfacts.net")
MAX_PHOTO_BYTES = 5 * 1024 * 1024
# Una foto de 384 px no necesita más; corta imágenes armadas para reventar la memoria.
Image.MAX_IMAGE_PIXELS = 40_000_000

_locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS dish_images (
            dish_key   text NOT NULL,
            version    integer NOT NULL,
            image      bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (dish_key, version)
        )
        """
    )
    conn.commit()


def _cached(conn: psycopg.Connection, key: str) -> bytes | None:
    row = conn.execute(
        "SELECT image FROM dish_images WHERE dish_key = %s AND version = %s",
        (key, IMAGE_VERSION),
    ).fetchone()
    return bytes(row[0]) if row else None


def generate_image(client: OpenAI, model: str, dish: str, prompt: str = PROMPT) -> bytes:
    # La cuenta permite ~20 imágenes por minuto: si se pasa, espera y reintenta.
    for attempt in range(4):
        try:
            return _generate(client, model, dish, prompt)
        except RateLimitError:
            if attempt == 3:
                raise
            time.sleep(4 * (attempt + 1))
    raise AssertionError("inalcanzable")


def _generate(client: OpenAI, model: str, dish: str, prompt: str) -> bytes:
    budget.charge("fotos")
    resp = client.images.generate(
        model=model,
        prompt=prompt.format(dish=dish, name=dish),
        size="1024x1024",
        quality=get_settings().openai_image_quality,
        output_format="jpeg",
        output_compression=75,
    )
    return base64.b64decode(resp.data[0].b64_json)


def dish_image(
    conn: psycopg.Connection, client: OpenAI | None, model: str, dish: str
) -> bytes | None:
    """La foto del plato: de la base si ya existe, si no la genera y la guarda.

    Sin cliente (fotos con IA apagadas) devuelve None si no estaba guardada.
    """
    ready = catalog_dish_photo(dish)
    if ready is not None:
        return ready
    key = dish_key(dish)
    _ensure_table(conn)
    hit = _cached(conn, key)
    if hit is not None or client is None:
        return hit
    # Si la app pide la misma foto dos veces seguidas, se genera una sola.
    with _locks[key]:
        hit = _cached(conn, key)
        if hit is not None:
            return hit
        image = generate_image(client, model, dish)
        conn.execute(
            "INSERT INTO dish_images (dish_key, version, image) VALUES (%s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (key, IMAGE_VERSION, image),
        )
        conn.commit()
        return image


def catalog_dish_photo(dish: str) -> bytes | None:
    """Foto de un plato del catálogo sin generar nada: la suya o la de su ingrediente
    principal (el primero que tenga foto, que en las recetas va primero)."""
    name = catalog.dish_photos().get(catalog.key(dish))
    if name:
        return (DISH_DIR / name).read_bytes()
    recipe = catalog.dish(dish)
    if recipe is None:
        return None
    for ing in recipe.ingredients:
        if ing.pantry_staple:
            continue
        seed = _seed_for(ingredient_key(ing.name))
        if seed is not None:
            return seed.read_bytes()
    return None


def thumbnail(image: bytes, size: int = THUMB_SIZE) -> bytes:
    """JPEG cuadrado chico: alcanza para la lista y pesa ~20 KB."""
    img = Image.open(io.BytesIO(image)).convert("RGB")
    side = min(img.size)
    left, top = (img.width - side) // 2, (img.height - side) // 2
    img = img.crop((left, top, left + side, top + side)).resize((size, size), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=82, optimize=True)
    return out.getvalue()


def ingredient_key(name: str) -> str:
    """'Cebolla morada (chica)' -> 'cebolla morada'. Mismo criterio que los platos."""
    return dish_key(re.sub(r"\(.*?\)", " ", name))


def _ensure_photo_tables(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ingredient_images (
            ingredient_key text NOT NULL,
            version        integer NOT NULL,
            image          bytea NOT NULL,
            PRIMARY KEY (ingredient_key, version)
        );
        -- image NULL = Open Food Facts no tiene foto: no se vuelve a preguntar.
        CREATE TABLE IF NOT EXISTS product_photos (
            ean        text PRIMARY KEY,
            image      bytea,
            checked_at timestamptz NOT NULL DEFAULT now()
        );
        """
    )
    conn.commit()


def _seed_for(key: str) -> Path | None:
    """Foto ya hecha para el ingrediente: 'morron rojo' -> morron-rojo.jpg o morron.jpg."""
    words = key.split()
    if not words:
        return None
    options = [key, key.removesuffix("s"), " ".join(words[:2]), words[0].removesuffix("s")]
    for option in options:
        path = SEED_DIR / f"{option.replace(' ', '-')}.jpg"
        if path.exists():
            return path
    return None


def ingredient_image(conn: psycopg.Connection, name: str) -> bytes | None:
    """La foto ya hecha del ingrediente, o None. Nunca genera una nueva."""
    key = ingredient_key(name)
    seed = _seed_for(key)
    if seed is not None:
        return seed.read_bytes()
    _ensure_photo_tables(conn)
    row = conn.execute(
        "SELECT image FROM ingredient_images WHERE ingredient_key = %s AND version = %s",
        (key, IMAGE_VERSION),
    ).fetchone()
    return bytes(row[0]) if row else None


def fetch_off_photo(http: httpx.Client, ean: str) -> bytes | None:
    """Foto del frente del envase en Open Food Facts, o None si no la tienen."""
    resp = http.get(
        OFF_URL.format(ean=ean),
        params={"fields": "image_front_small_url,image_front_url"},
        headers=OFF_HEADERS,
    )
    if resp.status_code != 200:
        return None
    product = resp.json().get("product") or {}
    url = product.get("image_front_url") or product.get("image_front_small_url")
    if not isinstance(url, str) or not _is_off_image(url):
        return None
    with http.stream("GET", url, headers=OFF_HEADERS) as img:
        if not _is_off_image(str(img.url)):  # por si redirigió a otro lado
            return None
        if img.status_code != 200 or not img.headers.get("content-type", "").startswith("image/"):
            return None
        data = b""
        for chunk in img.iter_bytes():
            data += chunk
            if len(data) > MAX_PHOTO_BYTES:
                return None
    return thumbnail(data)


def _is_off_image(url: str) -> bool:
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and any(
        host == h or host.endswith("." + h) for h in OFF_IMAGE_HOSTS
    )


def product_photo(conn: psycopg.Connection, http: httpx.Client, ean: str) -> bytes | None:
    """La foto real del producto, consultando Open Food Facts una sola vez por código."""
    if not re.fullmatch(r"\d{8,14}", ean):
        return None
    _ensure_photo_tables(conn)
    row = conn.execute("SELECT image FROM product_photos WHERE ean = %s", (ean,)).fetchone()
    if row:
        return bytes(row[0]) if row[0] is not None else None
    try:
        image = fetch_off_photo(http, ean)
    except (httpx.HTTPError, ValueError, OSError, Image.DecompressionBombError):
        # Sin conexión o respuesta rara: no se guarda, se vuelve a intentar la próxima.
        log.info("Open Food Facts no respondió para %s", ean, exc_info=True)
        return None
    conn.execute(
        "INSERT INTO product_photos (ean, image) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (ean, image),
    )
    conn.commit()
    return image
