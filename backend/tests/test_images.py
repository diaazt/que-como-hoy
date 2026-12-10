import io
import os

import httpx
import pytest
from PIL import Image

from app.services import images

DB_URL = os.environ.get("TEST_DATABASE_URL")


def jpeg(color=(200, 120, 60), size=(800, 600)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "JPEG")
    return out.getvalue()


def test_thumbnail_is_small_and_square():
    thumb = Image.open(io.BytesIO(images.thumbnail(jpeg())))
    assert thumb.size == (images.THUMB_SIZE, images.THUMB_SIZE)


@pytest.mark.parametrize(
    "name, seed",
    [
        ("Cebolla", "cebolla"),
        ("morrón rojo", "morron"),
        ("Huevos", "huevo"),
        ("queso cremoso light", "queso-cremoso"),
        ("Pechuga de pollo", "pechuga-de-pollo"),
        ("carne picada magra", "carne-picada"),
    ],
)
def test_common_ingredients_have_a_ready_photo(name, seed):
    path = images._seed_for(images.ingredient_key(name))
    assert path is not None and path.stem == seed


def test_unknown_ingredient_has_no_seed():
    assert images._seed_for(images.ingredient_key("salsa de soja")) is None


def off_transport(has_photo: bool):
    def handler(request: httpx.Request) -> httpx.Response:
        if "api/v2/product" in request.url.path:
            product = (
                {"image_front_url": "https://images.openfoodfacts.org/front.jpg"}
                if has_photo
                else {}
            )
            return httpx.Response(200, json={"status": 1, "product": product})
        return httpx.Response(200, content=jpeg(), headers={"content-type": "image/jpeg"})

    return httpx.MockTransport(handler)


def test_fetch_off_photo():
    with httpx.Client(transport=off_transport(True)) as http:
        assert images.fetch_off_photo(http, "7790742034502")[:2] == b"\xff\xd8"
    with httpx.Client(transport=off_transport(False)) as http:
        assert images.fetch_off_photo(http, "7790742034502") is None


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_product_photo_asks_open_food_facts_once():
    import psycopg

    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, json={"status": 0, "product": {}})

    # Conexión simple: esta tabla no necesita la extensión vector.
    with (
        psycopg.connect(DB_URL) as conn,
        httpx.Client(transport=httpx.MockTransport(handler)) as http,
    ):
        conn.execute("DROP TABLE IF EXISTS product_photos")
        conn.commit()
        assert images.product_photo(conn, http, "7790742034502") is None
        assert images.product_photo(conn, http, "7790742034502") is None
        assert images.product_photo(conn, http, "no-es-ean") is None
    assert len(calls) == 1
