"""Verduras, frutas y otros que se compran y se usan por pieza.

Pesos de una pieza mediana, en gramos, de "Medidas, equivalencias y porciones de
alimentos" (Facultad de Medicina, UBA, sobre López y Suárez 2005 y Vázquez y Witriw
1997). Los que no están en esa tabla (morrón, berenjena, choclo, palta) son pesos de una
pieza mediana de verdulería.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Piece:
    grams: float  # peso de una pieza mediana
    step: float  # la fracción más chica que tiene sentido usar (1 = siempre entera)


PIECES: dict[str, Piece] = {
    "papa": Piece(200, 1),
    "batata": Piece(250, 1),
    "zanahoria": Piece(100, 1),
    "zapallito": Piece(180, 1),
    "zucchini": Piece(250, 1),
    "cebolla": Piece(150, 1),
    "cebolla morada": Piece(150, 1),
    "cebolla de verdeo": Piece(40, 1),
    "puerro": Piece(150, 1),
    "tomate": Piece(150, 1),
    "berenjena": Piece(250, 1),
    "choclo": Piece(250, 1),
    "huevo": Piece(50, 1),
    "morron": Piece(200, 0.5),
    "pimiento": Piece(200, 0.5),
    "limon": Piece(100, 0.5),
    "palta": Piece(200, 0.5),
    "lechuga": Piece(300, 0.5),
    "repollo": Piece(1000, 0.25),
    "calabaza": Piece(1200, 0.25),
    "zapallo": Piece(1500, 0.25),
    "brocoli": Piece(400, 0.5),
    "coliflor": Piece(800, 0.25),
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9ñ ]+", " ", text).strip()


def _singular(word: str) -> str:
    if word.endswith("es") and word[:-2] in {"morron", "limon"}:
        return word[:-2]
    return word[:-1] if word.endswith("s") else word


def find_piece(name: str) -> tuple[str, Piece] | None:
    """La pieza que nombra el ingrediente ('2 zanahorias ralladas' -> zanahoria).

    Se elige la coincidencia más larga, así 'cebolla de verdeo' no cuenta como cebolla.
    No cuenta lo que es un derivado envasado (puré de tomate, papas fritas congeladas).
    """
    words = [_singular(w) for w in normalize(name).split()]
    if not words or words[0] in {"pure", "salsa", "jugo", "caldo", "pulpa", "extracto"}:
        return None
    text = " ".join(words)
    best = None
    for key in PIECES:
        if re.search(rf"\b{key}\b", text) and (best is None or len(key) > len(best)):
            best = key
    return (best, PIECES[best]) if best else None
