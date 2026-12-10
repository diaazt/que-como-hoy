# Decisiones

Las decisiones de diseño que más pesan, con lo que se descartó y por qué.

## Precios de datos abiertos, no scraping

SEPA es el dataset que el gobierno publica todos los días con los precios que informan las
cadenas (unos 8,7 millones de precios por día de las seis cadenas en CABA y provincia). Es legal de usar (CC BY
4.0), trae el código de barras y cubre las seis cadenas. Scrapear seis sitios distintos
hubiera sido frágil y en contra de sus términos. El costo es que algunas sucursales no
informan frescos y que hay precios mal cargados.

## El LLM elige, el código calcula

El modelo decide qué producto sirve para cada ingrediente y qué alimento del USDA
corresponde, pero no suma precios, no calcula paquetes ni macros. Solo puede responder ids
de la lista de candidatos que le pasa el código, así que no puede inventar un producto o un
precio. Los totales siempre cierran.

## Búsqueda híbrida en Postgres

Los embeddings encuentran "suprema" cuando la receta dice "pechuga", y los trigramas
encuentran marcas y abreviaturas raras del SEPA ("TAPA PASCUALINA INTE"). Las dos búsquedas
corren en la misma base con pgvector y pg_trgm y se unen con Reciprocal Rank Fusion. No hizo
falta una base de vectores aparte.

## Tres modos de orden con una sola consulta

El LLM le pone un puntaje de salud a cada candidato válido una vez. Con eso el código arma la
lista más barata, la más sana y la equilibrada, y la app cambia entre ellas sin volver al
servidor.

## Personas, no porciones

Pedirle al modelo "1 porción" daba recetas imposibles de cocinar (una tortilla de una papa).
Ahora se pide para N personas, los platos de molde se cocinan enteros y la app dice cuánto
sobra. Las cantidades se apoyan en una tabla con fuentes y en reglas fijas, y se miden con
un eval de 32 platos.

## Velocidad primero

El objetivo es pasar de "qué como hoy" a "esto compro y acá" en segundos. Por eso:
streaming de la receta y de cada súper, un hilo por cadena, consultas chicas en paralelo,
razonamiento apagado donde los evals mostraron que no cambia nada, y cachés en Postgres
para recetas, evaluaciones y fotos.

## Fuera de la interfaz: nombres de fuentes

La app no muestra "SEPA" ni "USDA": al usuario le importa el precio y el súper, no de dónde
sale el dato. Las fuentes están en este repo.

## Precios online de Disco y Vea: apagados

Completan lo que esas sucursales no informan, pero los términos de uso de sus sitios lo
limitan a uso personal. Se dejó el código para uso propio, apagado por defecto, fuera de los
datos de ejemplo y sin publicar los datos. Tampoco se usan las fotos de productos de esos
sitios: las fotos salen de Open Food Facts o se generan.

## Local, sin deploy

La app es de uso personal y para portfolio, así que corre en la compu de quien la prueba y
`docker compose up` levanta todo con datos reales de ejemplo. Publicarla necesitaría
cuentas de usuario, un límite de gasto por usuario y la carga diaria de SEPA programada.

## Proveedor de LLM intercambiable

Todo el backend habla con tres protocolos (`app/llm/base.py`). OpenAI es la implementación
actual: salida estructurada estricta con streaming, embeddings e imágenes con una sola
clave. Cambiar de proveedor no toca la lógica de recetas ni de matching.
