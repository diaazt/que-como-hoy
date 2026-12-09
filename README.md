# ¿Qué como hoy?

Le decís un plato ("tarta de pollo") y la app te devuelve una versión sana de la receta
y la lista de compras con productos reales de supermercados argentinos, con precio y
macros por porción.

> Estado: estructura base. Hoy la app genera la receta con IA y el backend ya carga los
> precios reales de SEPA. Falta emparejar ingredientes con productos y calcular macros.

## Cómo funciona

```
App móvil (Expo)  ──►  Backend (FastAPI)
                          ├─ LLM (OpenAI, intercambiable): receta en JSON estructurado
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
python -m app.ingest   # descarga el SEPA del día (~330 MB) y lo carga
uvicorn app.main:app --reload --host 0.0.0.0
```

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

## Próximos pasos

1. Emparejar ingrediente → producto (embeddings + reranking con LLM).
2. Macros: tabla ARGENFOOD para genéricos, Open Food Facts por código de barras.
3. Total de la compra por cadena y sucursal cercana.
4. Evals: set de platos con resultados esperados y métricas de precisión y costo.
