"""Normalización de descripciones de productos de SEPA.

Las descripciones vienen abreviadas y en mayúsculas ("PECH POLLO S/PIEL X KG").
Antes de buscarlas o calcular embeddings las pasamos a texto más natural.
"""

import re
import unicodedata

_ABBREVIATIONS = {
    "s/": "sin ",
    "c/": "con ",
    "p/": "para ",
    "x": "por",
    "pech": "pechuga",
    "pech.": "pechuga",
    "grs": "gramos",
    "gr": "gramos",
    "grm": "gramos",
    "kg": "kilo",
    "kgm": "kilo",
    "lt": "litro",
    "lts": "litros",
    "cc": "ml",
    "un": "unidades",
    "uni": "unidades",
    "desc": "descremado",
    "desc.": "descremado",
    "entera": "entera",
    "sach": "sachet",
    "bot": "botella",
    "paq": "paquete",
    "cong": "congelado",
    "cong.": "congelado",
    "integ": "integral",
    "s.tacc": "sin tacc",
}

_SLASH_PREFIX = re.compile(r"\b([scp])/", re.IGNORECASE)
_SOLD_BY_WEIGHT = re.compile(r"\b(x|por)\s*(kg|kgm|kilo)\b\.?\s*$|\bxkg\b|\bpor kilo\b", re.I)


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalize_description(description: str, brand: str = "") -> str:
    """'PECH POLLO S/PIEL X KG' -> 'pechuga pollo sin piel por kilo'."""
    text = strip_accents(description).lower()
    text = _SLASH_PREFIX.sub(lambda m: m.group(1) + "/ ", text)
    words = []
    for token in text.split():
        words.append(_ABBREVIATIONS.get(token, token).strip())
    result = " ".join(w for w in words if w)
    brand_norm = strip_accents(brand).lower().strip()
    if brand_norm and brand_norm not in {"sin marca", "generico", "-"} and brand_norm not in result:
        result = f"{result} {brand_norm}"
    return result


def is_sold_by_weight(description: str, size: float | None, size_unit: str | None) -> bool:
    """True si el precio es por kilo (carnicería, verdulería, fiambres al corte)."""
    if size_unit != "g" or size != 1000:
        return False
    return bool(_SOLD_BY_WEIGHT.search(strip_accents(description).lower()))
