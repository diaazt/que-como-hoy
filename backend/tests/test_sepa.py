import pytest

from app.ingest.chains import match_chain, normalize_province
from app.ingest.sepa import iter_company_zips, normalize_unit, parse_company_zip


def load(path):
    stores, prices = [], []
    for company in iter_company_zips(path):
        s, p = parse_company_zip(company)
        stores += s
        prices += list(p)
    return stores, prices


def test_only_selected_chains_and_provinces(sepa_zip):
    stores, _ = load(sepa_zip)
    # Jumbo no está en la lista, Córdoba queda afuera, Estación Lima no es una cadena elegida.
    assert {s.store_id: s.chain for s in stores} == {"9-1-180": "vea", "9-2-200": "disco"}


def test_prices_are_cleaned(sepa_zip):
    _, prices = load(sepa_zip)
    by_id = {p.product_id: p for p in prices}
    # El precio simbólico de 1.19 se descarta.
    assert "0000000001052" not in by_id
    pollo = by_id["7790000000011"]
    assert pollo.store_id == "9-1-180"
    assert (pollo.size, pollo.size_unit) == (1000, "g")
    assert pollo.promo_price == 7990.0 and pollo.promo_text == "2x1 jueves"
    tapas = by_id["7790000000028"]
    assert tapas.list_price == 2150.50  # coma decimal
    assert tapas.description == "TAPAS PARA TARTA HOJALDRE X 400 GRS"
    assert (tapas.size, tapas.size_unit) == (400, "g")
    assert tapas.is_ean


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("grm", ("g", 1)),
        ("GR", ("g", 1)),
        ("kgm", ("g", 1000)),
        ("KG", ("g", 1000)),
        ("lt.", ("ml", 1000)),
        ("cc", ("ml", 1)),
        ("UNI", ("unidad", 1)),
        ("EA", ("unidad", 1)),
        ("UD", ("unidad", 1)),
        ("caja", None),
    ],
)
def test_normalize_unit(raw, expected):
    assert normalize_unit(raw) == expected


def test_chain_matching():
    assert match_chain("30687310434", "Hipermercado Carrefour").slug == "carrefour"
    assert match_chain("30687310434", "Express").slug == "carrefour"
    assert match_chain("30590360763", "Disco").slug == "disco"
    assert match_chain("30590360763", "Jumbo") is None
    assert match_chain("30548083156", "COTO CICSA").slug == "coto"


def test_normalize_province():
    assert normalize_province("Buenos Aires") == "AR-B"
    assert normalize_province(" ar-c ") == "AR-C"


def test_package_size_reported_in_liters_is_fixed(sepa_zip):
    _, prices = load(sepa_zip)
    vino = next(p for p in prices if p.product_id == "7790000000042")
    assert (vino.size, vino.size_unit) == (750, "ml")
