# ¿Qué como hoy?

Le decís a la app qué plato tenés ganas de comer ("tarta de pollo", "guiso de lentejas") y
en unos segundos te da una versión más sana de la receta, los macros por porción y la lista
de compras armada con productos y precios reales de seis supermercados de Buenos Aires.

![Inicio, receta y lista de compras](docs/img/hero.jpg)

> English summary: mobile app (Expo + FastAPI + Postgres/pgvector + OpenAI) that turns a
> dish name into a healthier recipe and a shopping list priced with real products from six
> Argentine supermarket chains, using the government's open price dataset (SEPA). The
> interesting parts are the LLM pipeline (streamed structured output, hybrid retrieval with
> pgvector + trigrams and an LLM that can only pick ids from the candidate list), the evals
> that drive every prompt change (recipe quantities went from 6 % to 95 % of recipes passing),
> and the latency work (shopping list from 31 s to ~3 s for the first store). Runs locally
> with one `docker compose up`.

## Qué resuelve

Comer sano en casa tiene tres pasos que nadie quiere hacer: buscar una receta que no sea de
dieta, traducirla a lo que se vende en el súper (nadie compra 120 g de queso ni un cuarto de
morrón) y comparar precios entre cadenas. La app hace los tres a partir del nombre del plato.

- La receta respeta el plato que pediste y lo hace más sano con la cocción y el relleno, con
  cantidades de cocina casera argentina: un bife de 300 g por persona, la tarta entera
  aunque coma uno, verduras sin fracciones.
- Cada ingrediente se busca entre los productos que vende hoy la sucursal más cercana de
  Carrefour, Día, Coto, ChangoMás, Vea y Disco, con el precio del día.
- La lista dice cuánto usás y cuánto comprás, suma el total por súper y te deja ordenar por
  precio, por salud o por un equilibrio entre las dos.
- Con los bancos y billeteras que tenés, calcula qué día y en qué súper te conviene comprar.

<p align="center"><img src="docs/img/demo.gif" width="300" alt="La receta llega en streaming y después cada súper aparece apenas termina"></p>

## Probalo en 5 minutos

Necesitás [Docker](https://docs.docker.com/get-docker/) y una clave de la API de OpenAI.

```bash
git clone https://github.com/diaazt/que-como-hoy.git
cd que-como-hoy
cp .env.example .env        # poné tu OPENAI_API_KEY
docker compose up --build
```

Abrí <http://localhost:8081> (se ve mejor con el navegador en modo celular). La API y su
documentación interactiva quedan en <http://localhost:8000/docs>.

La primera vez tarda unos 5 minutos: carga los datos de ejemplo y calcula los embeddings de
49 mil textos (menos de USD 0,05). Las siguientes veces arranca en segundos. No hace falta
Wi-Fi compartida ni celular: la app web corre en tu compu y busca precios alrededor del
Obelisco, que es donde están las sucursales de los datos de ejemplo.

Qué levanta `docker compose up`:

| servicio | qué es | puerto |
|---|---|---|
| `db` | Postgres 17 con pgvector | 5432, solo desde tu compu |
| `api` | FastAPI. Al arrancar corre `python -m app.seed`, que carga los datos de ejemplo si la base está vacía | 8000, solo desde tu compu |
| `web` | la app de Expo exportada para web, servida con nginx | 8081 |

### Las claves

`OPENAI_API_KEY` es obligatoria. La usan la receta, la elección de productos, los macros, los
embeddings y las fotos de los platos. Sin ella la API arranca igual y avisa en el log, pero
no puede responder nada útil.

`APP_API_KEY` es opcional. Si la ponés, la API rechaza los pedidos que no la traigan en el
header `X-App-Key`, y la app web se arma con esa clave adentro. Sirve cuando abrís la API a
tu red: sin ella, cualquiera en tu Wi-Fi podría generar recetas con tus créditos. La clave
viaja dentro de la app, así que frena a quien escanea la red y no a quien desarma la app;
el reemplazo real es un login, cuando haya cuentas.

### Desde el celular

1. En `.env` poné `API_BIND=0.0.0.0` y una `APP_API_KEY`, y volvé a correr
   `docker compose up`.
2. En `mobile/.env` (copiá `mobile/.env.example`) poné la IP de tu compu en
   `EXPO_PUBLIC_API_URL` y la misma clave en `EXPO_PUBLIC_APP_KEY`.
3. `cd mobile && npm install && npx expo start` y escaneá el QR con Expo Go.

Con los datos de ejemplo, si estás lejos del Obelisco vas a ver sucursales lejanas. Para tu
zona, cargá el SEPA completo (ver [Datos completos](#datos-completos)).

## Arquitectura

```mermaid
flowchart LR
    subgraph app["App (Expo, iOS / Android / web)"]
        UI[Pantallas: inicio, receta, compras, historial]
    end

    subgraph api["API (FastAPI)"]
        R["/recipes/stream"]
        S["/shopping-list/stream"]
        N["/nutrition"]
        I["/dish-image, /product-image"]
        P["/promos/apply"]
    end

    subgraph db["Postgres 17 + pgvector + pg_trgm"]
        T1[(sucursales, productos, precios del día)]
        T2[(alimentos USDA)]
        T3[(cachés: recetas, evaluaciones del LLM, fotos)]
    end

    OAI["OpenAI: gpt-6-luna, text-embedding-3-small, gpt-image-2.6-flare"]
    OFF[Open Food Facts]
    SEPA[SEPA: precios diarios, datos abiertos]
    USDA[USDA FoodData Central]
    PROMOS[promos curadas por mes, JSON en el repo]

    UI -- NDJSON en streaming --> R & S
    UI --> N & I & P
    R --> OAI
    S --> T1
    S --> OAI
    N --> T2
    N --> OAI
    I --> OFF
    I --> OAI
    P --> PROMOS
    R & S & I --> T3
    SEPA -. carga diaria .-> T1
    USDA -. una vez .-> T2
```

Un pedido completo, desde que escribís el plato hasta que ves los precios:

```mermaid
sequenceDiagram
    participant App
    participant API
    participant LLM as OpenAI
    participant DB as Postgres

    App->>API: POST /recipes/stream {dish, people}
    API->>LLM: receta con esquema estricto (streaming)
    LLM-->>API: JSON a medio escribir
    API-->>App: partial: título (~1 s)
    API-->>App: ingredients: lista completa
    par apenas llegan los ingredientes
        App->>API: POST /shopping-list/stream
        API->>DB: sucursal más cercana por cadena + candidatos (pgvector y trigramas)
        API->>LLM: ¿qué candidatos sirven? (de a 3 ingredientes, en paralelo)
        API-->>App: una línea por súper apenas termina (primero en ~3 s)
    and
        App->>API: POST /nutrition
        API->>DB: alimento del USDA para cada ingrediente
        API-->>App: macros por porción
    end
    API-->>App: done: receta completa con los pasos (~5 s)
```

El detalle de cada pieza, las tablas y los endpoints está en
[`docs/arquitectura.md`](docs/arquitectura.md).

## Stack y por qué

| pieza | uso | por qué |
|---|---|---|
| Expo (React Native 0.88, TypeScript) | app para iOS, Android y web | un solo código para los dos celulares; se prueba con Expo Go sin pagar la cuenta de Apple |
| FastAPI + Pydantic | API | los modelos de Pydantic son a la vez la validación de la API y el esquema que se le pasa al LLM |
| Postgres 17 + pgvector + pg_trgm | precios, embeddings y búsqueda por texto en una sola base | la búsqueda híbrida se resuelve en SQL, sin otro servicio de vectores |
| OpenAI `gpt-6-luna` | receta, elección de productos, alimento del USDA | salida estructurada con esquema estricto; detrás de una interfaz (`app/llm/base.py`) para poder cambiar de proveedor |
| `text-embedding-3-small` | embeddings de productos y alimentos | 49 mil textos cuestan centavos |
| `gpt-image-2.6-flare` | fotos de platos e ingredientes | ~6 s por foto en calidad baja; se genera una vez y queda en la base |
| SEPA (Precios Claros) | precios diarios de ~65 mil productos en miles de sucursales | datos abiertos del gobierno (CC BY 4.0), en vez de scrapear los sitios de los súper |
| USDA FoodData Central (SR Legacy) | composición de ~6.800 alimentos | dominio público; las cuentas de macros las hace el código |
| Open Food Facts | foto del envase por código de barras | base abierta; las fotos de los sitios de los súper no se pueden usar |
| pytest, ruff, `node --test`, GitHub Actions | 149 tests del backend, 5 de la app, lint y typecheck en cada PR | los tests de base corren contra un Postgres real en CI |
| Docker Compose | todo con un comando | base, API y app web, con datos de ejemplo |

## Cómo funciona la parte de IA

### Primero lo gratis: un catálogo propio

La app no le pregunta nada a la IA para los 35 platos de `backend/app/catalog`: cada uno
tiene su receta escrita a mano, y cada uno de sus 69 ingredientes trae cómo buscarlo en el
súper, qué productos sirven (reglas de palabras, por ejemplo "CEBOLLA X KG" sí y "GRISINES
DE CEBOLLA" no), qué tan sano es cada producto y su alimento en la tabla del USDA. Receta,
lista de compras, macros y foto salen de ahí y de la base. Cambiar de 2 a 6 personas escala
la receta con código (una tarta rinde 4: para 6 son dos).

La IA entra solo para un plato que no está en el catálogo, con todo lo que contesta guardado
para no volver a preguntar y un tope diario de consultas (ver
[docs/arquitectura.md](docs/arquitectura.md#cuánto-se-gasta-en-openai)).

### Receta en streaming

El modelo escribe la receta en JSON con esquema estricto (título, personas, porciones que
rinde, ingredientes con cantidad a usar y a comprar, pasos). La API parsea el JSON a medio
escribir con `jiter` y le manda a la app solo lo que ya está cerrado: el título aparece en
~1 s y, cuando termina la lista de ingredientes, la app ya pide precios y macros sin esperar
los pasos. Ver `stream_recipe` en `backend/app/services/recipes.py`.

### Cantidades que se pueden cocinar

La primera versión del prompt pedía "1 porción" y salían cosas como una tortilla de una
papa o 2 bifes de 150 g. Ahora la receta es para N personas y se apoya en tres cosas:

1. Una tabla de referencia con fuentes (`backend/app/cooking/cocina_ar.json`): pesos de
   piezas de la Facultad de Medicina de la UBA, el Atlas fotográfico de alimentos
   argentinos y recetarios. Al prompt entran solo las referencias del plato pedido.
2. Reglas fijas después del LLM (`app/cooking/reference.py`): papa, zapallito o huevo
   enteros, platos de molde completos, comprar nunca menos de lo que se usa.
3. Un eval de 32 platos argentinos para 1 a 4 personas que mide todo lo anterior.

### De ingrediente a producto del súper

Para cada cadena:

1. Elige la sucursal: la más cercana entre las que tienen un catálogo completo (las chicas no
   suelen informar verdulería ni carnicería).
2. Busca candidatos con dos búsquedas dentro de lo que vende esa sucursal hoy: una semántica con
   embeddings en pgvector y otra por trigramas con índice GIN, unidas con Reciprocal Rank
   Fusion. La búsqueda por texto agrega sinónimos de góndola (tapas para tarta = pascualina,
   pechuga = suprema).
3. El LLM recibe los candidatos con un id cada uno, descarta los que no
   sirven (nuggets no son pechuga, cebolla deshidratada no es cebolla) y a los válidos les
   pone un puntaje de salud de 1 a 5. Solo puede responder ids de la lista, así que no puede
   inventar productos ni precios.
4. El código calcula cuántos paquetes hacen falta, o los kilos si se
   vende al peso, y el total. El modelo nunca hace cuentas.
5. Con esos puntajes salen tres listas sin volver a llamar al modelo: más barata,
   más sana y equilibrada (cada punto de salud vale como pagar un 25 % más). La app cambia
   entre ellas al instante.

Si a la sucursal le falta algo, se busca en otra de la misma cadena a menos de 10 km.

### Macros

La receta trae el peso de cada ingrediente y su nombre en inglés con el estilo de la tabla
del USDA. Con eso se hace la misma búsqueda híbrida sobre los alimentos, el LLM elige el
correcto (crudo si se cocina en la receta) y el código suma calorías, proteínas, carbohidratos,
grasas y fibra por porción.

### Fotos

La foto del plato se genera la primera vez que alguien lo busca (~6 s) y después sale de la
base. Para los productos, primero se prueba la foto del envase en Open Food Facts por código
de barras; si no hay (verdura suelta, carne al peso), una foto del ingrediente con el mismo
estilo. Las de 55 ingredientes comunes vienen hechas en `backend/app/assets/ingredients`.

### Promos bancarias

No hay una API pública de promos, así que se curan una vez por mes en
`backend/app/promos/data/<cadena>-<AAAA-MM>.json`, cada una con su link oficial. Un comando
(`python -m app.promos.extract`) arma el borrador a partir del texto o las imágenes de la
página del súper y una persona lo revisa antes de usarlo. El cálculo respeta topes, compra
mínima y rubros excluidos.

## Resultados

Los cambios de prompt, de búsqueda y de modelo se midieron con evals sobre datos reales.
El detalle de cada corrida está en [`docs/evals.md`](docs/evals.md).

| qué se mide | antes | ahora |
|---|---:|---:|
| recetas con cantidades correctas (64 recetas, 32 platos) | 6 % | 95 % |
| productos aceptados por el LLM que son correctos (25 ingredientes, 6 cadenas) | 85 a 97 % | 97 a 100 % |
| primer súper con precios | 31 s | ~3 s |
| los 6 súper | 31 s | ~4,5 s |
| primer texto de la receta | 8 s | ~1 s |
| repetir un plato ya buscado | 14 s | ~1 s |

Lo que más movió los números:

- Pasar de "porciones" a "personas", con referencias reales y reglas fijas después del
  modelo (cantidades: 6 % a 95 %).
- Una regla de "misma presentación" en el prompt de matching y sinónimos de góndola en la
  búsqueda (cebolla fresca no es deshidratada; "tapas para tarta" se vende como
  "pascualina").
- Streaming de la receta y de cada súper, un hilo por cadena, el LLM evaluando de a 3
  ingredientes en paralelo y forzar el índice GIN de trigramas, que con palabras cortas
  como "huevo" Postgres ignoraba (350 ms a 30 ms por ingrediente).
- Razonamiento `none` en receta y matching: en los evals dio la misma precisión que `low`
  y cada consulta bajó de ~7 s a ~4 s.

## Seguridad

La API gasta créditos de OpenAI, así que no queda abierta por accidente:

- Compose publica la base y la API solo en `127.0.0.1`. Abrirlas a la red es una decisión
  explícita (`API_BIND`).
- `APP_API_KEY` opcional, comparada en tiempo constante, y un aviso al arrancar si falta.
- Límite de pedidos por IP y por grupo de endpoints (20 recetas por minuto, 300 fotos).
- Topes de tamaño en todo lo que entra: nombre del plato, cantidad de ingredientes y largo
  de los textos.
- Las fotos de productos solo se bajan de hosts de Open Food Facts y con un máximo de 5 MB.
- CORS solo para la app web local. CI con permisos de solo lectura.

## Decisiones

Las más importantes, con lo que se descartó, están en
[`docs/decisiones.md`](docs/decisiones.md). En corto: precios de datos abiertos en vez de
scraping; el LLM elige y el código calcula; tres modos de orden sin volver a llamar al
modelo; evals antes de cambiar un prompt; velocidad como primera prioridad; cantidades por
persona y no por porción.

### Precios online de Disco y Vea

Las sucursales de Disco y Vea casi no informan frescos a SEPA, así que sus listas suelen
salir incompletas o más caras. Para uso personal se pueden completar con el precio de sus
sitios web (`python -m app.ingest.web_catalog`), pero sus términos de uso limitan ese
contenido a uso personal. Por eso está apagado por defecto (`ENABLE_WEB_PRICES=false`),
`docker compose` lo deja apagado siempre, esos precios no están en los datos de ejemplo y
no se publican en ningún lado.

## Límites conocidos

- Los datos de ejemplo son 8 sucursales cerca del Obelisco con los precios del 10 de
  diciembre de 2026. Para otra zona o para precios de hoy hay que cargar el SEPA completo.
- Como la sucursal de Disco no informa verdura fresca, para una tarta de pollo el modelo
  termina aceptando morrón en frasco ($10.600) y supremas congeladas, y el total de Disco
  sale el triple que el de Día. SEPA además trae algunos precios mal cargados que todavía
  no se filtran.
- Las promos se curan a mano y el ahorro es estimado: usa una promo por compra y toma el
  tope entero.
- El límite de pedidos vive en memoria: alcanza para un solo proceso de uvicorn.
- El historial de comidas se guarda en el celular. Pasa a Postgres cuando haya cuentas.

## Próximos pasos

1. Detectar precios fuera de rango en SEPA antes de usarlos.
2. Sumar la tabla argentina ARGENFOOD y los datos nutricionales de Open Food Facts para
   productos envasados.
3. Elegir sucursal a mano y guardar favoritas.
4. Hacer más rápido el respaldo de Disco y Vea, que hoy necesita una segunda consulta al LLM.
5. Cuentas de usuario, para reemplazar la clave de la app por un login y guardar el
   historial en el servidor.

## Datos completos

Para tener todas las sucursales de CABA y provincia de Buenos Aires con los precios de hoy:

```bash
docker compose up -d db
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env              # OPENAI_API_KEY y, si querés, APP_API_KEY
python -m app.ingest              # SEPA del día (~330 MB), unos 4 minutos
python -m app.ingest.embed        # embeddings de productos nuevos
python -m app.ingest.nutrition    # tabla del USDA, una sola vez
uvicorn app.main:app --reload --host 0.0.0.0
```

Si la base ya tiene precios, `python -m app.seed` no carga los de ejemplo, así que podés
pasar de uno a otro sin borrar nada.

## Desarrollo

```bash
cd backend
pytest                                      # unitarios
TEST_DATABASE_URL=postgresql://qch:qch@localhost:5432/quecomohoy pytest   # + Postgres real
ruff check . && ruff format --check .
python -m app.evals.recipes --repeat 2      # eval de cantidades (solo OpenAI)
python -m app.evals.matching                # eval de productos (necesita precios cargados)

cd ../mobile
npm test && npm run typecheck
```

```
backend/
  app/
    main.py            endpoints
    services/          receta, lista de compras, fotos
    matching/          búsqueda híbrida, evaluación con LLM, cantidades
    cooking/           tabla de referencia con fuentes y reglas de cantidades
    nutrition/         macros con la tabla del USDA
    promos/            promos bancarias: datos curados, cálculo y extractor con LLM
    catalog/           platos e ingredientes propios: recetas, reglas, USDA (sin IA)
    llm/               interfaz del proveedor, OpenAI y tope diario
    ingest/            carga de SEPA, USDA y embeddings
    evals/             evals de recetas y de matching
    seed.py            datos de ejemplo para docker compose
  sample_data/         precios reales de 8 sucursales y tabla del USDA (1,6 MB)
mobile/                app de Expo
evals/                 casos y resultados de los evals
docs/                  arquitectura, evals y decisiones
```

## Fuentes de datos y licencias

- Precios: [SEPA, Secretaría de Comercio](https://datos.produccion.gob.ar/dataset/sepa-precios),
  licencia CC BY 4.0.
- Composición de alimentos: [USDA FoodData Central, SR Legacy](https://fdc.nal.usda.gov/),
  dominio público.
- Fotos de envases: [Open Food Facts](https://world.openfoodfacts.org/) (base ODbL, fotos CC BY-SA).
- Fotos de platos e ingredientes: generadas con `gpt-image-2.6-flare`.
- Promos: páginas oficiales de cada cadena, con el link en cada promo.
