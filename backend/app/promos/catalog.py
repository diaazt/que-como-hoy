"""Carga las promos curadas de `data/*.json`."""

from datetime import date
from functools import lru_cache
from pathlib import Path

from app.promos.models import WEEKDAYS, Promo, PromoFile

DATA_DIR = Path(__file__).parent / "data"


@lru_cache
def load_files(data_dir: Path = DATA_DIR) -> tuple[PromoFile, ...]:
    files = sorted(data_dir.glob("*.json"))
    return tuple(PromoFile.model_validate_json(f.read_text(encoding="utf-8")) for f in files)


def promos_for(chain: str, day: date, files: tuple[PromoFile, ...] | None = None) -> list[Promo]:
    """Promos de la cadena que valen en esa fecha (día de la semana y vigencia)."""
    weekday = WEEKDAYS[day.weekday()]
    out = []
    for f in files if files is not None else load_files():
        if f.chain != chain:
            continue
        for p in f.promos:
            if weekday not in p.days:
                continue
            if p.valid_from and day < p.valid_from:
                continue
            if p.valid_to and day > p.valid_to:
                continue
            out.append(p)
    return out


def last_verified(chain: str, files: tuple[PromoFile, ...] | None = None) -> date | None:
    dates = [
        f.verified_at for f in (files if files is not None else load_files()) if f.chain == chain
    ]
    return max(dates) if dates else None
