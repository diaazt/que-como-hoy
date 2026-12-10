# Arquitectura

Cómo se arma una respuesta, qué guarda la base y por dónde pasa cada dato. Para correrlo,
ver el [README](../README.md).

## Piezas

```mermaid
flowchart TB
    subgraph mobile["mobile/ (Expo)"]
        A1[SearchScreen: plato y personas]
        A2[RecipeScreen: receta, macros, ya lo tengo]
        A3[ShoppingScreen: un súper por tarjeta, ordenar, promos]
        A4[HistoryScreen: lo que comí, en el celular]
    end

    subgraph backend["backend/app"]
        M[main.py: endpoints, clave de la app, límites]
        SR[services/recipes.py]
        SS[services/shopping.py]
        SI[services/images.py]
        MA[matching/: retrieve, select, quantity, text]
        CO[cooking/: referencias y reglas]
        NU[nutrition/service.py]
        PR[promos/: catálogo, cálculo, extractor]
        LL[llm/: interfaz, OpenAI, caché]
        IN[ingest/: SEPA, USDA, embeddings, web de Disco y Vea]
        SE[seed.py: datos de ejemplo]
    end

    A1 --> SR
    A2 --> NU
    A3 --> SS & PR
    A1 & A2 & A3 --> SI
    SR --> CO & LL
    SS --> MA --> LL
    NU --> MA
    IN --> DB[(Postgres)]
    SE --> DB
    SS & NU & SR & SI --> DB
```

`app/llm/base.py` define tres protocolos (`LLMProvider`, `StreamingLLMProvider`,
`Embedder`). Todo el resto del backend usa esos protocolos, así que cambiar de proveedor es
escribir otra clase como `OpenAIProvider`. Los tests usan versiones falsas
(`tests/fakes.py`) y no llaman a ninguna API.

## Endpoints

| método y ruta | qué hace | límite por IP |
|---|---|---|
| `POST /recipes/stream` | receta en NDJSON: `partial`, `ingredients`, `done` (o `error`) | 20/min |
| `POST /recipes` | la misma receta, de una vez | 20/min |
| `POST /shopping-list/stream` | una línea NDJSON por cadena apenas termina, con las tres listas (barata, sana, equilibrada) | 20/min |
| `POST /shopping-list` | todas las cadenas juntas | 20/min |
| `POST /nutrition` | macros por porción y por receta | 20/min |
| `GET /dish-image?dish=` | foto del plato en JPEG | 300/min |
| `GET /product-image?ingredient=&ean=` | foto del envase o del ingrediente | 300/min |
| `GET /promos/entities` | bancos y billeteras para elegir | 60/min |
| `POST /promos/apply` | mejor medio de pago por día y por súper | 60/min |
| `GET /health` | para el healthcheck de Docker | sin límite |

Los streams usan NDJSON (un JSON por línea) porque la app los lee con `expo/fetch`, que da
el cuerpo de a pedazos en iOS, Android y web. Si algo falla después de empezar, el error va
como una línea más (`{"type": "error"}`), porque el código HTTP ya se mandó.

## Base de datos

| tabla | contenido | quién la llena |
|---|---|---|
| `stores` | sucursales con coordenadas y tamaño de catálogo | `app.ingest`, `app.seed` |
| `products` | un producto por código, texto normalizado para búsqueda y embedding | `app.ingest`, `app.ingest.embed` |
| `prices` | precio de lista y promo por día, sucursal y producto | `app.ingest` |
| `foods` | composición cada 100 g (USDA SR Legacy) con embedding | `app.ingest.nutrition`, `app.seed` |
| `recipe_cache` | recetas por plato y personas | la API |
| `match_memory` | qué productos sirven para cada ingrediente y su puntaje de salud | la API |
| `nutrition_memory` | qué alimento del USDA corresponde a cada ingrediente | la API |
| `openai_usage` | consultas a OpenAI por día, para el tope diario | la API |
| `dish_images`, `ingredient_images`, `product_photos` | fotos ya generadas o descargadas | la API |

Índices que importan:

- `products.embedding`: HNSW con distancia coseno. Se usa con `hnsw.ef_search = 200`
  porque el filtro por sucursal se aplica después y, con el valor por defecto, a veces no
  quedaba ningún candidato.
- `products.search_text`: GIN de trigramas. La consulta usa el operador `<%` y fuerza el
  índice: con palabras cortas y comunes (huevo, leche) Postgres prefería recorrer toda la
  tabla y tardaba 350 ms en vez de 30 ms.
- `prices (store_id, price_date)`: para quedarse con lo que vende una sucursal hoy.

`match_memory` guarda por (ingrediente, producto) si sirve, sin precio ni sucursal: el
mismo código de barras se vende en todas las cadenas y lo que dijo el modelo no cambia
cuando cambia el precio. Al modelo solo van los productos que nunca vio para ese
ingrediente.

## Cuánto se gasta en OpenAI

Lo normal es nada. `backend/app/catalog` trae 35 platos con su receta escrita a mano
(`platos.json`) y 69 ingredientes (`ingredientes.json`) con cómo buscarlos en el súper,
qué palabras tiene que tener un producto para servir y cuáles lo descartan, su puntaje de
salud y su alimento del USDA. Para esos platos la receta, la lista de compras, los macros y
la foto salen de ahí y de la base, sin una sola consulta a OpenAI. Para agregar un plato
alcanza con sumarlo a esos archivos (los tests verifican que cada ingrediente exista y
tenga su alimento del USDA).

La IA solo entra cuando alguien pide un plato que no está en el catálogo:

| qué | cuándo se paga | cuándo no |
|---|---|---|
| receta | la primera vez que se pide un plato | mismo plato, cualquier cantidad de personas (se escala con código) |
| productos | productos que el modelo nunca vio para ese ingrediente, en una sola ronda para todas las cadenas | todo lo ya visto, aunque cambie el precio o el día |
| macros | ingredientes nuevos | ingredientes ya elegidos antes |
| embeddings | búsquedas nuevas | caché en memoria |
| fotos | la primera vez que se pide un plato fuera del catálogo (calidad `low`) | platos del catálogo: `app/assets/dishes` o la de su ingrediente principal; ingredientes: nunca, usan `app/assets`, Open Food Facts o nada |

`app/llm/budget.py` corta todo lo nuevo cuando se pasa el tope del día
(`DAILY_OPENAI_LIMITS`, por defecto 120 consultas de texto, 120 de embeddings y 15 fotos).
Lo que ya está guardado sigue andando. Los scripts de carga y los evals no cuentan.

## Lista de compras, paso a paso

`iter_shopping_lists` en `services/shopping.py`:

1. Embeddings de las búsquedas de la receta, con un caché en memoria (un plato repetido no
   vuelve a OpenAI).
2. Sucursal más cercana por cadena: entre las que están a menos de 2 km extra de la más
   cercana, la primera con al menos el 60 % del catálogo más grande de la zona.
3. Candidatos de la sucursal de cada cadena (en paralelo), por embeddings y por
   trigramas, unidos con Reciprocal Rank Fusion (k = 60). Se juntan los de todas las
   cadenas y el LLM evalúa solo los que no están en `match_memory`, de a 3 ingredientes
   por consulta, en paralelo: para cada id, si sirve y su puntaje de salud.
4. Un hilo por cadena, cada uno con su conexión a Postgres. Dentro de cada hilo:
   - la evaluación sale de `match_memory` (si algo no está, se pregunta ahí);
   - lo que falta se busca en otra sucursal de la cadena a menos de 10 km y, si
     `ENABLE_WEB_PRICES` está activado, en el precio online (Disco y Vea, uso personal);
   - `matching/quantity.py` calcula paquetes o kilos y `matching/select.py` arma las tres
     listas.
5. Cada cadena se manda a la app apenas termina. Si una falla, las demás siguen.

## Receta, paso a paso

`stream_recipe` en `services/recipes.py`:

1. Si el plato (normalizado: sin tildes ni mayúsculas) y la cantidad de personas están en
   `recipe_cache`, se devuelve de una.
2. Si no, el prompt suma las referencias de `cooking/cocina_ar.json` que aplican a ese plato
   (por ejemplo, para "tarta": 1 paquete de tapas, 26 cm, rinde 4 porciones).
3. El modelo escribe con salida estructurada en streaming y `jiter` parsea el JSON parcial.
4. Se manda a la app solo lo que ya cerró. Cuando termina la lista de ingredientes, se manda
   un evento `ingredients` y la app arranca la lista de compras y los macros.
5. Al final, `fix_recipe` aplica las reglas fijas (piezas enteras, comprar al menos lo que se
   usa), se guarda en el caché y se manda `done`.

## Datos de ejemplo

`backend/sample_data/` tiene 1,6 MB comprimidos:

- 8 sucursales cerca del Obelisco: la que elige la app para cada cadena desde ahí y una
  segunda de Disco y de Vea para lo que les falta;
- los 75 mil precios de esas sucursales del SEPA del 2026-12-10 y sus 42 mil productos;
- los 6.781 alimentos del USDA que usa la app.

No incluyen embeddings (serían cientos de MB): `app.seed` los calcula la primera vez con la
clave de OpenAI. Tampoco incluyen precios online de ningún sitio.
