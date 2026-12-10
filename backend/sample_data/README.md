# Datos de ejemplo

Los carga `python -m app.seed` (lo corre `docker compose up`) cuando la base no tiene
precios. Son un recorte de datos públicos, sin embeddings.

| archivo | contenido | fuente y licencia |
|---|---|---|
| `stores.csv.gz` | 8 sucursales cerca del Obelisco: la que elige la app para cada cadena y una segunda de Disco y de Vea | SEPA, CC BY 4.0 |
| `products.csv.gz` | los 42 mil productos que venden esas sucursales | SEPA, CC BY 4.0 |
| `prices.csv.gz` | 75 mil precios del 2026-12-10 | SEPA, CC BY 4.0 |
| `foods.csv.gz` | 6.781 alimentos con calorías, proteínas, carbohidratos, grasas y fibra cada 100 g | USDA FoodData Central SR Legacy, dominio público |

SEPA: Secretaría de Comercio de la Nación, "Precios Claros: Base SEPA",
<https://datos.produccion.gob.ar/dataset/sepa-precios>.

No incluyen precios de los sitios web de ninguna cadena.
