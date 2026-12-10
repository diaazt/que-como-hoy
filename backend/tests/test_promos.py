from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.promos.api import PromoRequest, compute
from app.promos.calc import evaluate, to_lines
from app.promos.catalog import load_files, promos_for
from app.promos.categories import classify
from app.promos.entities import ENTITY_BY_SLUG
from app.promos.models import Category, Promo, PromoFile

THURSDAY = date(2026, 12, 10)
TUESDAY = date(2026, 12, 8)


def promo(**kw) -> Promo:
    base = dict(
        id="x",
        chain="coto",
        entity="galicia",
        payment="Crédito",
        days=["jueves"],
        discount_pct=20,
        installments=None,
        applies_to=[],
        cap_amount=None,
        cap_period=None,
        min_purchase=None,
        channel="tienda",
        requires=None,
        excludes=[],
        instant=True,
        valid_from=None,
        valid_to=None,
        source_url="https://example.com",
        notes=None,
    )
    base.update(kw)
    return Promo.model_validate(base)


def files(*promos: Promo) -> tuple[PromoFile, ...]:
    return (
        PromoFile(
            chain="coto", verified_at=THURSDAY, source_url="https://e.com", promos=list(promos)
        ),
    )


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Pechuga de pollo x kg", Category.carniceria),
        ("Carne picada especial", Category.carniceria),
        ("Tomate redondo x kg", Category.frutas_verduras),
        ("Huevos blancos x 12", Category.huevos),
        ("Jamón cocido feteado", Category.fiambreria),
        ("Puré de tomate Arcor 520 g", None),
        ("Caldo de pollo Knorr", None),
        ("Fideos tirabuzón 500 g", None),
        ("Leche descremada 1 l", None),
    ],
)
def test_classify(name, expected):
    assert classify(name) == expected


def test_evaluate_applies_cap_exclusions_and_minimum():
    lines = to_lines([("Pechuga de pollo", 10000), ("Fideos", 2000), ("Queso crema", 3000)])
    p = promo(discount_pct=30, cap_amount=1000, excludes=["carniceria"])
    s = evaluate(p, lines)
    assert s.eligible_total == 5000
    assert s.saving == 1000 and s.capped

    assert evaluate(promo(min_purchase=20000), lines) is None
    assert evaluate(promo(discount_pct=10), lines).saving == 1500


def test_promos_for_filters_weekday_and_validity():
    fs = files(
        promo(id="a"),
        promo(id="b", days=["martes"]),
        promo(id="c", valid_to=date(2026, 11, 30)),
    )
    assert [p.id for p in promos_for("coto", THURSDAY, fs)] == ["a"]


def test_compute_picks_best_for_my_entities_and_shows_missed():
    fs = files(
        promo(id="mine", entity="galicia", discount_pct=10),
        promo(id="better", entity="nacion", discount_pct=30),
        promo(id="cond", entity="galicia", discount_pct=40, requires="Plan Sueldo"),
        promo(id="online", entity="galicia", discount_pct=50, channel="online"),
    )
    req = PromoRequest(
        lists=[{"chain": "coto", "items": [{"name": "Fideos", "cost": 1000}]}],
        entities=["galicia"],
        start=THURSDAY,
        days=1,
    )
    day = compute(req, files=fs).days[0]
    c = day.chains[0]
    assert c.best.promo_id == "mine" and c.best.total_with_promo == 900
    assert c.missed.promo_id == "better"

    req.include_conditional = True
    assert compute(req, files=fs).days[0].chains[0].best.promo_id == "cond"


def test_compute_picks_cheapest_chain_per_day():
    fs = (
        PromoFile(
            chain="coto",
            verified_at=THURSDAY,
            source_url="https://e.com",
            promos=[promo(id="c", discount_pct=30)],
        ),
    )
    req = PromoRequest(
        lists=[
            {"chain": "coto", "items": [{"name": "Arroz", "cost": 1000}]},
            {"chain": "dia", "items": [{"name": "Arroz", "cost": 800}]},
        ],
        entities=["galicia"],
        start=TUESDAY,
        days=3,
    )
    days = compute(req, files=fs).days
    assert [d.cheapest_chain for d in days] == ["dia", "dia", "coto"]  # martes, miércoles, jueves
    assert days[2].cheapest_total == 700


def test_curated_data_is_valid():
    fs = load_files()
    assert {f.chain for f in fs} >= {"coto", "carrefour", "dia", "changomas", "vea", "disco"}
    ids = [p.id for f in fs for p in f.promos]
    assert len(ids) == len(set(ids))
    for f in fs:
        for p in f.promos:
            assert p.chain == f.chain
            assert p.entity in ENTITY_BY_SLUG, p.entity
            assert p.source_url.startswith("https://")
            assert (p.cap_amount is None) == (p.cap_period is None), p.id


def test_api_endpoints():
    client = TestClient(app)
    entities = client.get("/promos/entities").json()
    assert any(e["slug"] == "modo" and e["promo_count"] > 0 for e in entities)

    resp = client.post(
        "/promos/apply",
        json={
            "lists": [{"chain": "coto", "items": [{"name": "Lentejas", "cost": 5000}]}],
            "entities": ["modo"],
            "start": "2026-12-08",
            "days": 1,
        },
    )
    assert resp.status_code == 200
    best = resp.json()["days"][0]["chains"][0]["best"]
    assert best["entity"] == "modo" and best["saving"] == 1250


def test_product_scoped_promo_only_counts_matching_items():
    lines = to_lines([("Galletitas de agua", 2000), ("Lentejas secas", 1000), ("Arroz", 3000)])
    p = promo(discount_pct=40, applies_to=["galletita", "lenteja"])
    assert evaluate(p, lines).eligible_total == 3000
    assert evaluate(p, to_lines([("Arroz", 3000)])) is None


def test_installments_are_listed_apart_and_mine_first():
    fs = files(
        promo(id="mp3", entity="mercadopago", discount_pct=0, installments=3, min_purchase=150000),
        promo(id="nx4", entity="naranjax", discount_pct=0, installments=4),
        promo(id="any3", entity="todos", discount_pct=0, installments=3),
        promo(
            id="snack", entity="cencopay", discount_pct=0, installments=6, applies_to=["galletita"]
        ),
    )
    req = PromoRequest(
        lists=[{"chain": "coto", "items": [{"name": "Fideos", "cost": 1000}]}],
        entities=["mercadopago"],
        start=THURSDAY,
        days=1,
    )
    c = compute(req, files=fs).days[0].chains[0]
    assert c.best is None  # las cuotas no bajan el precio
    assert [(o.promo_id, o.mine) for o in c.installments] == [("any3", True), ("nx4", False)]
