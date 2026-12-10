"""Lo que el modelo ya dijo de cada producto, guardado para siempre.

Que "PECHUGA DE POLLO S/PIEL X KG" sirve para "pechuga de pollo" (y que tiene salud 5) no
cambia con el precio, el día ni la sucursal: el mismo código de producto se vende en
todas las cadenas. Se guarda por (ingrediente, producto), tanto lo que sirve como lo que
no, y al modelo solo se le pregunta por los productos que nunca vio para ese ingrediente.
Después de unas cuantas búsquedas, la mayoría de las listas salen sin ninguna consulta.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

import psycopg

from app.services.recipes import dish_key

log = logging.getLogger(__name__)

# Cambiar si cambia el prompt de app/matching/select.py, así se vuelve a evaluar.
MEMORY_VERSION = 1


@dataclass(frozen=True)
class Verdict:
    ok: bool
    health_score: int
    sold_by_weight: bool


def ingredient_key(name: str) -> str:
    return dish_key(name)


class MatchMemory:
    """Lectura y escritura de veredictos. Si la base falla, se sigue sin memoria."""

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn
        self.lock = threading.Lock()
        self._ready = False

    def _ensure(self) -> None:
        if self._ready:
            return
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS match_memory (
                ingredient_key text NOT NULL,
                product_id     text NOT NULL,
                version        integer NOT NULL,
                ok             boolean NOT NULL,
                health_score   smallint NOT NULL,
                sold_by_weight boolean NOT NULL,
                created_at     timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (ingredient_key, product_id, version)
            )
            """
        )
        self.conn.commit()
        self._ready = True

    def lookup(self, pairs: set[tuple[str, str]]) -> dict[tuple[str, str], Verdict]:
        if not pairs:
            return {}
        keys = sorted({k for k, _ in pairs})
        ids = sorted({p for _, p in pairs})
        with self.lock:
            try:
                self._ensure()
                rows = self.conn.execute(
                    """
                    SELECT ingredient_key, product_id, ok, health_score, sold_by_weight
                    FROM match_memory
                    WHERE version = %s AND ingredient_key = ANY(%s) AND product_id = ANY(%s)
                    """,
                    (MEMORY_VERSION, keys, ids),
                ).fetchall()
            except psycopg.Error:
                log.warning("No se pudo leer la memoria de productos", exc_info=True)
                self.conn.rollback()
                return {}
        return {(r[0], r[1]): Verdict(r[2], r[3], r[4]) for r in rows if (r[0], r[1]) in pairs}

    def save(self, verdicts: dict[tuple[str, str], Verdict]) -> None:
        if not verdicts:
            return
        with self.lock:
            try:
                self._ensure()
                with self.conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO match_memory (ingredient_key, product_id, version, ok,
                                                  health_score, sold_by_weight)
                        VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING
                        """,
                        [
                            (k, p, MEMORY_VERSION, v.ok, v.health_score, v.sold_by_weight)
                            for (k, p), v in verdicts.items()
                        ],
                    )
                self.conn.commit()
            except psycopg.Error:
                log.warning("No se pudo guardar la memoria de productos", exc_info=True)
                self.conn.rollback()
