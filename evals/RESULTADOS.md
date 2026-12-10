# Resultados de los evals del matching

Corrida con datos reales: SEPA del 2026-12-09 (8,7 millones de precios, 65 mil productos),
sucursal elegida para cada cadena cerca del Obelisco, 25 ingredientes de
`matching_cases.json`, modelo `gpt-6-luna` y embeddings `text-embedding-3-small`.

- **recall@k**: hay al menos un producto correcto entre los candidatos de la búsqueda.
- **válidos ok**: de los productos que el LLM aceptó como válidos, cuántos lo son.
- **cobertura**: ingredientes para los que se encontró algo.
- **precisión (equilibrado)**: ingredientes con un producto correcto elegido, sobre el total.

## Primera corrida (versión de los PR 1 a 3)

| cadena    | recall@k | válidos ok | cobertura | precisión | latencia LLM |
|-----------|---------:|-----------:|----------:|----------:|-------------:|
| Carrefour |   100 %  |     93 %   |   100 %   |    96 %   |      24,5 s  |
| ChangoMás |    96 %  |     97 %   |    88 %   |    84 %   |      20,7 s  |
| Coto      |    92 %  |     97 %   |    92 %   |    92 %   |      21,6 s  |
| Día       |    92 %  |     90 %   |   100 %   |    88 %   |      24,3 s  |
| Disco     |    84 %  |     85 %   |    80 %   |    56 %   |      17,9 s  |
| Vea       |    88 %  |     86 %   |    76 %   |    60 %   |      21,9 s  |

Errores típicos: aceptaba cebolla deshidratada por cebolla fresca, tomate fresco por
triturado, no encontraba "tapas para tarta" porque en góndola se llaman "tapa para
pascualina", y en Disco y Vea elegía sucursales chicas que no informan verdulería ni
carnicería. Además, algunos casos del eval estaban mal definidos (suprema = pechuga).

## Después de los arreglos

| cadena    | recall@k | válidos ok | cobertura | precisión | latencia LLM |
|-----------|---------:|-----------:|----------:|----------:|-------------:|
| Carrefour |   100 %  |    100 %   |   100 %   |   100 %   |      16,9 s  |
| ChangoMás |   100 %  |     99 %   |    88 %   |    88 %   |      11,3 s  |
| Coto      |    96 %  |     97 %   |   100 %   |    96 %   |      12,6 s  |
| Día       |   100 %  |     99 %   |   100 %   |   100 %   |       9,5 s  |
| Disco     |    92 %  |    100 %   |    48 %   |    48 %   |      14,7 s  |
| Vea       |    92 %  |    100 %   |    68 %   |    68 %   |      15,9 s  |

Qué cambió:
1. Regla de "misma presentación" en el prompt (fresco ≠ deshidratado, triturado ≠ fresco).
2. Sinónimos de góndola en la búsqueda (tarta → pascualina, pechuga → suprema).
3. Entre las sucursales cercanas de una cadena se elige una con catálogo completo.
4. Esfuerzo de razonamiento `low`: la mitad de latencia sin perder precisión.

Lo que queda: la cobertura de Disco y Vea es baja porque esas sucursales no informan
productos frescos en SEPA. Es un límite de los datos, no del matching: el modelo ya no
elige productos incorrectos, prefiere decir que no hay.

## Completar Disco y Vea

Lo que la sucursal no tiene se busca primero en otra sucursal de la misma cadena a menos
de 10 km y, si está activado (`ENABLE_WEB_PRICES`, solo uso personal), en el precio del
sitio web de la cadena. `python -m app.evals.matching --fallback sucursal|web`.

| Disco / Vea                    | cobertura Disco | cobertura Vea | válidos ok |
|--------------------------------|----------------:|--------------:|-----------:|
| solo la sucursal más cercana   |          48 %   |        68 %   |   100 %    |
| + otra sucursal SEPA           |          68 %   |        72 %   |   100 %    |
| + precio online                |         100 %   |   84–100 %    |  97–100 %  |

Otra sucursal SEPA ayuda poco: casi ninguna sucursal de Disco o Vea informa frescos.
El precio online cubre verdulería y carnicería. Vea dio 84 % en una corrida y 100 % en
otra: el LLM no siempre acepta los mismos candidatos (variación entre corridas, no de datos).
Las listas con precio online salen más caras porque ahora incluyen carne y verdura que
antes faltaban. El catálogo online disponible tiene unos 470 productos frescos en Disco y
350 en Vea.

## Consultas de a 3 ingredientes en paralelo (2026-12-10)

Para bajar la latencia, el LLM evalúa los ingredientes de a 3 por consulta, en paralelo,
en lugar de todos juntos. Misma corrida (25 casos, sin sucursal alternativa), una vez con
todos los ingredientes en una consulta y otra de a 3:

| cadena    | válidos ok (todos juntos) | válidos ok (de a 3) | cobertura (todos juntos) | cobertura (de a 3) |
|-----------|--------:|--------:|-------:|-------:|
| Carrefour |  100 %  |  100 %  |  96 %  |  96 %  |
| ChangoMás |   96 %  |   97 %  |  92 %  |  92 %  |
| Coto      |   98 %  |   98 %  |  96 %  |  96 %  |
| Día       |   99 %  |   99 %  |  96 %  |  96 %  |
| Disco     |   99 %  |   98 %  |  72 %  |  76 %  |
| Vea       |   97 %  |  100 %  |  64 %  |  60 %  |

Las diferencias están dentro de la variación entre corridas. En la app, una lista de
6 ingredientes baja de ~4 s a ~2,5 s por cadena.
