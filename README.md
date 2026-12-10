# ¿Qué como hoy?

Le decís un plato ("tarta de pollo") y la app te devuelve una versión sana de la receta
y la lista de compras con productos reales de supermercados argentinos, con precio y
macros por porción.

> Estado: la app genera la receta con IA, busca cada ingrediente entre los productos reales de
> la sucursal más cercana de cada cadena, arma la lista con el total y calcula los macros por
> porción.

## Cómo funciona

```
App móvil (Expo)  ──►  Backend (FastAPI)
                          ├─ LLM (OpenAI, intercambiable): receta en JSON estructurado
                          ├─ Matching: búsqueda híbrida (pgvector + pg_trgm) + elección con LLM
                          ├─ Postgres + pgvector: sucursales, productos, precios
                          └─ Carga diaria de SEPA (Precios Claros, datos abiertos)
```

### Datos de precios: SEPA

El gobierno publica todos los días los precios de unos 70 mil productos en miles de
sucursales ([dataset](https://datos.produccion.gob.ar/dataset/sepa-precios), licencia
CC BY 4.0). Usamos esos datos en lugar de scrapear los sitios de los súper.

Cadenas incluidas (CABA y Provincia de Buenos Aires): Carrefour, Día, Coto, ChangoMás,
Vea y Disco. Se reconocen por CUIT en `backend/app/ingest/chains.py`.

Rarezas del formato que maneja el parser (`backend/app/ingest/sepa.py`):
- Es un zip con un zip por empresa adentro, CSV separados por `|`, con pie de página.
- `id_producto` es el código de barras; `productos_ean` es solo un flag.
- Unidades escritas de mil formas (`grm`, `GR`, `kgm`, `lt.`, `EA`, `UD`...).
- Algunos precios de prueba (0,01) que se descartan.

## Correrlo local

Backend:

```bash
docker compose up -d db
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env   # poné tu OPENAI_API_KEY
python -m app.ingest         # descarga el SEPA del día (~330 MB) y lo carga
python -m app.ingest.embed   # embeddings de productos nuevos (centavos de dólar)
python -m app.ingest.nutrition  # tabla nutricional del USDA (~6 MB, una sola vez)
# Opcional, solo para uso personal: precios online de Disco y Vea (ver abajo)
# ENABLE_WEB_PRICES=true python -m app.ingest.web_catalog && python -m app.ingest.embed
uvicorn app.main:app --reload --host 0.0.0.0
```

Si la sucursal más cercana no tiene un ingrediente, se busca en otra sucursal de la misma
cadena a menos de 10 km. Las sucursales de Disco y Vea casi no informan verdulería ni
carnicería a SEPA; para completarlas se puede usar el precio de sus sitios web, pero sus
términos de uso limitan ese contenido a uso personal, así que está apagado por defecto
(`ENABLE_WEB_PRICES=true` en el `.env` lo activa, para la carga y para la API). Solo se
guardan nombre, EAN y precio, los pedidos van espaciados y esos datos no se publican.

App:

```bash
cd mobile
npm install
cp .env.example .env   # poné la IP de tu compu
npx expo start         # escaneá el QR con Expo Go (Android o iPhone)
```

Tests:

```bash
cd backend
pytest                                     # unitarios
TEST_DATABASE_URL=postgresql://qch:qch@localhost:5432/quecomohoy pytest   # + carga en Postgres
```

## Cómo se elige cada producto

1. **Sucursal**: la más cercana de cada cadena a tu ubicación (o al Obelisco si no hay permiso).
2. **Candidatos**: dos rankings dentro de lo que vende esa sucursal ese día, uno semántico
   (embeddings + pgvector) y otro por texto (trigramas), fusionados con Reciprocal Rank Fusion.
3. **Evaluación**: un LLM recibe todos los ingredientes con sus candidatos en una sola consulta
   por cadena, descarta los que no sirven (nuggets no son pechuga) y a los válidos les pone un
   puntaje de salud de 1 (ultraprocesado) a 5 (sin procesar). Solo puede usar ids de la lista.
4. **Cantidad**: la receta trae lo que se usa y lo que hay que comprar (1 morrón entero
   aunque se use ¼, 500 g de pechuga aunque se usen 120 g). Con lo que hay que comprar se
   calculan los paquetes según el tamaño, o los kilos si se vende al peso.
5. **Preferencia**: con esos puntajes el código arma tres listas sin consultar de nuevo al
   modelo, y la app cambia entre ellas al instante:
   - *Más barato*: el de menor costo para la cantidad de la receta.
   - *Más sano*: el de mayor puntaje; si empatan, el más barato.
   - *Equilibrado*: cada punto de salud vale como pagar un 25 % más
     (`HEALTH_POINT_VALUE` en `backend/app/matching/select.py`).

## Velocidad

- La receta se genera sin razonamiento (`OPENAI_RECIPE_REASONING_EFFORT=none`): baja de
  unos 8 s a unos 5 s con la misma calidad. El matching sigue en `low`.
- Las recetas se guardan en la tabla `recipe_cache` por plato y porciones: pedir de nuevo
  el mismo plato es instantáneo. `CACHE_VERSION` en `app/services/recipes.py` las invalida.
- Mientras se lee la receta, la app ya busca precios y macros en paralelo.

## Macros

Salen de la tabla del USDA (FoodData Central, SR Legacy, dominio público), con ~7.800
alimentos genéricos. La receta trae el peso de cada ingrediente en gramos y su nombre en
inglés. Con eso se hace la misma búsqueda híbrida sobre la tabla, el LLM elige el alimento
(crudo si se cocina en la receta) y **el código hace las cuentas**, nunca el modelo.

## Evals

```bash
cd backend
python -m app.evals.matching   # necesita precios, embeddings y OPENAI_API_KEY
```

Resultados con datos reales en [`evals/RESULTADOS.md`](evals/RESULTADOS.md): de los productos
que elige el modelo, entre 97 % y 100 % son correctos.

Usa los casos de `evals/matching_cases.json` y mide por cadena el recall@k de la búsqueda,
la precisión de los productos aceptados, y para cada modo la precisión, el costo total y la
salud promedio, para ver cuánto cuesta comer más sano. Así se separan errores de búsqueda de errores
del modelo.

## Próximos pasos

1. Sumar la tabla argentina ARGENFOOD y Open Food Facts por código de barras para envasados.
2. Disco y Vea: buscar otra fuente para frescos (sus sucursales no los informan en SEPA).
3. Elegir sucursal a mano y guardar favoritas.
