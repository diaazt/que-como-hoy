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


# Cómo se llaman algunas cosas en las góndolas argentinas. Se agregan a la búsqueda
# para que "tapas para tarta" encuentre "TAPA P/PASCUALINA".
QUERY_SYNONYMS = {
    "tarta": "pascualina",
    "pechuga": "suprema",
    "carne picada": "picada",
    "ricota": "ricotta",
    "yogur": "yoghurt",
    "choclo": "maiz",
    "porotos": "alubias",
    "manteca": "mantequilla",
    "zapallito": "zucchini",
}


def expand_query(query: str) -> str:
    text = strip_accents(query).lower()
    extra = [syn for word, syn in QUERY_SYNONYMS.items() if word in text and syn not in text]
    return f"{query} {' '.join(extra)}".strip() if extra else query


_SIZE_IN_TEXT = re.compile(
    r"(?:\bx\s*|\b)(\d+(?:[.,]\d+)?)\s*(grs?|grm|g|gramos|kgs?|kgm|kilos?|ml|cc|lts?|ltr|l)\b",
    re.IGNORECASE,
)
_TEXT_UNITS = {
    "g": ("g", 1),
    "gr": ("g", 1),
    "grs": ("g", 1),
    "grm": ("g", 1),
    "gramos": ("g", 1),
    "kg": ("g", 1000),
    "kgs": ("g", 1000),
    "kgm": ("g", 1000),
    "kilo": ("g", 1000),
    "kilos": ("g", 1000),
    "ml": ("ml", 1),
    "cc": ("ml", 1),
    "l": ("ml", 1000),
    "lt": ("ml", 1000),
    "lts": ("ml", 1000),
    "ltr": ("ml", 1000),
}


def size_from_description(description: str) -> tuple[float, str] | None:
    """'QUESO CREMA LIGHT X 290 GRS' -> (290, 'g'). Toma la última medida del texto."""
    matches = _SIZE_IN_TEXT.findall(strip_accents(description).lower())
    if not matches:
        return None
    number, unit = matches[-1]
    base, factor = _TEXT_UNITS[unit.lower()]
    value = float(number.replace(",", ".")) * factor
    return (value, base) if value > 0 else None
