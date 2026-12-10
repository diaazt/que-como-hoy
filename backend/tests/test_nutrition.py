"""Macros: lectura del zip del USDA y cálculo contra Postgres."""

import os
import zipfile

import pytest

from app.ingest.nutrition import parse_sr_legacy
from app.schemas import Ingredient, Recipe, Unit
from tests.fakes import HashEmbedder

DB_URL = os.environ.get("TEST_DATABASE_URL")
PREFIX = "FoodData_Central_sr_legacy_food_csv_2018-04/"


def _csv(header, rows):
    lines = [",".join(f'"{h}"' for h in header)]
    lines += [",".join(f'"{v}"' for v in row) for row in rows]
    return "\n".join(lines) + "\n"


@pytest.fixture
def usda_zip(tmp_path):
    """Zip chico con el mismo formato que el SR Legacy real."""
    nutrients = {  # fdc_id: (kcal, proteína, carbohidratos, grasa, fibra)
        171077: (120, 22.5, 0, 2.6, 0),  # pechuga cruda
        171078: (165, 31.0, 0, 3.6, 0),  # pechuga cocida
        170000: (40, 1.1, 9.3, 0.1, 1.7),  # cebolla
        173000: (884, 0, 0, 100, 0),  # aceite de oliva
        999999: (300, 10, 30, 15, 1),  # comida rápida (se excluye)
    }
    ids = {1008: 0, 1003: 1, 1005: 2, 1004: 3, 1079: 4}
    food_nutrient = []
    n = 1
    for fdc_id, values in nutrients.items():
        for nid, pos in ids.items():
            food_nutrient.append([n, fdc_id, nid, values[pos], "", "", "", "", "", "", ""])
            n += 1
        food_nutrient.append([n, fdc_id, 1007, 1.0, "", "", "", "", "", "", ""])  # ceniza
        n += 1
    path = tmp_path / "usda.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(
            PREFIX + "food_category.csv",
            _csv(
                ["id", "code", "description"],
                [
                    [5, "0500", "Poultry Products"],
                    [11, "1100", "Vegetables and Vegetable Products"],
                    [4, "0400", "Fats and Oils"],
                    [21, "2100", "Fast Foods"],
                ],
            ),
        )
        zf.writestr(
            PREFIX + "food.csv",
            _csv(
                ["fdc_id", "data_type", "description", "food_category_id", "publication_date"],
                [
                    [171077, "sr_legacy_food", "Chicken, broiler, breast, meat only, raw", 5, ""],
                    [
                        171078,
                        "sr_legacy_food",
                        "Chicken, broiler, breast, meat only, cooked",
                        5,
                        "",
                    ],
                    [170000, "sr_legacy_food", "Onions, raw", 11, ""],
                    [173000, "sr_legacy_food", "Oil, olive, salad or cooking", 4, ""],
                    [999999, "sr_legacy_food", "Fast foods, chicken sandwich", 21, ""],
                ],
            ),
        )
        zf.writestr(
            PREFIX + "food_nutrient.csv",
            _csv(
                [
                    "id",
                    "fdc_id",
                    "nutrient_id",
                    "amount",
                    "data_points",
                    "derivation_id",
                    "min",
                    "max",
                    "median",
                    "footnote",
                    "min_year_acquired",
                ],
                food_nutrient,
            ),
        )
    return path


def test_parse_sr_legacy(usda_zip):
    foods = {f.fdc_id: f for f in parse_sr_legacy(usda_zip)}
    assert set(foods) == {171077, 171078, 170000, 173000}  # sin comida rápida
    pechuga = foods[171077]
    assert (pechuga.kcal, pechuga.protein_g, pechuga.fat_g) == (120, 22.5, 2.6)
    assert pechuga.category == "Poultry Products"


class RawFoodLLM:
    """Elige el primer candidato crudo ('raw') o, si no hay, el primero que coincida."""

    calls = 0

    def generate_structured(self, *, system, user, schema):
        self.calls += 1
        choices, current = [], None
        for line in user.splitlines():
            if line.startswith("["):
                current = {"ingredient_index": int(line[1 : line.index("]")]), "fdc_id": None}
                key = line[line.index("(") + 1 : line.index(",")].split()[0].lower()
                choices.append(current)
            elif "fdc_id=" in line and current and current["fdc_id"] is None:
                fdc_id = int(line.split("fdc_id=")[1].split(" |")[0])
                desc = line.split(" | ")[1].lower()
                if key in desc and ("raw" in desc or "oil" in desc):
                    current["fdc_id"] = fdc_id
        return schema.model_validate({"choices": choices})


def ing(name, name_en, grams):
    return Ingredient(
        name=name,
        quantity=grams,
        unit=Unit.g,
        buy_quantity=grams,
        search_query=name,
        pantry_staple=False,
        grams=grams,
        name_en=name_en,
    )


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL no definida")
def test_compute_nutrition(usda_zip):
    from app.db import connect
    from app.ingest.load import ensure_schema
    from app.ingest.nutrition import embed_foods, load_foods
    from app.nutrition.service import compute_nutrition

    with connect(DB_URL) as conn:
        ensure_schema(conn)
        conn.execute("DROP TABLE IF EXISTS nutrition_memory")
        conn.execute("TRUNCATE foods")
        load_foods(conn, parse_sr_legacy(usda_zip))
        embed_foods(conn, HashEmbedder())
        recipe = Recipe(
            title="Pollo con cebolla",
            people=2,
            servings=2,
            makes="2 porciones",
            prep_minutes=30,
            ingredients=[
                ing("pechuga de pollo", "chicken breast, raw", 400),
                ing("cebolla", "onions, raw", 200),
                ing("aceite de oliva", "oil, olive", 10),
                ing("unicornio", "unicorn, raw", 50),
            ],
            steps=["..."],
            healthy_changes=["..."],
        )
        resp = compute_nutrition(conn, RawFoodLLM(), HashEmbedder(), recipe)
        # La segunda vez los alimentos salen de la memoria: ni modelo ni embeddings nuevos
        # (salvo "unicornio", que no tiene candidatos y no se guarda).
        llm = RawFoodLLM()
        again = compute_nutrition(conn, llm, HashEmbedder(), recipe)
        assert llm.calls == 0
        assert again == resp

    by_ing = {i.ingredient: i for i in resp.items}
    assert by_ing["pechuga de pollo"].fdc_id == 171077  # la cruda, no la cocida
    assert by_ing["pechuga de pollo"].macros.protein_g == 90.0
    assert by_ing["cebolla"].macros.kcal == 80.0
    assert by_ing["aceite de oliva"].macros.fat_g == 10.0
    assert resp.unmatched == ["unicornio"]
    # 480 + 80 + 88.4 = 648.4 kcal en total, la mitad por porción.
    assert resp.total.kcal == 648.4
    assert resp.per_serving.kcal == 324.2
    assert resp.per_serving.protein_g == round((90 + 2.2) / 2, 1)
