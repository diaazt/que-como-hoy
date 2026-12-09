"""Cuánto hay que comprar de un producto para cubrir lo que pide la receta."""

import math
from dataclasses import dataclass

from app.matching.retrieve import Candidate
from app.matching.text import size_from_description


@dataclass(frozen=True)
class Purchase:
    quantity: float  # paquetes, o kilos si se vende por peso
    unit_label: str  # "u." o "kg"
    cost: float
    covers_recipe: bool  # False si no se pudo comparar unidades


def plan_purchase(
    required: float,
    required_unit: str,
    product: Candidate,
    sold_by_weight: bool = False,
    grams: float | None = None,
) -> Purchase:
    """Cuánto comprar.

    `sold_by_weight` es lo que estimó el LLM; solo vale si el envase informado es de 1 kg.
    `grams` es el peso estimado del ingrediente: permite pasar "2 cebollas" a gramos
    cuando el producto se vende por peso.
    """
    if (
        required_unit == "unidad"
        and grams
        and (product.size_unit == "g" or size_from_description(product.description))
    ):
        required, required_unit = grams, "g"
    by_weight = product.sold_by_weight or (
        sold_by_weight and product.size == 1000 and product.size_unit == "g"
    )
    if by_weight and required_unit == "g":
        # Se pide al peso; redondeamos hacia arriba a 50 g como en el mostrador.
        kilos = math.ceil(required / 50) * 50 / 1000
        return Purchase(kilos, "kg", round(kilos * product.list_price, 2), True)

    size, size_unit = product.size, product.size_unit
    if size_unit != required_unit:
        # Muchas cadenas informan "1 unidad" y el tamaño real está en la descripción.
        parsed = size_from_description(product.description)
        if parsed:
            size, size_unit = parsed
    if size and size_unit == required_unit:
        packages = max(1, math.ceil(required / size - 1e-9))
        return Purchase(packages, "u.", round(packages * product.list_price, 2), True)

    # Unidades que no se pueden comparar (ej. "2 unidades" de cebolla vs. precio por kg).
    # Compramos uno y lo marcamos para que se vea en la app.
    return Purchase(1, "u.", product.list_price, False)
