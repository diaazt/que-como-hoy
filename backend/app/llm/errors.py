class LLMError(RuntimeError):
    pass


class BudgetExceeded(LLMError):
    """Se llegó al tope diario de llamadas a OpenAI (ver app/llm/budget.py)."""
