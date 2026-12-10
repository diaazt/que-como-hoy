"""Tope diario de llamadas a OpenAI desde la API.

Cada llamada que cuesta plata (texto, embeddings, fotos) suma 1 en `openai_usage` del día.
Si se pasa del tope de config.daily_openai_limits, se corta con BudgetExceeded y la app
muestra el aviso en lugar de seguir gastando. Lo que ya está guardado (recetas, productos
elegidos, fotos) sigue funcionando: solo se frena lo nuevo.

Los scripts de carga y los evals no pasan por acá: se corren a mano y a propósito.
"""

from __future__ import annotations

import logging
import threading
from datetime import date

import psycopg

from app.config import get_settings
from app.llm.errors import BudgetExceeded

log = logging.getLogger(__name__)

__all__ = ["BudgetExceeded", "charge"]


# Si la base no responde, se cuenta en memoria (se reinicia con el servidor).
_memory: dict[tuple[date, str], int] = {}
_lock = threading.Lock()


def _count_in_db(kind: str) -> int:
    from app.db import connect

    with connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS openai_usage (
                day   date NOT NULL,
                kind  text NOT NULL,
                calls integer NOT NULL,
                PRIMARY KEY (day, kind)
            )
            """
        )
        row = conn.execute(
            """
            INSERT INTO openai_usage (day, kind, calls) VALUES (current_date, %s, 1)
            ON CONFLICT (day, kind) DO UPDATE SET calls = openai_usage.calls + 1
            RETURNING calls
            """,
            (kind,),
        ).fetchone()
        conn.commit()
        return row[0]


def charge(kind: str) -> None:
    """Anota una llamada de tipo `kind` ("texto", "embeddings", "fotos") o corta si no hay más.

    Un tope de 0 (o un tipo sin tope) no limita.
    """
    limit = get_settings().daily_openai_limits.get(kind, 0)
    if limit <= 0:
        return
    try:
        calls = _count_in_db(kind)
    except psycopg.Error:
        log.warning("No se pudo anotar el gasto en la base; cuento en memoria", exc_info=True)
        with _lock:
            key = (date.today(), kind)
            _memory[key] = _memory.get(key, 0) + 1
            calls = _memory[key]
    if calls > limit:
        raise BudgetExceeded(
            f"Llegamos al tope diario de OpenAI ({limit} consultas de {kind}). "
            "Lo que ya está guardado sigue andando; lo nuevo vuelve mañana."
        )
