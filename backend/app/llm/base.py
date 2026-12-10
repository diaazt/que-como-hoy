"""Interfaz mínima de proveedor de LLM.

El resto del código depende solo de esta interfaz, así se puede cambiar de proveedor
(OpenAI, Anthropic, un modelo local) o usar uno falso en los tests.
"""

from collections.abc import Iterator
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMProvider(Protocol):
    def generate_structured(self, *, system: str, user: str, schema: type[T]) -> T:
        """Devuelve la respuesta del modelo validada contra `schema`."""
        ...


class StreamingLLMProvider(LLMProvider, Protocol):
    def stream_structured(
        self, *, system: str, user: str, schema: type[T]
    ) -> Iterator[dict[str, Any] | T]:
        """Va devolviendo el JSON a medio escribir (dicts) y al final el objeto validado."""
        ...


class Embedder(Protocol):
    dimensions: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Un vector por texto, en el mismo orden."""
        ...
