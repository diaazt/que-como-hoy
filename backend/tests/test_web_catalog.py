from app.ingest.web_catalog import parse_product


def vtex(name, unit="un", price=1000.0, regular=None, available=True, ean="779123"):
    return {
        "productName": name,
        "brand": "Marca",
        "items": [
            {
                "ean": ean,
                "nameComplete": name,
                "measurementUnit": unit,
                "unitMultiplier": 0.1 if unit == "kg" else 1,
                "sellers": [
                    {
                        "commertialOffer": {
                            "Price": price,
                            "PriceWithoutDiscount": regular or price,
                            "ListPrice": 999999,
                            "IsAvailable": available,
                        }
                    }
                ],
            }
        ],
    }


def test_sold_by_kg():
    p = parse_product(vtex("Zanahoria", unit="kg", price=1799))
    assert (p.description, p.size, p.size_unit, p.list_price) == ("Zanahoria X KG", 1000, "g", 1799)
    assert p.on_sale is False
    assert parse_product(vtex("Zanahoria Por Kg", unit="kg")).description == "Zanahoria Por Kg"


def test_packaged_size_and_promo():
    p = parse_product(vtex("Lentejas Secas 500 Gr", price=1500, regular=2000))
    assert (p.size, p.size_unit) == (500, "g")
    assert (p.list_price, p.on_sale) == (1500, True)
    assert parse_product(vtex("Huevos Blancos")).size_unit == "unidad"


def test_skips_unavailable_or_without_ean():
    assert parse_product(vtex("Palta", available=False)) is None
    assert parse_product(vtex("Palta", ean="")) is None
    assert parse_product(vtex("Palta", price=0)) is None
    assert parse_product({"items": []}) is None
