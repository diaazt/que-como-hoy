"""Modelo de una promo bancaria.

`Promo` también se usa como salida estructurada del LLM al extraer promos de una página,
por eso todos sus campos son obligatorios (los opcionales son `X | None`).
"""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


class Day(StrEnum):
    lunes = "lunes"
    martes = "martes"
    miercoles = "miercoles"
    jueves = "jueves"
    viernes = "viernes"
    sabado = "sabado"
    domingo = "domingo"


WEEKDAYS: tuple[Day, ...] = tuple(Day)  # índice = date.weekday()


class Channel(StrEnum):
    tienda = "tienda"
    online = "online"
    ambos = "ambos"


class CapPeriod(StrEnum):
    compra = "compra"
    dia = "dia"
    semana = "semana"
    mes = "mes"


class Category(StrEnum):
    """Rubros que las promos suelen excluir y que aparecen en recetas."""

    carniceria = "carniceria"  # carne vacuna, cerdo, pollo, achuras, embutidos
    frutas_verduras = "frutas_verduras"
    huevos = "huevos"
    fiambreria = "fiambreria"


class Promo(BaseModel):
    id: str = Field(description="Identificador corto y único, ej. 'coto-galicia-mie-25'")
    chain: str = Field(description="Slug de la cadena: carrefour, dia, coto, changomas, vea, disco")
    entity: str = Field(
        description="Slug del banco, billetera o programa, ej. galicia, nacion, mercadopago, modo"
    )
    payment: str = Field(
        description="Cómo hay que pagar, en castellano simple. "
        "Ej. 'Crédito Visa o Mastercard, en un pago' o 'QR de MODO desde la app del banco'"
    )
    days: list[Day] = Field(description="Días de la semana en que vale")
    discount_pct: float = Field(
        ge=0, le=100, description="Porcentaje de descuento o reintegro; 0 si solo da cuotas"
    )
    installments: int | None = Field(
        description="Cantidad de cuotas sin interés que ofrece; null si no ofrece cuotas"
    )
    applies_to: list[str] = Field(
        description="Si vale solo en algunos productos, palabras clave en singular para "
        "reconocerlos en la lista (ej. 'galletita', 'cerveza', 'lenteja'). Vacío = toda la compra"
    )
    cap_amount: float | None = Field(description="Tope de reintegro en pesos; null si no tiene")
    cap_period: CapPeriod | None = Field(description="A qué período aplica el tope")
    min_purchase: float | None = Field(description="Compra mínima en pesos; null si no hay")
    channel: Channel
    requires: str | None = Field(
        description="Condición especial del cliente, si la hay: 'Plan Sueldo', 'Jubilados', "
        "'Plan Épico de Naranja X', 'Comunidad Coto'. null si es para cualquier cliente"
    )
    excludes: list[Category] = Field(description="Rubros de comida que la promo excluye")
    instant: bool = Field(description="True si se descuenta en caja; False si es reintegro")
    valid_from: date | None
    valid_to: date | None
    source_url: str = Field(description="Página oficial de donde sale la promo")
    notes: str | None = Field(description="Otra letra chica relevante, corta")


class Entity(BaseModel):
    slug: str
    name: str
    kind: str = Field(description="banco, billetera o programa")


class PromoFile(BaseModel):
    """Un archivo de `data/`: las promos de una cadena para un período."""

    chain: str
    verified_at: date = Field(description="Cuándo se revisaron contra la fuente oficial")
    source_url: str
    promos: list[Promo]
