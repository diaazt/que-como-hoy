"""Evals del emparejamiento ingrediente -> producto.

    python -m app.evals.matching [--chains coto dia] [--out ../evals/results]

Necesita la base con precios y embeddings cargados y OPENAI_API_KEY.
Mide, por cadena:
- recall@k de la búsqueda: si algún candidato era correcto (error de búsqueda vs. de elección);
- precisión de los productos que el LLM marcó como válidos;
- precisión de lo elegido en cada modo (barato, equilibrado, sano);
- cobertura: en cuántos casos se eligió algo;
- costo y salud promedio de cada modo, para ver el intercambio entre precio y salud;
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
from app.matching.select import Mode, pick, rate_candidates
from app.matching.text import expand_query, normalize_description
from app.schemas import DEFAULT_LAT, DEFAULT_LON, Ingredient, Unit
from app.services.shopping import fallback_store, nearest_stores, web_store

CASES_PATH = Path(__file__).resolve().parents[3] / "evals" / "matching_cases.json"


def is_correct(product: Candidate | None, case: dict) -> bool:
    if product is None:
        return False
    text = normalize_description(product.description, product.brand)
    return any(w in text for w in case["expect_any"]) and not any(
        w in text for w in case["reject_any"]
    )


def run(chains: list[str], out_dir: Path | None, fallback: str = "no") -> dict:
    settings = get_settings()
    llm = OpenAIProvider(
        settings.openai_api_key,
        settings.openai_model,
        reasoning_effort=settings.openai_reasoning_effort or None,
    )
    embedder = OpenAIEmbedder(settings.openai_api_key, settings.openai_embedding_model)
    cases = json.loads(CASES_PATH.read_text())["cases"]
    ingredients = [
        Ingredient(
            name=c["name"],
            quantity=c["quantity"],
            unit=Unit(c["unit"]),
            buy_quantity=c["quantity"],
            search_query=c["name"],
            pantry_staple=False,
            grams=c["quantity"] if c["unit"] != "unidad" else c["quantity"] * 100,
            name_en=c["name"],
        )
        for c in cases
    ]
    embeddings = embedder.embed([expand_query(c["name"]) for c in cases])

    report: dict = {
        "model": settings.openai_model,
        "date": datetime.now().isoformat(),
        "chains": {},
    }
    with connect() as conn:
        price_date = conn.execute("SELECT max(price_date) FROM prices").fetchone()[0]
        for store in nearest_stores(conn, chains, DEFAULT_LAT, DEFAULT_LON, price_date):

            def search(store_id: str, indices: list[int]):
                return [
                    find_candidates(
                        conn,
                        query=expand_query(cases[i]["name"]),
                        query_embedding=embeddings[i],
                        store_id=store_id,
                        price_date=price_date,
                    )
                    for i in indices
                ]

            all_idx = list(range(len(cases)))
            candidates = search(store.store_id, all_idx)
            started = time.perf_counter()
            rated = rate_candidates(llm, ingredients, candidates)
            latency = time.perf_counter() - started
            # Lo que falta se busca en otra sucursal y, con --web, en la tienda online,
            # igual que en app/services/shopping.py.
            sources = []
            if fallback in ("sucursal", "web"):
                sources.append(
                    lambda st: fallback_store(conn, st, DEFAULT_LAT, DEFAULT_LON, price_date)
                )
            if fallback == "web":
                sources.append(lambda st: web_store(conn, st, price_date))
            from_other = {}
            for source in sources:
                missing = [i for i in all_idx if not rated[i]]
                backup = source(store) if missing else None
                if backup is None:
                    continue
                extra_cands = search(backup.store_id, missing)
                extra = rate_candidates(llm, [ingredients[i] for i in missing], extra_cands)
                for i, c, o in zip(missing, extra_cands, extra, strict=True):
                    candidates[i] = candidates[i] + c
                    if o:
                        rated[i] = o
                        from_other[i] = backup.name
            rows = []
            for case, cands, options in zip(cases, candidates, rated, strict=True):
                picks = {m.value: pick(options, m) for m in Mode}
                rows.append(
                    {
                        "ingredient": case["name"],
                        "from_other_store": from_other.get(len(rows)),
                        "retrieval_hit": any(is_correct(c, case) for c in cands),
                        "accepted": [
                            (o.candidate.description, o.health_score, is_correct(o.candidate, case))
                            for o in options
                        ],
                        "picks": {
                            m: {
                                "product": p.candidate.description,
                                "cost": p.purchase.cost,
                                "health": p.health_score,
                                "correct": is_correct(p.candidate, case),
                            }
                            if p
                            else None
                            for m, p in picks.items()
                        },
                    }
                )
            n = len(rows)
            accepted = [a for r in rows for a in r["accepted"]]
            summary = {
                "store": f"{store.name} ({store.address})",
                "recall_at_k": round(sum(r["retrieval_hit"] for r in rows) / n, 3),
                "accepted_precision": round(sum(a[2] for a in accepted) / len(accepted), 3)
                if accepted
                else None,
                "coverage": round(sum(bool(r["accepted"]) for r in rows) / n, 3),
                "from_other_store": sum(bool(r["from_other_store"]) for r in rows),
                "llm_seconds": round(latency, 2),
            }
            for m in Mode:
                chosen = [r["picks"][m.value] for r in rows if r["picks"][m.value]]
                summary[m.value] = {
                    "precision": round(sum(c["correct"] for c in chosen) / n, 3),
                    "total_cost": round(sum(c["cost"] for c in chosen), 2),
                    "avg_health": round(sum(c["health"] for c in chosen) / len(chosen), 2)
                    if chosen
                    else None,
                }
            summary["rows"] = rows
            report["chains"][store.chain] = summary

    header = f"{'cadena':<11}{'recall@k':>9}{'válidos ok':>11}{'cobertura':>10}"
    header += "".join(f"{m.value:>24}" for m in Mode)
    print(header)
    for chain, r in report["chains"].items():
        line = f"{chain:<11}{r['recall_at_k']:>9.0%}"
        line += f"{(r['accepted_precision'] or 0):>11.0%}{r['coverage']:>10.0%}"
        line += f" (+{r['from_other_store']})"
        for m in Mode:
            x = r[m.value]
            line += (
                f"{x['precision']:>6.0%} ${x['total_cost']:>9,.0f} ♥{x['avg_health'] or 0:>4.1f}"
            )
        print(line)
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
    parser.add_argument(
        "--fallback",
        choices=["no", "sucursal", "web"],
        default="no",
        help="Buscar lo que falta en otra sucursal (y en la tienda online con 'web')",
    )
    args = parser.parse_args()
    run(args.chains, args.out, args.fallback)


if __name__ == "__main__":
    main()
