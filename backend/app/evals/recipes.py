"""Evals de cantidades de las recetas.

    python -m app.evals.recipes [--repeat 2] [--only "tortilla"] [--out ../evals/results]

Necesita OPENAI_API_KEY (no usa la base). Genera cada plato de evals/recipe_cases.json
para la cantidad de personas del caso y chequea:

- los mínimos y máximos del caso (ej. bife de chorizo para 2: 550 g o más de carne);
- reglas generales para todos los platos:
  - piezas: papa, zanahoria, zapallito, cebolla, huevo, etc. se usan enteras (morrón,
    limón o palta pueden ir por la mitad);
  - gramos coherentes: si dice 2 zanahorias, los gramos son de 2 zanahorias, no de 5;
  - comprar nunca es menos que usar.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from app.config import get_settings
from app.cooking.pieces import find_piece, normalize
from app.llm.openai_provider import OpenAIProvider
from app.schemas import Recipe, RecipeRequest
from app.services.recipes import generate_recipe

CASES_PATH = Path(__file__).resolve().parents[3] / "evals" / "recipe_cases.json"


@dataclass
class Result:
    dish: str
    people: int
    failures: list[str] = field(default_factory=list)
    checks: int = 0
    seconds: float = 0.0
    recipe: dict | None = None
    error: str | None = None


def _matches(name: str, check: dict) -> bool:
    text = normalize(name)
    return any(normalize(w) in text for w in check["any"]) and not any(
        normalize(w) in text for w in check.get("not", [])
    )


def case_failures(recipe: Recipe, case: dict) -> tuple[int, list[str]]:
    """Cuántos chequeos se hicieron y cuáles fallaron, con el detalle para leerlos."""
    failures: list[str] = []
    checks = 0
    for check in case["checks"]:
        checks += 1
        found = [i for i in recipe.ingredients if _matches(i.name, check)]
        total = sum(i.grams for i in found)
        detail = ", ".join(f"{i.name} {i.quantity:g} {i.unit.value} ({i.grams:g} g)" for i in found)
        if not found:
            failures.append(f"{check['label']}: no está en la receta")
        elif "min_g" in check and total < check["min_g"]:
            failures.append(f"{check['label']}: {total:g} g ({detail})")
        elif "max_g" in check and total > check["max_g"]:
            failures.append(f"{check['label']}: demasiado, {total:g} g ({detail})")
    return checks, failures


def general_failures(recipe: Recipe) -> tuple[int, list[str]]:
    """Reglas que valen para cualquier plato."""
    failures: list[str] = []
    checks = 0
    for ing in recipe.ingredients:
        if ing.pantry_staple:
            continue
        checks += 1
        if ing.buy_quantity + 1e-9 < ing.quantity:
            failures.append(f"compra menos de lo que usa: {ing.name}")
        hit = find_piece(ing.name)
        if hit is None or ing.unit.value != "unidad":
            continue
        key, piece = hit
        checks += 1
        steps = ing.quantity / piece.step
        if ing.quantity <= 0 or abs(steps - round(steps)) > 1e-6:
            failures.append(f"pieza partida: {ing.quantity:g} {key}")
        expected = ing.quantity * piece.grams
        if not (expected / 2.2 <= ing.grams <= expected * 2.2):
            failures.append(
                f"gramos incoherentes: {ing.quantity:g} {key} = {ing.grams:g} g "
                f"(una mediana pesa ~{piece.grams:g} g)"
            )
    return checks, failures


def make_request(dish: str, people: int) -> RecipeRequest:
    fields = RecipeRequest.model_fields
    key = "people" if "people" in fields else "servings"
    return RecipeRequest(dish=dish, **{key: people})


def run_case(llm: OpenAIProvider, case: dict) -> Result:
    result = Result(dish=case["dish"], people=case["people"])
    start = time.perf_counter()
    try:
        recipe = generate_recipe(llm, make_request(case["dish"], case["people"]))
    except Exception as exc:  # el eval sigue con los demás platos
        result.error = f"{type(exc).__name__}: {exc}"
        return result
    result.seconds = time.perf_counter() - start
    result.recipe = recipe.model_dump(mode="json")
    n1, f1 = case_failures(recipe, case)
    n2, f2 = general_failures(recipe)
    result.checks = n1 + n2
    result.failures = [*f1, *f2]
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat", type=int, default=1, help="Corridas por caso")
    parser.add_argument("--only", default="", help="Solo los platos que contengan esto")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    settings = get_settings()
    llm = OpenAIProvider(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        reasoning_effort=settings.openai_recipe_reasoning_effort or None,
    )
    cases = [
        c
        for c in json.loads(CASES_PATH.read_text())["cases"]
        if args.only.lower() in c["dish"].lower()
    ] * args.repeat
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(lambda c: run_case(llm, c), cases))

    ok_recipes = sum(1 for r in results if not r.failures and not r.error)
    total_checks = sum(r.checks for r in results)
    failed_checks = sum(len(r.failures) for r in results)
    for r in sorted(results, key=lambda r: (r.dish, r.people)):
        status = "ERROR " + r.error if r.error else ("ok" if not r.failures else "FALLA")
        print(f"- {r.dish} ({r.people} p.): {status}")
        for f in r.failures:
            print(f"    · {f}")
    print()
    print(f"Recetas sin fallas: {ok_recipes}/{len(results)} ({ok_recipes / len(results):.0%})")
    print(
        f"Chequeos que pasan: {total_checks - failed_checks}/{total_checks} "
        f"({(total_checks - failed_checks) / max(total_checks, 1):.0%})"
    )
    times = [r.seconds for r in results if not r.error]
    if times:
        print(f"Tiempo medio por receta: {sum(times) / len(times):.1f} s")

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        path = args.out / f"recipes-{datetime.now():%Y%m%d-%H%M%S}.json"
        path.write_text(json.dumps([r.__dict__ for r in results], ensure_ascii=False, indent=1))
        print(f"Detalle en {path}")


if __name__ == "__main__":
    main()
