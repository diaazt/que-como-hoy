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
3. **Evaluación**: un LLM recibe los ingredientes con sus candidatos, de a 3 por consulta y
   en paralelo (termina antes que una consulta grande), descarta los que no sirven (nuggets no son pechuga) y a los válidos les pone un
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

Medido con datos reales (SEPA del 2026-12-09, "tarta de pollo", 6 cadenas):

| paso                 | antes   | ahora |
|----------------------|--------:|------:|
| primer texto de la receta | 8 s | ~1 s (streaming) |
| receta completa      |    8 s  | ~5 s  |
| lista de compras, primer súper | 31 s | ~3 s (streaming) |
| lista de compras, los 6 súper  | 31 s | ~4,5 s |
| macros               |       – | ~3 s  |
| repetir un plato (receta + precios) | 8 s + 6 s | ~1 s (caché) |

- La receta llega en streaming (`POST /recipes/stream`, NDJSON): el título aparece en
  ~1 s y, apenas se cierra la lista de ingredientes, la app ya pide precios y macros.
- Sin razonamiento (`none`) en receta y matching: en los evals dio la misma precisión que
  `low` y cada consulta baja de ~7 s a ~4 s.
- Las listas llegan en streaming (`POST /shopping-list/stream`, NDJSON): cada súper se
  muestra apenas termina, sin esperar al más lento. Si uno falla, siguen los demás.
- Cada cadena trabaja en paralelo con su propia conexión (búsqueda, LLM y otra sucursal), y
  dentro de cada cadena el LLM evalúa los ingredientes de a 3, en paralelo (~4 s → ~2,5 s).
- La búsqueda por trigramas usa el índice GIN (operador `<%`): de 350 ms a 30 ms por
  ingrediente. Con palabras cortas y comunes (huevo, leche, sal) Postgres elegía recorrer
  toda la tabla, así que esa consulta fuerza el índice. `hnsw.ef_search = 200` para que la
  búsqueda semántica no vuelva vacía al filtrar por sucursal.
- Recetas y fotos se guardan en `recipe_cache` y `dish_images`; las evaluaciones del LLM en
  `llm_cache` (la clave incluye los precios del día, así que se renuevan solas).

## Fotos de los platos

`GET /dish-image?dish=...` devuelve una foto generada con `gpt-image-2.6-flare` (~6 s la
primera vez, después sale de la base). La app la pide apenas se busca un plato, en
paralelo con la receta. Las 4 ideas de la pantalla de inicio vienen dentro de la app.

## Fotos de los productos

`GET /product-image?ingredient=...&ean=...`:
1. Si hay código de barras, la foto del envase en [Open Food Facts](https://world.openfoodfacts.org)
   (base abierta). Se pregunta una sola vez por código y se guarda en `product_photos`,
   también cuando no tienen foto.
2. Si no hay (verdura suelta, carne al peso), una foto del ingrediente con el mismo estilo
   que los platos. Las de 55 ingredientes comunes vienen hechas en
   `backend/app/assets/ingredients`; las demás se generan una vez y se guardan en
   `ingredient_images`. La cuenta de OpenAI permite ~20 imágenes por minuto: si se pasa,
   se espera y se reintenta.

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

### Cantidades de las recetas

```bash
cd backend
python -m app.evals.recipes --repeat 2   # solo necesita OPENAI_API_KEY
```

32 platos argentinos para 1 a 4 personas, chequeados contra cantidades reales (bife de
300 g por persona, tortilla y tarta enteras, verduras sin fracciones). Pasó de 6 % a 95 % de
recetas sin fallas: ver [`evals/RESULTADOS_RECETAS.md`](evals/RESULTADOS_RECETAS.md). Las
referencias y sus fuentes están en `backend/app/cooking/cocina_ar.json`.

## Promos bancarias

Muchas cadenas tienen descuentos por banco o billetera según el día (ej. 25 % los martes
con MODO en Coto). `POST /promos/apply` recibe las listas por cadena y los bancos y
billeteras del usuario, y devuelve para cada día de la semana el mejor medio de pago en
cada súper, el súper más barato con promo, y una promo mejor que se pierde por no tener
cierto banco ("si tuvieras Comafi, el martes ahorrabas $6.300"). `GET /promos/entities`
lista los bancos y billeteras para que el usuario marque los suyos.

- El cálculo respeta topes, compra mínima, local u online y los rubros que cada promo
  excluye (muchas no aplican a carnicería, verdulería o huevos). Usa una sola promo por
  compra y toma el tope entero, así que es un ahorro estimado.
- Las promos que valen solo en algunos productos (ej. 40 % en galletitas y legumbres) se
  aplican solo a lo de tu lista que coincide con sus palabras clave.
- Las cuotas sin interés no bajan el precio: se devuelven aparte, primero las de tus medios
  de pago, y solo si la compra llega al mínimo.
- No hay API pública de promos: se curan a mano una vez por mes en
  `backend/app/promos/data/<cadena>-<AAAA-MM>.json`, cada una con su link oficial.
- Para curarlas, el LLM arma un borrador a partir del texto o las imágenes de la página
  oficial y una persona lo revisa antes de publicarlo:

```bash
cd backend
python -m app.promos.extract --chain dia \
  --source-url https://diaonline.supermercadosdia.com.ar/medios-de-pago-y-promociones \
  --image banner1.jpg --image banner2.jpg      # o --text pagina.txt
# queda en app/promos/data/drafts/: revisarlo y moverlo a app/promos/data/
```

## Próximos pasos

1. Sumar la tabla argentina ARGENFOOD y Open Food Facts por código de barras para envasados.
2. Disco y Vea: buscar otra fuente para frescos (sus sucursales no los informan en SEPA).
3. Elegir sucursal a mano y guardar favoritas.
