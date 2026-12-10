import pytest

from app.matching.quantity import Purchase, plan_purchase
from app.matching.retrieve import Candidate, rrf
from app.matching.select import Mode, RatedCandidate, pick, rate_candidates
from app.matching.text import (
    expand_query,
    is_sold_by_weight,
    normalize_description,
    size_from_description,
)
from app.schemas import Ingredient, Unit


def cand(pid="1", desc="X", size=None, unit=None, price=1000.0):
    return Candidate(pid, desc, "", size, unit, price, None, None)


def test_normalize_description():
    assert normalize_description("PECH POLLO S/PIEL X KG") == "pechuga pollo sin piel por kilo"
    assert normalize_description("Queso Cremoso", "LA SERENÍSIMA") == "queso cremoso la serenisima"
    assert normalize_description("Arroz", "SIN MARCA") == "arroz"


@pytest.mark.parametrize(
    ("desc", "size", "unit", "expected"),
    [
        ("PECHUGA DE POLLO S/PIEL X KG", 1000, "g", True),
        ("CEBOLLA POR KILO", 1000, "g", True),
        ("HARINA 000 X 1 KG", 1000, "g", False),  # paquete de 1 kg, no al peso
        ("TAPAS PARA TARTA X 400 GRS", 400, "g", False),
    ],
)
def test_sold_by_weight(desc, size, unit, expected):
    assert is_sold_by_weight(desc, size, unit) is expected


def test_plan_purchase_by_weight_rounds_to_50g():
    p = plan_purchase(420, "g", cand(desc="PECHUGA X KG", size=1000, unit="g", price=9000))
    assert (p.quantity, p.unit_label, p.cost, p.covers_recipe) == (0.45, "kg", 4050.0, True)


def test_plan_purchase_packages():
    p = plan_purchase(900, "g", cand(desc="ARROZ X 500 GRS", size=500, unit="g", price=1500))
    assert (p.quantity, p.cost) == (2, 3000.0)
    p = plan_purchase(500, "g", cand(desc="ARROZ X 500 GRS", size=500, unit="g", price=1500))
    assert p.quantity == 1


def test_plan_purchase_incompatible_units():
    p = plan_purchase(2, "unidad", cand(desc="CEBOLLA X KG", size=1000, unit="g", price=900))
    assert (p.quantity, p.covers_recipe) == (1, False)


def test_rrf_prefers_items_in_both_rankings():
    assert rrf([["a", "b", "c"], ["c", "d"]])[0] == "c"


class InventingLLM:
    def generate_structured(self, *, system, user, schema):
        return schema.model_validate(
            {
                "ratings": [
                    {
                        "ingredient_index": 0,
                        "options": [
                            {"product_id": "inventado", "health_score": 5, "sold_by_weight": False}
                        ],
                    },
                    {
                        "ingredient_index": 1,
                        "options": [
                            {"product_id": "b", "health_score": 4, "sold_by_weight": False}
                        ],
                    },
                    {
                        "ingredient_index": 7,
                        "options": [
                            {"product_id": "a", "health_score": 4, "sold_by_weight": False}
                        ],
                    },
                ]
            }
        )


def test_rate_candidates_ignores_invented_ids():
    ings = [
        Ingredient(
            name=n,
            quantity=1,
            unit=Unit.unidad,
            buy_quantity=1,
            search_query=n,
            pantry_staple=False,
            grams=100,
            name_en=n,
        )
        for n in ("pollo", "tapas")
    ]
    result = rate_candidates(InventingLLM(), ings, [[cand("a")], [cand("b")]])
    assert result[0] == []
    assert [(r.candidate.product_id, r.health_score) for r in result[1]] == [("b", 4)]


class EchoLLM:
    """Acepta todos los candidatos y anota qué ingredientes recibió cada consulta."""

    def __init__(self):
        self.batches = []

    def generate_structured(self, *, system, user, schema):
        names, ratings = [], []
        for line in user.splitlines():
            if line.startswith("["):
                names.append(line[line.index("]") + 2 : line.index(":")])
                ratings.append({"ingredient_index": len(ratings), "options": []})
            elif "id=" in line:
                pid = line.split("id=")[1].split(" |")[0]
                ratings[-1]["options"].append(
                    {"product_id": pid, "health_score": 3, "sold_by_weight": False}
                )
        self.batches.append(names)
        return schema.model_validate({"ratings": ratings})


def test_rate_candidates_in_parallel_batches():
    names = ["a", "b", "c", "d", "e"]
    ings = [
        Ingredient(
            name=n,
            quantity=1,
            unit=Unit.unidad,
            buy_quantity=1,
            search_query=n,
            pantry_staple=False,
            grams=100,
            name_en=n,
        )
        for n in names
    ]
    # "c" no tiene candidatos: no se manda (no gasta tokens) y vuelve vacío.
    candidates = [[cand(f"{n}1"), cand(f"{n}2")] if n != "c" else [] for n in names]
    llm = EchoLLM()
    result = rate_candidates(llm, ings, candidates, batch_size=2)
    assert sorted(llm.batches) == [["a", "b"], ["d", "e"]]
    assert [[r.candidate.product_id for r in opts] for opts in result] == [
        ["a1", "a2"],
        ["b1", "b2"],
        [],
        ["d1", "d2"],
        ["e1", "e2"],
    ]


class FlakyLLM(EchoLLM):
    """Falla las primeras `failures` consultas."""

    def __init__(self, failures):
        super().__init__()
        self.failures = failures

    def generate_structured(self, *, system, user, schema):
        if self.failures > 0:
            self.failures -= 1
            raise RuntimeError("flagged")
        return super().generate_structured(system=system, user=user, schema=schema)


def _ings(names):
    return [
        Ingredient(
            name=n,
            quantity=1,
            unit=Unit.unidad,
            buy_quantity=1,
            search_query=n,
            pantry_staple=False,
            grams=100,
            name_en=n,
        )
        for n in names
    ]


def test_rate_candidates_retries_once():
    result = rate_candidates(FlakyLLM(failures=1), _ings(["a"]), [[cand("a1")]])
    assert [r.candidate.product_id for r in result[0]] == ["a1"]


def test_rate_candidates_single_batch_failing_twice_raises():
    with pytest.raises(RuntimeError):
        rate_candidates(FlakyLLM(failures=2), _ings(["a"]), [[cand("a1")]])


def rated(pid, cost, health):
    return RatedCandidate(cand(pid, price=cost), health, Purchase(1, "u.", cost, True))


OPTIONS = [
    rated("comun", 1000, 2),  # el más barato, poco sano
    rated("medio", 1100, 4),  # 10 % más caro, bastante más sano
    rated("premium", 2500, 5),  # el más sano, carísimo
]


@pytest.mark.parametrize(
    ("mode", "expected"),
    [(Mode.cheapest, "comun"), (Mode.balanced, "medio"), (Mode.healthiest, "premium")],
)
def test_pick_by_mode(mode, expected):
    assert pick(OPTIONS, mode).candidate.product_id == expected


def test_pick_empty():
    assert pick([], Mode.balanced) is None


def test_expand_query_adds_argentine_names():
    assert expand_query("tapas para tarta") == "tapas para tarta pascualina"
    assert expand_query("Pechuga de pollo") == "Pechuga de pollo suprema"
    assert expand_query("arroz") == "arroz"


@pytest.mark.parametrize(
    ("desc", "expected"),
    [
        ("QUESO CREMA LIGHT CARREFOUR CLASSIC X 290 GRS", (290, "g")),
        ("ESPINACA CONGELADA X 400 GRM", (400, "g")),
        ("Leche entera 1 LT", (1000, "ml")),
        ("Aceite de oliva x 0,5 l", (500, "ml")),
        ("HUEVOS BLANCOS X 12", None),
    ],
)
def test_size_from_description(desc, expected):
    assert size_from_description(desc) == expected


def test_plan_purchase_uses_size_in_description():
    product = cand(desc="QUESO CREMA LIGHT X 290 GRS", size=1, unit="unidad", price=3250)
    p = plan_purchase(400, "g", product)
    assert (p.quantity, p.cost, p.covers_recipe) == (2, 6500.0, True)


def test_llm_sold_by_weight_flag_only_for_1kg_packages():
    cebolla = cand(desc="CEBOLLA COMERCIAL", size=1000, unit="g", price=2190)
    assert plan_purchase(100, "g", cebolla).cost == 2190  # sin la marca, compra 1 kg
    p = plan_purchase(100, "g", cebolla, sold_by_weight=True)
    assert (p.quantity, p.unit_label, p.cost) == (0.1, "kg", 219.0)
    harina = cand(desc="HARINA 000", size=500, unit="g", price=900)
    assert plan_purchase(100, "g", harina, sold_by_weight=True).unit_label == "u."


def test_units_in_recipe_converted_with_estimated_grams():
    cebolla = cand(desc="CEBOLLA X KG", size=1000, unit="g", price=2000)
    p = plan_purchase(2, "unidad", cebolla, grams=300)
    assert (p.quantity, p.unit_label, p.cost, p.covers_recipe) == (0.3, "kg", 600.0, True)
    huevos = cand(desc="HUEVOS X 12", size=12, unit="unidad", price=4000)
    assert plan_purchase(2, "unidad", huevos, grams=100).quantity == 1


class PickAllLLM:
    def __init__(self, sold_by_weight=False):
        self.sold_by_weight = sold_by_weight

    def generate_structured(self, *, system, user, schema):
        return schema.model_validate(
            {
                "ratings": [
                    {
                        "ingredient_index": 0,
                        "options": [
                            {
                                "product_id": "1",
                                "health_score": 5,
                                "sold_by_weight": self.sold_by_weight,
                            }
                        ],
                    }
                ]
            }
        )


def test_buys_what_is_sold_not_what_is_used():
    # La receta usa 1/4 de morrón, pero se compra uno entero (unos 200 g, al peso).
    morron = Ingredient(
        name="morrón",
        quantity=0.25,
        unit=Unit.unidad,
        buy_quantity=1,
        search_query="morrón",
        pantry_staple=False,
        grams=50,
        name_en="peppers, sweet, red, raw",
    )
    product = cand("1", "Morrón rojo x kg", 1000, "g", price=4000.0)
    [[rated]] = rate_candidates(PickAllLLM(sold_by_weight=True), [morron], [[product]])
    assert rated.purchase == Purchase(0.2, "kg", 800.0, True)


def test_buy_quantity_never_below_what_the_recipe_uses():
    pollo = Ingredient(
        name="pechuga",
        quantity=600,
        unit=Unit.g,
        buy_quantity=500,
        search_query="pechuga",
        pantry_staple=False,
        grams=600,
        name_en="chicken breast, raw",
    )
    product = cand("1", "Pechuga 500 g", 500, "g", price=5000.0)
    [[rated]] = rate_candidates(PickAllLLM(), [pollo], [[product]])
    assert rated.purchase.quantity == 2
