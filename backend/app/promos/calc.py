"""Aplica las promos sobre una lista de compras.

Supuestos (se muestran en la app como "ahorro estimado"):
- Se usa una sola promo por compra: muchas no se acumulan y así nunca se exagera el ahorro.
- El tope se toma entero, como si fuera la primera compra del período.
- Los rubros excluidos (carnicería, verdulería, etc.) no suman al monto con descuento.
"""

from dataclasses import dataclass
from datetime import date

from app.promos.catalog import promos_for
from app.promos.categories import classify
from app.promos.models import Category, Channel, Promo, PromoFile


@dataclass(frozen=True)
class Line:
    name: str
    cost: float
    category: Category | None


@dataclass(frozen=True)
class Saving:
    promo: Promo
    eligible_total: float
    saving: float
    capped: bool


def to_lines(items: list[tuple[str, float]]) -> list[Line]:
    return [Line(name, cost, classify(name)) for name, cost in items]


def evaluate(promo: Promo, lines: list[Line]) -> Saving | None:
    total = sum(line.cost for line in lines)
    if promo.min_purchase and total < promo.min_purchase:
        return None
    excluded = set(promo.excludes)
    eligible = sum(line.cost for line in lines if line.category not in excluded)
    raw = eligible * promo.discount_pct / 100
    saving = min(raw, promo.cap_amount) if promo.cap_amount is not None else raw
    if saving <= 0:
        return None
    return Saving(promo, round(eligible, 2), round(saving, 2), capped=saving < raw)


def _channel_ok(promo: Promo, channel: Channel) -> bool:
    return promo.channel == Channel.ambos or promo.channel == channel


def savings_for(
    chain: str,
    day: date,
    lines: list[Line],
    channel: Channel = Channel.tienda,
    files: tuple[PromoFile, ...] | None = None,
) -> list[Saving]:
    """Todas las promos que aplican ese día, de mayor a menor ahorro."""
    out = []
    for promo in promos_for(chain, day, files):
        if not _channel_ok(promo, channel):
            continue
        s = evaluate(promo, lines)
        if s:
            out.append(s)
    return sorted(out, key=lambda s: -s.saving)


def best(savings: list[Saving], entities: set[str], include_conditional: bool) -> Saving | None:
    """La mejor promo para alguien que tiene esos bancos o billeteras."""
    usable = entities | {"todos"}
    for s in savings:
        if s.promo.entity not in usable:
            continue
        if s.promo.requires and not include_conditional:
            continue
        return s
    return None
