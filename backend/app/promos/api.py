"""Endpoints de promos bancarias.

La app manda las listas que ya armó `/shopping-list` (nombre y costo de cada producto por
cadena) y los bancos y billeteras del usuario. Así este módulo no depende del armado de la
lista y se puede llamar de nuevo cuando el usuario cambia sus medios de pago, sin volver a
buscar productos.
"""

from datetime import date, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.promos.calc import Saving, best, installments_for, savings_for, to_lines
from app.promos.catalog import last_verified, load_files
from app.promos.entities import ENTITIES, ENTITY_BY_SLUG
from app.promos.models import WEEKDAYS, CapPeriod, Category, Channel, Day, Entity, Promo

router = APIRouter(prefix="/promos", tags=["promos"])

AR_TZ = ZoneInfo("America/Argentina/Buenos_Aires")

DISCLAIMER = (
    "Ahorro estimado. Los topes son por persona y se pueden haber usado en otra compra. "
    "Verificá la promo en la app de tu banco antes de pagar."
)


class PromoItem(BaseModel):
    name: str = Field(
        max_length=400, description="Producto o ingrediente, para saber si es carne, verdura, etc."
    )
    cost: float = Field(ge=0, le=100_000_000)


class ChainList(BaseModel):
    chain: str = Field(max_length=40)
    items: list[PromoItem] = Field(max_length=100)


class PromoRequest(BaseModel):
    lists: list[ChainList] = Field(max_length=20)
    entities: list[Annotated[str, Field(max_length=40)]] = Field(
        default_factory=list, max_length=60, description="Bancos y billeteras que tenés"
    )
    include_conditional: bool = Field(
        default=False,
        description="Incluir promos con condiciones (Plan Sueldo, segmentos, etc.)",
    )
    channel: Channel = Channel.tienda
    start: date | None = Field(default=None, description="Primer día; por defecto hoy")
    days: int = Field(default=7, ge=1, le=14)


class PromoSaving(BaseModel):
    promo_id: str
    entity: str
    entity_name: str
    payment: str
    discount_pct: float
    saving: float
    total_with_promo: float
    eligible_total: float
    cap_amount: float | None
    cap_period: CapPeriod | None
    capped: bool
    requires: str | None
    excludes: list[Category]
    applies_to: list[str] = Field(description="Vacío = toda la compra")
    installments: int | None
    instant: bool
    notes: str | None
    source_url: str


class InstallmentOption(BaseModel):
    promo_id: str
    entity: str
    entity_name: str
    mine: bool = Field(description="True si es de un banco o billetera que marcaste")
    installments: int
    discount_pct: float = Field(description="Descuento que viene junto con las cuotas, si hay")
    payment: str
    min_purchase: float | None
    requires: str | None
    applies_to: list[str]
    notes: str | None


class ChainDay(BaseModel):
    chain: str
    total: float
    best: PromoSaving | None = Field(description="La mejor promo con tus medios de pago")
    missed: PromoSaving | None = Field(
        description="Una promo mejor con un banco o billetera que no marcaste"
    )
    installments: list[InstallmentOption] = Field(
        description="Cuotas sin interés para esta compra: primero las tuyas, después las demás"
    )


class DayResult(BaseModel):
    date: date
    weekday: Day
    chains: list[ChainDay]
    cheapest_chain: str | None
    cheapest_total: float | None


class PromoResponse(BaseModel):
    days: list[DayResult]
    verified_at: dict[str, date | None]
    disclaimer: str


class EntityOut(Entity):
    promo_count: int


def _saving_out(s: Saving, total: float) -> PromoSaving:
    p = s.promo
    entity = ENTITY_BY_SLUG.get(p.entity)
    return PromoSaving(
        promo_id=p.id,
        entity=p.entity,
        entity_name=entity.name if entity else p.entity,
        payment=p.payment,
        discount_pct=p.discount_pct,
        saving=s.saving,
        total_with_promo=round(total - s.saving, 2),
        eligible_total=s.eligible_total,
        cap_amount=p.cap_amount,
        cap_period=p.cap_period,
        capped=s.capped,
        requires=p.requires,
        excludes=p.excludes,
        applies_to=p.applies_to,
        installments=p.installments,
        instant=p.instant,
        notes=p.notes,
        source_url=p.source_url,
    )


def _installment_out(p: Promo, entities: set[str]) -> InstallmentOption:
    entity = ENTITY_BY_SLUG.get(p.entity)
    return InstallmentOption(
        promo_id=p.id,
        entity=p.entity,
        entity_name=entity.name if entity else p.entity,
        mine=p.entity in entities or p.entity == "todos",
        installments=p.installments or 0,
        discount_pct=p.discount_pct,
        payment=p.payment,
        min_purchase=p.min_purchase,
        requires=p.requires,
        applies_to=p.applies_to,
        notes=p.notes,
    )


def compute(request: PromoRequest, today: date | None = None, files=None) -> PromoResponse:
    files = files if files is not None else load_files()
    start = request.start or today or datetime.now(AR_TZ).date()
    entities = set(request.entities)
    lines = {cl.chain: to_lines([(i.name, i.cost) for i in cl.items]) for cl in request.lists}
    totals = {chain: round(sum(li.cost for li in ls), 2) for chain, ls in lines.items()}

    days = []
    for offset in range(request.days):
        day = start + timedelta(days=offset)
        chains = []
        for chain, chain_lines in lines.items():
            total = totals[chain]
            all_savings = savings_for(chain, day, chain_lines, request.channel, files)
            mine = best(all_savings, entities, request.include_conditional)
            # Lo mejor que podrías tener con otro medio de pago, sin condiciones especiales.
            others = best(
                [s for s in all_savings if s.promo.entity not in entities],
                {s.promo.entity for s in all_savings},
                include_conditional=False,
            )
            missed = others if others and (not mine or others.saving > mine.saving) else None
            cuotas = [
                _installment_out(p, entities)
                for p in installments_for(chain, day, chain_lines, request.channel, files)
            ]
            cuotas.sort(key=lambda o: (not o.mine, -o.installments))
            chains.append(
                ChainDay(
                    chain=chain,
                    total=total,
                    best=_saving_out(mine, total) if mine else None,
                    missed=_saving_out(missed, total) if missed else None,
                    installments=cuotas,
                )
            )
        priced = [(c.best.total_with_promo if c.best else c.total, c.chain) for c in chains]
        cheapest = min(priced) if priced else None
        days.append(
            DayResult(
                date=day,
                weekday=WEEKDAYS[day.weekday()],
                chains=chains,
                cheapest_chain=cheapest[1] if cheapest else None,
                cheapest_total=cheapest[0] if cheapest else None,
            )
        )
    return PromoResponse(
        days=days,
        verified_at={chain: last_verified(chain, files) for chain in lines},
        disclaimer=DISCLAIMER,
    )


@router.get("/entities", response_model=list[EntityOut])
def list_entities() -> list[EntityOut]:
    counts: dict[str, int] = {}
    for f in load_files():
        for p in f.promos:
            counts[p.entity] = counts.get(p.entity, 0) + 1
    return [
        EntityOut(**e.model_dump(), promo_count=counts.get(e.slug, 0))
        for e in ENTITIES
        if e.slug != "todos"
    ]


@router.post("/apply", response_model=PromoResponse)
def apply_promos(request: PromoRequest) -> PromoResponse:
    return compute(request)
