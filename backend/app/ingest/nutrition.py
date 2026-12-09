"""Carga la tabla de composición de alimentos del USDA (SR Legacy, dominio público).

    python -m app.ingest.nutrition            # descarga (~6 MB) y carga
    python -m app.ingest.nutrition --zip FoodData_Central_sr_legacy_food_csv_2018-04.zip

Se usa SR Legacy porque cubre ~7.800 alimentos genéricos (crudos, cocidos, enlatados).
Más adelante se puede sumar la tabla argentina ARGENFOOD para los alimentos locales.
"""

from __future__ import annotations

import argparse
import csv
import io
import logging
import zipfile
from dataclasses import dataclass
from pathlib import Path

import httpx
import psycopg

from app.config import get_settings
from app.db import connect
from app.ingest.load import ensure_schema
from app.llm.base import Embedder
from app.llm.openai_provider import OpenAIEmbedder

log = logging.getLogger(__name__)

SR_LEGACY_URL = (
    "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"
)
NUTRIENT_IDS = {
    1008: "kcal",  # Energy (KCAL)
    1003: "protein_g",
    1005: "carbs_g",  # Carbohydrate, by difference
    1004: "fat_g",  # Total lipid (fat)
    1079: "fiber_g",  # Fiber, total dietary
}
# Categorías que no sirven para cocinar en casa.
EXCLUDED_CATEGORIES = {
    "Baby Foods",
    "Fast Foods",
    "Restaurant Foods",
    "Meals, Entrees, and Side Dishes",
    "American Indian/Alaska Native Foods",
    "Branded Food Products Database",
    "Quality Control Materials",
}


@dataclass(frozen=True)
class Food:
    fdc_id: int
    description: str
    category: str
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float


def _rows(zf: zipfile.ZipFile, filename: str):
    name = next(n for n in zf.namelist() if n.endswith("/" + filename) or n == filename)
    with zf.open(name) as fh:
        yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", newline=""))


def parse_sr_legacy(path: Path) -> list[Food]:
    with zipfile.ZipFile(path) as zf:
        categories = {r["id"]: r["description"] for r in _rows(zf, "food_category.csv")}
        foods = {
            int(r["fdc_id"]): (r["description"], categories.get(r["food_category_id"], ""))
            for r in _rows(zf, "food.csv")
        }
        values: dict[int, dict[str, float]] = {}
        for r in _rows(zf, "food_nutrient.csv"):
            field = NUTRIENT_IDS.get(int(r["nutrient_id"]))
            if field and r["amount"]:
                values.setdefault(int(r["fdc_id"]), {})[field] = float(r["amount"])

    result = []
    for fdc_id, (description, category) in foods.items():
        v = values.get(fdc_id, {})
        if category in EXCLUDED_CATEGORIES or "kcal" not in v:
            continue
        result.append(
            Food(
                fdc_id=fdc_id,
                description=description,
                category=category,
                kcal=v["kcal"],
                protein_g=v.get("protein_g", 0.0),
                carbs_g=v.get("carbs_g", 0.0),
                fat_g=v.get("fat_g", 0.0),
                fiber_g=v.get("fiber_g", 0.0),
            )
        )
    return result


def load_foods(conn: psycopg.Connection, foods: list[Food]) -> None:
    ensure_schema(conn)
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO foods (fdc_id, description, category, kcal, protein_g, carbs_g,
                               fat_g, fiber_g)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (fdc_id) DO UPDATE SET
                description = EXCLUDED.description, category = EXCLUDED.category,
                kcal = EXCLUDED.kcal, protein_g = EXCLUDED.protein_g,
                carbs_g = EXCLUDED.carbs_g, fat_g = EXCLUDED.fat_g, fiber_g = EXCLUDED.fiber_g,
                embedding = CASE WHEN foods.description = EXCLUDED.description
                                 THEN foods.embedding END
            """,
            [
                (
                    f.fdc_id,
                    f.description,
                    f.category,
                    f.kcal,
                    f.protein_g,
                    f.carbs_g,
                    f.fat_g,
                    f.fiber_g,
                )
                for f in foods
            ],
        )


def embed_foods(conn: psycopg.Connection, embedder: Embedder, batch_size: int = 1000) -> int:
    total = 0
    while True:
        rows = conn.execute(
            "SELECT fdc_id, description FROM foods WHERE embedding IS NULL LIMIT %s",
            (batch_size,),
        ).fetchall()
        if not rows:
            return total
        vectors = embedder.embed([r[1] for r in rows])
        with conn.cursor() as cur:
            cur.executemany(
                "UPDATE foods SET embedding = %s WHERE fdc_id = %s",
                [(v, r[0]) for r, v in zip(rows, vectors, strict=True)],
            )
        conn.commit()
        total += len(rows)


def download(dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / SR_LEGACY_URL.rsplit("/", 1)[1]
    if not target.exists():
        with httpx.Client(timeout=120, follow_redirects=True) as client:
            resp = client.get(SR_LEGACY_URL)
            resp.raise_for_status()
            target.write_bytes(resp.content)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga la tabla nutricional del USDA")
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    path = args.zip or download(args.data_dir)
    foods = parse_sr_legacy(path)
    settings = get_settings()
    with connect() as conn:
        load_foods(conn, foods)
        conn.commit()
        n = embed_foods(
            conn, OpenAIEmbedder(settings.openai_api_key, settings.openai_embedding_model)
        )
    log.info("Alimentos cargados: %d (embeddings nuevos: %d)", len(foods), n)


if __name__ == "__main__":
    main()
