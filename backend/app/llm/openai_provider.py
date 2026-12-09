from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


class OpenAIProvider:
    def __init__(self, api_key: str, model: str, client: OpenAI | None = None):
        self.model = model
        self.client = client or OpenAI(api_key=api_key)

    def generate_structured(self, *, system: str, user: str, schema: type[T]) -> T:
        response = self.client.responses.parse(
            model=self.model,
            input=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            text_format=schema,
        )
        if getattr(response, "status", None) == "incomplete":
            raise LLMError("La respuesta del modelo quedó incompleta")
        parsed = response.output_parsed
        if parsed is None:
            raise LLMError("El modelo no devolvió una respuesta válida (posible rechazo)")
        return parsed
