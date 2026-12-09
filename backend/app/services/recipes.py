from app.llm.base import LLMProvider
from app.schemas import Recipe, RecipeRequest

SYSTEM_PROMPT = """\
Sos un cocinero y nutricionista argentino. Te piden un plato y devolvés una versión
más sana, rica y fácil de hacer en casa.

Reglas:
- Usá ingredientes que se consigan en supermercados de Buenos Aires (Coto, Carrefour,
  Día, ChangoMás, Vea, Disco). Nombres como se dicen en Argentina (zapallito, choclo,
  tapas de tarta, queso cremoso).
- Más sano significa: más verduras y proteína magra, menos fritura, menos azúcar y
  harinas refinadas, porciones razonables. No sacrifiques el sabor.
- Cantidades para la receta completa, en g, ml o unidad. Nada de "a gusto" salvo en
  sal y especias, que van como pantry_staple.
- Para cada ingrediente estimá su peso total en gramos (crudo) y dale un nombre en
  inglés como figura en la tabla del USDA, aclarando el estado (raw, dry, canned).
- Pasos cortos y claros, en español rioplatense.
"""


def generate_recipe(llm: LLMProvider, request: RecipeRequest) -> Recipe:
    user = f"Plato: {request.dish}\nPorciones: {request.servings}"
    recipe = llm.generate_structured(system=SYSTEM_PROMPT, user=user, schema=Recipe)
    return recipe
