"""Esquemas compartidos entre la API y el modelo de lenguaje.

Los modelos que se usan como salida estructurada del LLM tienen todos sus campos
obligatorios (sin valores por defecto), porque así lo exige el modo estricto.
"""

from enum import StrEnum
from typing import Annotated

from pydantic import AliasChoices, BaseModel, Field, field_validator

# Límites para lo que manda la app. Cada ingrediente de una receta dispara búsquedas,
# embeddings y llamadas al modelo, así que una receta inflada a mano saldría cara.
DISH_MAX = 120
MAX_INGREDIENTS = 40
MAX_STEPS = 40
MAX_TEXT = 300
MAX_STEP_TEXT = 1000


class Unit(StrEnum):
    g = "g"
    ml = "ml"
    unidad = "unidad"


class Ingredient(BaseModel):
    name: str = Field(description="Nombre del ingrediente como se lo busca en un súper argentino")
    quantity: float = Field(
        description="Cantidad que se usa en la receta completa (para todas las personas, o el "
        "molde entero)"
    )
    unit: Unit
    buy_quantity: float = Field(
        description="Cuánto hay que comprar en el súper, en la misma unidad que quantity: "
        "unidades enteras (1 morrón aunque se use 1/4) y en g o ml lo mínimo que se vende "
        "(ej. pechuga 500 g, queso 200 g). Nunca menos que quantity."
    )
    search_query: str = Field(
        description="Texto corto para buscarlo en el catálogo, por ejemplo 'pechuga de pollo'"
    )
    pantry_staple: bool = Field(
        description="True si es algo que casi todos tienen en casa (sal, aceite, especias)"
    )
    grams: float = Field(
        description="Peso aproximado en gramos de la cantidad total, crudo (ej. 2 huevos = 100)"
    )
    name_en: str = Field(
        description="Nombre en inglés para buscar en la tabla nutricional del USDA, "
        "con su estilo (ej. 'chicken, broilers or fryers, breast, meat only, raw')"
    )


class Recipe(BaseModel):
    title: str
    people: int = Field(description="Cuántas personas comen (lo que pidió el usuario)")
    servings: int = Field(
        description="Porciones que rinde lo que se cocina. Igual a people si el plato es por "
        "persona; si es de molde (tarta, tortilla, empanadas) son las del plato entero, aunque "
        "coma uno solo"
    )
    makes: str = Field(
        description="Qué sale de la receta, corto: '1 tarta de 26 cm', '2 bifes de chorizo', "
        "'1 docena de empanadas', '1 olla de guiso'"
    )
    prep_minutes: int
    ingredients: list[Ingredient]
    steps: list[str]
    healthy_changes: list[str] = Field(
        description="Qué se cambió respecto de la versión clásica para que sea más sana"
    )


class RecipeRequest(BaseModel):
    dish: str = Field(min_length=2, max_length=DISH_MAX, examples=["tarta de pollo"])
    people: int = Field(
        default=1,
        ge=1,
        le=12,
        validation_alias=AliasChoices("people", "servings"),
        description="Cuántas personas comen (las versiones viejas de la app mandan servings)",
    )


# Obelisco, como punto por defecto si la app no manda ubicación.
DEFAULT_LAT, DEFAULT_LON = -34.6037, -58.3816


def check_recipe_size(recipe: Recipe) -> Recipe:
    """Rechaza recetas que no puede haber escrito el modelo (listas o textos enormes).

    Recipe también es el esquema de salida del LLM en modo estricto, por eso los límites
    van acá y no como Field(max_length=...).
    """
    if len(recipe.ingredients) > MAX_INGREDIENTS:
        raise ValueError(f"La receta tiene más de {MAX_INGREDIENTS} ingredientes")
    if len(recipe.steps) > MAX_STEPS or len(recipe.healthy_changes) > MAX_STEPS:
        raise ValueError(f"La receta tiene más de {MAX_STEPS} pasos")
    texts = [recipe.title, recipe.makes]
    for i in recipe.ingredients:
        texts += [i.name, i.search_query, i.name_en]
    if any(len(t) > MAX_TEXT for t in texts):
        raise ValueError("Hay un texto demasiado largo en la receta")
    if any(len(t) > MAX_STEP_TEXT for t in [*recipe.steps, *recipe.healthy_changes]):
        raise ValueError("Hay un paso demasiado largo en la receta")
    if not 1 <= recipe.people <= 50 or not 1 <= recipe.servings <= 100:
        raise ValueError("Cantidad de personas fuera de rango")
    for i in recipe.ingredients:
        if not (0 <= i.quantity <= 100_000 and 0 <= i.buy_quantity <= 100_000):
            raise ValueError("Cantidad fuera de rango")
        if not 0 <= i.grams <= 100_000:
            raise ValueError("Peso fuera de rango")
    return recipe


class ShoppingRequest(BaseModel):
    recipe: Recipe
    chains: list[Annotated[str, Field(max_length=40)]] | None = Field(
        default=None, max_length=20, description="Slugs de cadenas; por defecto todas"
    )

    _recipe_size = field_validator("recipe")(check_recipe_size)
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
    lat: float | None = None
    lon: float | None = None
    online: bool = Field(
        default=False, description="Precio del sitio web de la cadena (solo uso personal)"
    )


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
    other_store: StoreInfo | None = Field(
        default=None,
        description=(
            "Si la sucursal elegida no lo tiene: otra sucursal de la cadena (o su tienda online)"
            " que sí"
        ),
    )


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


class Macros(BaseModel):
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float


class NutritionItem(BaseModel):
    ingredient: str
    grams: float
    food: str = Field(description="Alimento de la tabla del USDA usado para el cálculo")
    fdc_id: int
    macros: Macros


class NutritionRequest(BaseModel):
    recipe: Recipe

    _recipe_size = field_validator("recipe")(check_recipe_size)


class NutritionResponse(BaseModel):
    per_serving: Macros
    total: Macros
    items: list[NutritionItem]
    unmatched: list[str] = Field(description="Ingredientes que no se pudieron calcular")
    source: str
