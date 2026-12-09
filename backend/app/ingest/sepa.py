"""Lectura del dataset SEPA (Precios Claros).

Formato observado (archivo diario de datos.produccion.gob.ar/dataset/sepa-precios):

    sepa_<dia>.zip
      └─ <fecha>/sepa_<n>_comercio-sepa-<id>_<fecha>_<hora>.zip   (uno por empresa)
            ├─ comercio.csv
            ├─ sucursales.csv
            └─ productos.csv

Los CSV van separados por "|", con fin de línea CRLF y un pie de página
("Ultima actualizacion: ...") que hay que ignorar. Ojo con dos rarezas:
- `id_producto` es el código de barras; `productos_ean` es solo un flag 1/0 que indica
  si ese id es un EAN real o un código interno del comercio.
- Las unidades vienen escritas de muchas formas (grm, GRM, GR, kgm, KG, lt., UNI, EA, UD).
"""

from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from app.ingest.chains import DEFAULT_PROVINCES, ChainRule, match_chain, normalize_province
from app.matching.text import size_from_description

# Hay filas de prueba con precios simbólicos (0.01, 1.19). Debajo de esto se descartan.
MIN_VALID_PRICE = 50.0
# Un envase de menos de 5 g o 5 ml casi seguro está informado en kilos o litros.
MIN_PACKAGE_SIZE = 5.0

_UNIT_ALIASES: dict[str, tuple[str, float]] = {
    # unidad cruda -> (unidad base, factor)
    "g": ("g", 1),
    "gr": ("g", 1),
    "grm": ("g", 1),
    "grs": ("g", 1),
    "gramos": ("g", 1),
    "kg": ("g", 1000),
    "kgm": ("g", 1000),
    "kilo": ("g", 1000),
    "kilogramo": ("g", 1000),
    "ml": ("ml", 1),
    "mlt": ("ml", 1),
    "cc": ("ml", 1),
    "cm3": ("ml", 1),
    "l": ("ml", 1000),
    "lt": ("ml", 1000),
    "lts": ("ml", 1000),
    "ltr": ("ml", 1000),
    "litro": ("ml", 1000),
    "litros": ("ml", 1000),
    "un": ("unidad", 1),
    "uni": ("unidad", 1),
    "unidad": ("unidad", 1),
    "ud": ("unidad", 1),
    "ea": ("unidad", 1),
    "u": ("unidad", 1),
    "unid": ("unidad", 1),
}


def normalize_unit(raw: str) -> tuple[str, float] | None:
    """Devuelve (unidad base, factor) o None si no se reconoce."""
    key = raw.strip().lower().rstrip(".")
    return _UNIT_ALIASES.get(key)


def parse_number(raw: str) -> float | None:
    value = raw.strip().replace(",", ".")
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


@dataclass(frozen=True)
class Store:
    store_id: str  # "<id_comercio>-<id_bandera>-<id_sucursal>"
    chain: str
    bandera_name: str
    name: str
    address: str
    locality: str
    province: str
    lat: float | None
    lon: float | None


@dataclass(frozen=True)
class PriceRow:
    store_id: str
    chain: str
    product_id: str
    is_ean: bool
    description: str
    brand: str
    size: float | None  # tamaño del envase en unidad base (g, ml o unidad)
    size_unit: str | None
    list_price: float
    promo_price: float | None
    promo_text: str | None


def _read_csv(zf: zipfile.ZipFile, suffix: str) -> Iterator[dict[str, str]]:
    name = next((n for n in zf.namelist() if n.endswith(suffix)), None)
    if name is None:
        return
    raw = zf.read(name)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter="|", quoting=csv.QUOTE_NONE)
    for row in reader:
        first = (row.get(reader.fieldnames[0]) or "").strip() if reader.fieldnames else ""
        if not first.isdigit():  # pie de página o líneas vacías
            continue
        yield {k.strip(): (v or "") for k, v in row.items() if k}


def _store_id(row: dict[str, str]) -> str:
    return "-".join(row[k].strip() for k in ("id_comercio", "id_bandera", "id_sucursal"))


def _key(row: dict[str, str]) -> tuple[str, str]:
    return row["id_comercio"].strip(), row["id_bandera"].strip()


def parse_company_zip(
    zf: zipfile.ZipFile, provinces: frozenset[str] = DEFAULT_PROVINCES
) -> tuple[list[Store], Iterator[PriceRow]]:
    """Lee el zip de una empresa. Devuelve sus sucursales elegidas y un iterador de precios."""
    banderas: dict[tuple[str, str], tuple[ChainRule, str]] = {}
    for row in _read_csv(zf, "comercio.csv"):
        bandera_name = row.get("comercio_bandera_nombre", "")
        rule = match_chain(row.get("comercio_cuit", ""), bandera_name)
        if rule:
            banderas[_key(row)] = (rule, bandera_name.strip())
    if not banderas:
        return [], iter(())

    stores: dict[str, Store] = {}
    for row in _read_csv(zf, "sucursales.csv"):
        match = banderas.get(_key(row))
        if not match:
            continue
        province = normalize_province(row.get("sucursales_provincia", ""))
        if province not in provinces:
            continue
        store_id = _store_id(row)
        street = (
            f"{row.get('sucursales_calle', '').strip()} {row.get('sucursales_numero', '').strip()}"
        )
        stores[store_id] = Store(
            store_id=store_id,
            chain=match[0].slug,
            bandera_name=match[1],
            name=row.get("sucursales_nombre", "").strip(),
            address=street.strip(),
            locality=row.get("sucursales_localidad", "").strip(),
            province=province,
            lat=parse_number(row.get("sucursales_latitud", "")),
            lon=parse_number(row.get("sucursales_longitud", "")),
        )

    def prices() -> Iterator[PriceRow]:
        for row in _read_csv(zf, "productos.csv"):
            store_id = _store_id(row)
            store = stores.get(store_id)
            if store is None:
                continue
            price = parse_number(row.get("productos_precio_lista", ""))
            if price is None or price < MIN_VALID_PRICE:
                continue
            qty = parse_number(row.get("productos_cantidad_presentacion", ""))
            unit = normalize_unit(row.get("productos_unidad_medida_presentacion", ""))
            size, size_unit = (qty * unit[1], unit[0]) if qty and unit else (None, None)
            if size_unit == "unidad" and size == 1:
                # "1 unidad" con el tamaño real en la descripción ("... X 290 GRS").
                size, size_unit = size_from_description(row.get("productos_descripcion", "")) or (
                    size,
                    size_unit,
                )
            if size is not None and size_unit in ("g", "ml") and size < MIN_PACKAGE_SIZE:
                # Algunas cadenas informan "0.75" con unidad ml para una botella de 750 ml.
                size *= 1000
            promo = parse_number(row.get("productos_precio_unitario_promo1", ""))
            promo_text = row.get("productos_leyenda_promo1", "").strip() or None
            yield PriceRow(
                store_id=store_id,
                chain=store.chain,
                product_id=row["id_producto"].strip(),
                is_ean=row.get("productos_ean", "").strip() == "1",
                description=" ".join(row.get("productos_descripcion", "").split()),
                brand=row.get("productos_marca", "").strip(),
                size=size,
                size_unit=size_unit,
                list_price=price,
                promo_price=promo if promo and promo >= MIN_VALID_PRICE else None,
                promo_text=promo_text,
            )

    return list(stores.values()), prices()


def iter_company_zips(path: Path) -> Iterator[zipfile.ZipFile]:
    """Recorre los zips por empresa dentro del zip diario."""
    with zipfile.ZipFile(path) as outer:
        for name in outer.namelist():
            if not name.endswith(".zip"):
                continue
            with zipfile.ZipFile(io.BytesIO(outer.read(name))) as inner:
                yield inner
