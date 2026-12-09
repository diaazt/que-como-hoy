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
