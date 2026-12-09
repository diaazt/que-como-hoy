CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS stores (
    store_id      text PRIMARY KEY,
    chain         text NOT NULL,
    bandera_name  text NOT NULL,
    name          text NOT NULL,
    address       text NOT NULL,
    locality      text NOT NULL,
    province      text NOT NULL,
    lat           double precision,
    lon           double precision
);

-- Un producto por código. El embedding se completa en un paso aparte
-- y sirve para emparejar ingredientes con productos.
CREATE TABLE IF NOT EXISTS products (
    product_id   text PRIMARY KEY,
    is_ean       boolean NOT NULL,
    description  text NOT NULL,
    brand        text NOT NULL,
    size         double precision,
    size_unit    text,
    embedding    vector(1536)
);

-- Foto diaria de precios por sucursal.
CREATE TABLE IF NOT EXISTS prices (
    price_date   date NOT NULL,
    store_id     text NOT NULL REFERENCES stores(store_id),
    product_id   text NOT NULL REFERENCES products(product_id),
    list_price   numeric(12, 2) NOT NULL,
    promo_price  numeric(12, 2),
    promo_text   text,
    PRIMARY KEY (price_date, store_id, product_id)
);

CREATE INDEX IF NOT EXISTS prices_product_idx ON prices (product_id, price_date);
CREATE INDEX IF NOT EXISTS stores_chain_idx ON stores (chain);

-- Texto normalizado para búsqueda (ver app/matching/text.py).
ALTER TABLE products ADD COLUMN IF NOT EXISTS search_text text;
CREATE INDEX IF NOT EXISTS products_search_trgm_idx
    ON products USING gin (search_text gin_trgm_ops);
CREATE INDEX IF NOT EXISTS products_embedding_idx
    ON products USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS prices_store_date_idx ON prices (store_id, price_date);

-- Composición de alimentos (USDA FoodData Central, SR Legacy), valores cada 100 g.
CREATE TABLE IF NOT EXISTS foods (
    fdc_id      integer PRIMARY KEY,
    description text NOT NULL,
    category    text NOT NULL,
    kcal        double precision NOT NULL,
    protein_g   double precision NOT NULL,
    carbs_g     double precision NOT NULL,
    fat_g       double precision NOT NULL,
    fiber_g     double precision NOT NULL,
    embedding   vector(1536)
);
CREATE INDEX IF NOT EXISTS foods_description_trgm_idx
    ON foods USING gin (lower(description) gin_trgm_ops);

-- Cantidad de productos con precio en el último día cargado. Sirve para no elegir
-- sucursales chicas (sin verdulería ni carnicería) cuando hay otra más completa cerca.
ALTER TABLE stores ADD COLUMN IF NOT EXISTS catalog_size integer NOT NULL DEFAULT 0;
