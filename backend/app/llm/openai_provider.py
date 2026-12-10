from collections.abc import Iterator
from typing import Any, TypeVar

import jiter
from openai import OpenAI
from pydantic import BaseModel

from app.llm import budget
from app.llm.errors import BudgetExceeded, LLMError

__all__ = ["BudgetExceeded", "LLMError", "OpenAIEmbedder", "OpenAIProvider"]

T = TypeVar("T", bound=BaseModel)


class OpenAIProvider:
    def __init__(
        self,
        api_key: str,
        model: str,
        client: OpenAI | None = None,
        reasoning_effort: str | None = None,
        budget: bool = False,
    ):
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.client = client or OpenAI(api_key=api_key)
        # Con budget, cada llamada cuenta para el tope diario (solo la API lo prende).
        self.budget = budget

    def _charge(self) -> None:
        if self.budget:
            budget.charge("texto")

    def generate_structured(self, *, system: str, user: str, schema: type[T]) -> T:
        self._charge()
        response = self.client.responses.parse(
            model=self.model,
            input=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            text_format=schema,
            **({"reasoning": {"effort": self.reasoning_effort}} if self.reasoning_effort else {}),
        )
        if getattr(response, "status", None) == "incomplete":
            raise LLMError("La respuesta del modelo quedó incompleta")
        parsed = response.output_parsed
        if parsed is None:
            raise LLMError("El modelo no devolvió una respuesta válida (posible rechazo)")
        return parsed

    def stream_structured(
        self, *, system: str, user: str, schema: type[T]
    ) -> Iterator[dict[str, Any] | T]:
        """Igual que generate_structured, pero va devolviendo el JSON parcial.

        Así la app puede mostrar el título y los ingredientes mientras el modelo
        todavía escribe los pasos.
        """
        self._charge()
        text = ""
        with self.client.responses.stream(
            model=self.model,
            input=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            text_format=schema,
            **({"reasoning": {"effort": self.reasoning_effort}} if self.reasoning_effort else {}),
        ) as stream:
            for event in stream:
                if event.type != "response.output_text.delta":
                    continue
                text += event.delta
                try:
                    partial = jiter.from_json(text.encode(), partial_mode="trailing-strings")
                except ValueError:
                    continue
                if isinstance(partial, dict):
                    yield partial
            response = stream.get_final_response()
        if getattr(response, "status", None) == "incomplete":
            raise LLMError("La respuesta del modelo quedó incompleta")
        parsed = response.output_parsed
        if parsed is None:
            raise LLMError("El modelo no devolvió una respuesta válida (posible rechazo)")
        yield parsed


class OpenAIEmbedder:
    """Embeddings de OpenAI. 1536 dimensiones, igual que la columna products.embedding."""

    dimensions = 1536

    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-3-small",
        client: OpenAI | None = None,
        batch_size: int = 512,
        budget: bool = False,
    ):
        self.model = model
        self.batch_size = batch_size
        self.client = client or OpenAI(api_key=api_key)
        self.budget = budget

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            if self.budget:
                budget.charge("embeddings")
            resp = self.client.embeddings.create(
                model=self.model, input=batch, dimensions=self.dimensions
            )
            vectors.extend(item.embedding for item in sorted(resp.data, key=lambda d: d.index))
        return vectors
