"""Cuánto hay que comprar de un producto para cubrir lo que pide la receta."""

import math
from dataclasses import dataclass

from app.matching.retrieve import Candidate


@dataclass(frozen=True)
class Purchase:
    quantity: float  # paquetes, o kilos si se vende por peso
    unit_label: str  # "u." o "kg"
    cost: float
    covers_recipe: bool  # False si no se pudo comparar unidades


def plan_purchase(required: float, required_unit: str, product: Candidate) -> Purchase:
    if product.sold_by_weight and required_unit == "g":
        # Se pide al peso; redondeamos hacia arriba a 50 g como en el mostrador.
        kilos = math.ceil(required / 50) * 50 / 1000
        return Purchase(kilos, "kg", round(kilos * product.list_price, 2), True)

    if product.size and product.size_unit == required_unit:
        packages = max(1, math.ceil(required / product.size - 1e-9))
        return Purchase(packages, "u.", round(packages * product.list_price, 2), True)

    # Unidades que no se pueden comparar (ej. "2 unidades" de cebolla vs. precio por kg).
    # Compramos uno y lo marcamos para que se vea en la app.
    return Purchase(1, "u.", product.list_price, False)
