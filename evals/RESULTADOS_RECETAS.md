# Resultados de los evals de cantidades de las recetas

    cd backend && python -m app.evals.recipes --repeat 2 --out ../evals/results

32 platos argentinos comunes de `recipe_cases.json`, para 1, 2, 3 o 4 personas, generados
2 veces cada uno (64 recetas), modelo `gpt-6-luna` sin razonamiento. Cada receta se chequea
contra:

- **cantidades del plato**: mínimos y máximos realistas (bife de chorizo para 2: 550 g o
  más; tortilla para 1: la tortilla entera, 700 g de papa y 4 huevos o más; tarta de
  verduras: 2 zapallitos o más y una zanahoria entera; fideos: 90 a 160 g secos por
  persona). Salen de `backend/app/cooking/cocina_ar.json`, que tiene sus fuentes;
- **reglas generales**: papa, zanahoria, zapallito, cebolla, huevo, etc. enteros (morrón,
  limón y palta pueden ir por la mitad), gramos coherentes con las piezas, y comprar nunca
  menos de lo que se usa.

| versión | recetas sin fallas | chequeos que pasan | tiempo medio |
|---------|-------------------:|-------------------:|-------------:|
| antes (prompt "1 porción de tarta = 1/4 de tarta") | 4/64 (6 %) | 522/645 (81 %) | 6,7 s |
| después (personas + referencias + reglas fijas) | 61/64 (95 %) | 613/616 (99,5 %) | 6,0 s |

Fallas de antes: 74 cantidades de plato cortas (2 bifes = 300 g, tortilla de 1 papa, tarta
con 1/4 de paquete de tapas), 40 piezas partidas (0,25 de zanahoria, 0,5 zapallito, 0,5
huevo), 7 compras menores que lo usado y 2 pesos incoherentes.

Fallas que quedan: el pastel de papas para 2 salió una vez con 700 g de papa (la referencia
dice 1 kg para la fuente) y la tarta de jamón y queso salió las dos veces con 3 huevos en
vez de 4: el modelo los baja para hacerla "más sana". No son errores groseros; si molestan,
se puede sumar un mínimo para platos enteros como el de carne por persona.

Dos umbrales se ajustaron después de la primera corrida porque estaban mal puestos, no
para que pase: locro para 4 pedía 300 g de maíz (la referencia es 500 g para 8, o sea 250)
y la zanahoria entera pedía 90 g (una zanahoria chica pesa 70 g según la tabla de la UBA).
