"""Esquemas compartidos entre la API y el modelo de lenguaje.

Los modelos que se usan como salida estructurada del LLM tienen todos sus campos
obligatorios (sin valores por defecto), porque así lo exige el modo estricto.
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class Unit(StrEnum):
    g = "g"
    ml = "ml"
    unidad = "unidad"


class Ingredient(BaseModel):
    name: str = Field(description="Nombre del ingrediente como se lo busca en un súper argentino")
    quantity: float = Field(description="Cantidad total para la receta completa")
    unit: Unit
    search_query: str = Field(
        description="Texto corto para buscarlo en el catálogo, por ejemplo 'pechuga de pollo'"
    )
    pantry_staple: bool = Field(
        description="True si es algo que casi todos tienen en casa (sal, aceite, especias)"
    )


class Recipe(BaseModel):
    title: str
    servings: int
    prep_minutes: int
    ingredients: list[Ingredient]
    steps: list[str]
    healthy_changes: list[str] = Field(
        description="Qué se cambió respecto de la versión clásica para que sea más sana"
    )


class RecipeRequest(BaseModel):
    dish: str = Field(min_length=2, max_length=200, examples=["tarta de pollo"])
    servings: int = Field(default=2, ge=1, le=12)


# Obelisco, como punto por defecto si la app no manda ubicación.
DEFAULT_LAT, DEFAULT_LON = -34.6037, -58.3816


class ShoppingRequest(BaseModel):
    recipe: Recipe
    chains: list[str] | None = Field(
        default=None, description="Slugs de cadenas; por defecto todas"
    )
    lat: float = Field(default=DEFAULT_LAT, ge=-56, le=-21)
    lon: float = Field(default=DEFAULT_LON, ge=-74, le=-53)


class StoreInfo(BaseModel):
    store_id: str
    chain: str
    chain_name: str
    name: str
    address: str
    locality: str
    distance_km: float


class ShoppingItem(BaseModel):
    ingredient: str
    product_id: str
    product: str
    brand: str
    quantity: float
    unit_label: str
    cost: float
    promo_text: str | None
    exact_quantity: bool = Field(
        description="False si no se pudo calcular cuánto comprar y se asumió 1"
    )
    health_score: int = Field(ge=1, le=5, description="5 = sin procesar, 1 = ultraprocesado")
    alternatives: int = Field(description="Cuántos otros productos válidos había")


class ChainShoppingList(BaseModel):
    store: StoreInfo
    items: list[ShoppingItem]
    missing: list[str]
    total: float
    avg_health: float | None


class ShoppingResponse(BaseModel):
    price_date: str
    modes: dict[str, list[ChainShoppingList]] = Field(
        description="Listas por cadena para cada preferencia: cheapest, balanced, healthiest"
    )
