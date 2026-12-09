"""Evals del emparejamiento ingrediente -> producto.

    python -m app.evals.matching [--chains coto dia] [--out ../evals/results]

Necesita la base con precios y embeddings cargados y OPENAI_API_KEY.
Mide, por cadena:
- recall@k de la búsqueda: si algún candidato era correcto (error de búsqueda vs. de elección);
- precisión de la elección del LLM;
- cobertura: en cuántos casos se eligió algo;
- latencia de la consulta al LLM.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from app.config import get_settings
from app.db import connect
from app.ingest.chains import CHAINS
from app.llm.openai_provider import OpenAIEmbedder, OpenAIProvider
from app.matching.retrieve import Candidate, find_candidates
from app.matching.select import choose_products
from app.matching.text import normalize_description
from app.schemas import DEFAULT_LAT, DEFAULT_LON, Ingredient, Unit
from app.services.shopping import nearest_stores

CASES_PATH = Path(__file__).resolve().parents[3] / "evals" / "matching_cases.json"


def is_correct(product: Candidate | None, case: dict) -> bool:
    if product is None:
        return False
    text = normalize_description(product.description, product.brand)
    return any(w in text for w in case["expect_any"]) and not any(
        w in text for w in case["reject_any"]
    )


def run(chains: list[str], out_dir: Path | None) -> dict:
    settings = get_settings()
    llm = OpenAIProvider(settings.openai_api_key, settings.openai_model)
    embedder = OpenAIEmbedder(settings.openai_api_key, settings.openai_embedding_model)
    cases = json.loads(CASES_PATH.read_text())["cases"]
    ingredients = [
        Ingredient(
            name=c["name"],
            quantity=c["quantity"],
            unit=Unit(c["unit"]),
            search_query=c["name"],
            pantry_staple=False,
        )
        for c in cases
    ]
    embeddings = embedder.embed([c["name"] for c in cases])

    report: dict = {
        "model": settings.openai_model,
        "date": datetime.now().isoformat(),
        "chains": {},
    }
    with connect() as conn:
        price_date = conn.execute("SELECT max(price_date) FROM prices").fetchone()[0]
        for store in nearest_stores(conn, chains, DEFAULT_LAT, DEFAULT_LON, price_date):
            candidates = [
                find_candidates(
                    conn,
                    query=c["name"],
                    query_embedding=e,
                    store_id=store.store_id,
                    price_date=price_date,
                )
                for c, e in zip(cases, embeddings, strict=True)
            ]
            started = time.perf_counter()
            chosen = choose_products(llm, ingredients, candidates)
            latency = time.perf_counter() - started
            rows = []
            for case, cands, pick in zip(cases, candidates, chosen, strict=True):
                rows.append(
                    {
                        "ingredient": case["name"],
                        "retrieval_hit": any(is_correct(c, case) for c in cands),
                        "chosen": pick.description if pick else None,
                        "correct": is_correct(pick, case),
                    }
                )
            n = len(rows)
            report["chains"][store.chain] = {
                "store": f"{store.name} ({store.address})",
                "recall_at_k": round(sum(r["retrieval_hit"] for r in rows) / n, 3),
                "precision": round(sum(r["correct"] for r in rows) / n, 3),
                "coverage": round(sum(r["chosen"] is not None for r in rows) / n, 3),
                "llm_seconds": round(latency, 2),
                "rows": rows,
            }

    print(f"{'cadena':<12}{'recall@k':>10}{'precisión':>11}{'cobertura':>11}{'LLM s':>8}")
    for chain, r in report["chains"].items():
        print(
            f"{chain:<12}{r['recall_at_k']:>10.0%}{r['precision']:>11.0%}"
            f"{r['coverage']:>11.0%}{r['llm_seconds']:>8.1f}"
        )
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"matching_{datetime.now():%Y%m%d_%H%M}.json"
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2))
        print(f"Detalle en {path}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chains", nargs="*", default=[c.slug for c in CHAINS])
    parser.add_argument("--out", type=Path, default=CASES_PATH.parent / "results")
    args = parser.parse_args()
    run(args.chains, args.out)


if __name__ == "__main__":
    main()
