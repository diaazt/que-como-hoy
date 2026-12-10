"""Caché en Postgres de respuestas estructuradas del LLM.

La evaluación de candidatos de una cadena manda siempre el mismo texto si el plato (que ya
sale del caché de recetas), la sucursal y los precios del día son los mismos. En ese caso
la respuesta sale de la base en milisegundos en lugar de esperar ~4 s al modelo. Cuando
cambian los precios cambia el texto, y con él la clave.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from typing import TypeVar

import psycopg
from pydantic import BaseModel

from app.llm.base import LLMProvider

T = TypeVar("T", bound=BaseModel)

log = logging.getLogger(__name__)


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS llm_cache (
            key        text PRIMARY KEY,
            response   jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    conn.commit()


class CachedLLM:
    """Envuelve un LLMProvider: misma pregunta, misma respuesta guardada.

    Si la base falla, se pregunta al modelo igual: el caché nunca rompe la búsqueda.
    """

    def __init__(self, llm: LLMProvider, conn: psycopg.Connection):
        self.llm = llm
        self.conn = conn
        # Las consultas de una cadena van en paralelo y comparten la conexión.
        self.lock = threading.Lock()

    def _key(self, system: str, user: str, schema: type[BaseModel]) -> str:
        model = getattr(self.llm, "model", type(self.llm).__name__)
        effort = getattr(self.llm, "reasoning_effort", None)
        raw = json.dumps([model, effort, schema.__name__, system, user], ensure_ascii=False)
        return hashlib.sha256(raw.encode()).hexdigest()

    def generate_structured(self, *, system: str, user: str, schema: type[T]) -> T:
        key = self._key(system, user, schema)
        with self.lock:
            try:
                _ensure_table(self.conn)
                row = self.conn.execute(
                    "SELECT response FROM llm_cache WHERE key = %s", (key,)
                ).fetchone()
                if row is not None:
                    return schema.model_validate(row[0])
            except (psycopg.Error, ValueError):
                log.warning("No se pudo leer el caché del LLM", exc_info=True)
                self.conn.rollback()
        result = self.llm.generate_structured(system=system, user=user, schema=schema)
        with self.lock:
            try:
                self.conn.execute(
                    "INSERT INTO llm_cache (key, response) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (key, json.dumps(result.model_dump(mode="json"))),
                )
                self.conn.commit()
            except psycopg.Error:
                log.warning("No se pudo guardar en el caché del LLM", exc_info=True)
                self.conn.rollback()
        return result
