import pytest

from app.matching.quantity import Purchase, plan_purchase
from app.matching.retrieve import Candidate, rrf
from app.matching.select import Mode, RatedCandidate, pick, rate_candidates
from app.matching.text import is_sold_by_weight, normalize_description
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
                        "options": [{"product_id": "inventado", "health_score": 5}],
                    },
                    {"ingredient_index": 1, "options": [{"product_id": "b", "health_score": 4}]},
                    {"ingredient_index": 7, "options": [{"product_id": "a", "health_score": 4}]},
                ]
            }
        )


def test_rate_candidates_ignores_invented_ids():
    ings = [
        Ingredient(
            name=n,
            quantity=1,
            unit=Unit.unidad,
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
