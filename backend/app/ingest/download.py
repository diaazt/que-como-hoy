"""Descarga del zip diario de SEPA desde el portal de datos abiertos (CKAN)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx

CKAN_URL = "https://datos.produccion.gob.ar/api/3/action/package_show"
DATASET_ID = "sepa-precios"


def latest_resource(client: httpx.Client) -> dict:
    """El dataset tiene un zip por día de la semana; elige el actualizado más recientemente."""
    resp = client.get(CKAN_URL, params={"id": DATASET_ID})
    resp.raise_for_status()
    resources = [
        r
        for r in resp.json()["result"]["resources"]
        if (r.get("format") or "").lower() == "zip" or r["url"].endswith(".zip")
    ]
    if not resources:
        raise RuntimeError("No se encontraron zips en el dataset SEPA")
    return max(resources, key=lambda r: r.get("last_modified") or r.get("created") or "")


def resource_date(resource: dict) -> date:
    """Fecha de los precios, tomada del nombre del recurso o de su última modificación."""
    # La descripción suele decir "Precios SEPA Minoristas miercoles, 2026-12-09".
    text = resource.get("description") or ""
    for token in text.replace(",", " ").split():
        try:
            return date.fromisoformat(token)
        except ValueError:
            continue
    return date.fromisoformat((resource.get("last_modified") or resource["created"])[:10])


def download_latest(dest_dir: Path) -> tuple[Path, date]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=httpx.Timeout(30, read=300), follow_redirects=True) as client:
        resource = latest_resource(client)
        price_date = resource_date(resource)
        target = dest_dir / f"sepa_{price_date.isoformat()}.zip"
        if target.exists():
            return target, price_date
        tmp = target.with_suffix(".part")
        with client.stream("GET", resource["url"]) as resp:
            resp.raise_for_status()
            with tmp.open("wb") as fh:
                for chunk in resp.iter_bytes(1 << 20):
                    fh.write(chunk)
        tmp.rename(target)
    return target, price_date
