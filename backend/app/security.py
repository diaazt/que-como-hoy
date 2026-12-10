"""Protecciones básicas de la API: clave de la app y límite de pedidos por IP.

La API gasta créditos de OpenAI (recetas, fotos, matching). Sin estas protecciones,
cualquiera que llegue al puerto 8000 (otro equipo en la misma Wi-Fi, o internet si algún
día se publica) puede generar recetas e imágenes con tu cuenta.

- APP_API_KEY: si está configurada, cada pedido tiene que mandarla en el header
  X-App-Key (o, para las fotos que carga el componente Image, en ?key=). La clave viaja
  dentro de la app, así que no es un secreto fuerte: frena a quien escanea la red o
  encuentra la URL, no a quien desarma la app. Cuando haya cuentas, se reemplaza por login.
- Límite por IP: una ventana de 60 s por grupo de endpoints, en memoria (alcanza para un
  solo proceso de uvicorn).
"""

import hmac
import logging
import threading
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import Header, HTTPException, Query, Request

from app.config import get_settings

log = logging.getLogger(__name__)


def require_app_key(
    x_app_key: Annotated[str | None, Header()] = None,
    key: Annotated[str | None, Query(max_length=200)] = None,
) -> None:
    expected = get_settings().app_api_key
    if not expected:
        return
    given = x_app_key or key or ""
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Falta la clave de la app")


class RateLimiter:
    """Ventana deslizante por (grupo, IP)."""

    def __init__(self) -> None:
        self._hits: defaultdict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, group: str, client: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[(group, client)]
            while hits and now - hits[0] > window:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            # Que el diccionario no crezca sin límite con IPs que ya no vuelven.
            if len(self._hits) > 10_000:
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > window]:
                    del self._hits[k]
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def rate_limit(group: str):
    """Dependencia de FastAPI: corta con 429 si la IP se pasa del límite del grupo."""

    def dependency(request: Request) -> None:
        limit = get_settings().rate_limits.get(group)
        if not limit:
            return
        client = request.client.host if request.client else "?"
        if not limiter.check(group, client, limit):
            raise HTTPException(
                status_code=429,
                detail="Demasiados pedidos seguidos. Probá de nuevo en un minuto.",
            )

    return dependency


def warn_if_open() -> None:
    if not get_settings().app_api_key:
        log.warning(
            "APP_API_KEY no está configurada: cualquiera que llegue a este puerto puede usar "
            "la API (y tus créditos de OpenAI)."
        )
