# Evals

Hay dos evals, uno por cada lugar donde un error del LLM se nota en la app: las cantidades
de la receta y el producto que se elige en cada súper. Los cambios de prompt, de búsqueda y
de modelo se midieron con ellos.

## Cantidades de las recetas

```bash
cd backend
python -m app.evals.recipes --repeat 2     # solo necesita OPENAI_API_KEY
```

Casos: 32 platos argentinos comunes (`evals/recipe_cases.json`) para 1, 2, 3 o 4 personas,
generados dos veces cada uno. Cada receta se chequea contra:

- cantidades del plato, con mínimos y máximos sacados de `backend/app/cooking/cocina_ar.json`
  (bife de chorizo para 2: 550 g o más; tortilla para 1: entera, con 700 g de papa y 4
  huevos o más; fideos: 90 a 160 g secos por persona);
- reglas generales: piezas enteras (papa, zanahoria, zapallito, cebolla, huevo), gramos
  coherentes con las piezas y comprar nunca menos de lo que se usa.

| versión | recetas sin fallas | chequeos que pasan | tiempo medio |
|---|---:|---:|---:|
| prompt por porción ("1 porción de tarta = 1/4 de tarta") | 4/64 (6 %) | 81 % | 6,7 s |
| personas + referencias + reglas fijas | 61/64 (95 %) | 99,5 % | 6,0 s |

Quedaron tres fallas chicas: un pastel de papas con 700 g de papa en vez de 1 kg y la tarta
de jamón y queso con 3 huevos en vez de 4, porque el modelo los baja para hacerla más sana.
Detalle completo: [`evals/RESULTADOS_RECETAS.md`](../evals/RESULTADOS_RECETAS.md).

## Productos elegidos

```bash
cd backend
python -m app.evals.matching                      # necesita precios cargados y embeddings
python -m app.evals.matching --fallback sucursal  # con la segunda sucursal
```

Casos: 25 ingredientes (`evals/matching_cases.json`) con las palabras que tiene que tener o
no puede tener un producto correcto. Se corre contra el SEPA completo, en la sucursal que la
app elige cerca del Obelisco para cada cadena, y mide por separado:

- recall@k de la búsqueda: si entre los candidatos hay al menos uno correcto;
- "válidos ok": de lo que el LLM aceptó, cuánto es correcto;
- cobertura: para cuántos ingredientes se encontró algo;
- precisión, costo total y salud promedio de cada modo de orden.

Separar búsqueda de elección sirve para saber dónde arreglar. Si el recall es bajo, el
problema es la búsqueda (faltan sinónimos); si "válidos ok" es bajo, es el prompt.

| cadena | válidos ok, primera versión | válidos ok, ahora | cobertura, ahora |
|---|---:|---:|---:|
| Carrefour | 93 % | 100 % | 100 % |
| ChangoMás | 97 % | 99 % | 88 % |
| Coto | 97 % | 97 % | 100 % |
| Día | 90 % | 99 % | 100 % |
| Disco | 85 % | 100 % | 48 % |
| Vea | 86 % | 100 % | 68 % |

La cobertura de Disco y Vea es baja porque sus sucursales no informan frescos a SEPA. Con la
segunda sucursal sube a 68 % y 72 %; con el precio online (solo uso personal) llega a 100 % y
84 a 100 %. Detalle completo y las corridas de velocidad:
[`evals/RESULTADOS.md`](../evals/RESULTADOS.md).

## Decisiones que salieron de los evals

- Razonamiento `low` en vez del valor por defecto, y después `none`: misma precisión, la
  mitad de latencia.
- Evaluar de a 3 ingredientes en paralelo en vez de todos juntos: los resultados quedaron
  dentro de la variación entre corridas y cada cadena bajó de ~4 s a ~2,5 s.
- Elegir una sucursal con catálogo completo en vez de la más cercana: en Disco y Vea la
  más cercana era una sucursal chica sin verdulería ni carnicería.
- Dos umbrales del eval de recetas se corrigieron porque estaban mal puestos (el maíz del
  locro y el peso de una zanahoria chica según la tabla de la UBA), no para que pase.
