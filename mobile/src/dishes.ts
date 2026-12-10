// Platos caseros argentinos para sugerir mientras se escribe. La búsqueda es local e
// instantánea; si el plato no está en la lista se puede buscar igual lo que se escribió.
export const DISHES = [
  // Tartas y empanadas
  'Tarta de pollo',
  'Tarta de jamón y queso',
  'Tarta de verduras',
  'Tarta de espinaca',
  'Tarta de acelga',
  'Tarta de zapallito',
  'Tarta de calabaza',
  'Tarta de choclo',
  'Tarta de atún',
  'Tarta de puerro',
  'Tarta de brócoli',
  'Tarta de cebolla y queso',
  'Tarta de tomate y albahaca',
  'Tarta de calabaza y queso',
  'Tarta de ricota',
  'Tarta pascualina',
  'Tarta de carne',
  'Tarta de berenjena',
  'Tarta de zanahoria',
  'Tarta de hongos',
  'Tarta de pollo y verduras',
  'Tarta de jamón y huevo',
  'Empanadas de carne',
  'Empanadas de pollo',
  'Empanadas de jamón y queso',
  'Empanadas de verdura',
  'Empanadas de humita',
  'Empanadas de atún',
  'Empanadas caprese',
  'Empanadas de calabaza',
  'Fugazzeta',
  'Pizza casera',
  'Pizza integral de verduras',
  // Carnes y pollo
  'Milanesas de pollo al horno',
  'Milanesas de carne al horno',
  'Milanesas de berenjena',
  'Milanesa napolitana',
  'Pollo al horno con papas',
  'Pollo al horno con verduras',
  'Pollo a la mostaza',
  'Pollo al limón',
  'Pollo grillado con ensalada',
  'Suprema rellena',
  'Pollo al disco',
  'Pollo con arroz',
  'Wok de pollo y verduras',
  'Brochettes de pollo',
  'Albóndigas con salsa',
  'Albóndigas de pollo',
  'Hamburguesas caseras',
  'Hamburguesas de lentejas',
  'Hamburguesas de pollo',
  'Bife con ensalada',
  'Bife a la criolla',
  'Carne al horno con verduras',
  'Matambre a la pizza',
  'Peceto al horno',
  'Vacío con papas',
  'Asado con ensalada',
  'Bondiola al horno',
  'Lomo con puré de calabaza',
  'Carne a la cacerola',
  'Pastel de papas',
  'Pastel de papas y batata',
  'Arrollado de pollo',
  'Pechuga rellena',
  'Cerdo agridulce',
  'Carne picada con verduras',
  'Salpicón de pollo',
  // Pescado
  'Merluza al horno',
  'Merluza con puré',
  'Filet de merluza empanado',
  'Salmón con verduras',
  'Atún con arroz',
  'Tortilla de atún',
  'Ensalada de atún',
  'Cazuela de mariscos',
  'Rabas al horno',
  // Pastas y arroz
  'Fideos con tuco',
  'Fideos con brócoli',
  'Fideos con pollo',
  'Fideos integrales con verduras',
  'Fideos con salsa blanca',
  'Fideos al pesto',
  'Ñoquis de papa',
  'Ñoquis de calabaza',
  'Ñoquis de ricota',
  'Ravioles de verdura',
  'Ravioles de ricota',
  'Sorrentinos',
  'Canelones de verdura',
  'Canelones de pollo',
  'Lasaña de carne',
  'Lasaña de verduras',
  'Lasaña de berenjena',
  'Tallarines con salsa bolognesa',
  'Fideos con atún',
  'Arroz con pollo',
  'Arroz con verduras',
  'Risotto de hongos',
  'Risotto de calabaza',
  'Arroz primavera',
  'Paella',
  'Guiso de arroz',
  // Guisos, sopas y cuchara
  'Guiso de lentejas',
  'Guiso de garbanzos',
  'Guiso de fideos',
  'Guiso de porotos',
  'Locro',
  'Carbonada',
  'Puchero',
  'Estofado de carne',
  'Sopa de calabaza',
  'Sopa de verduras',
  'Sopa de pollo',
  'Sopa de lentejas',
  'Sopa crema de zapallo',
  'Sopa crema de choclo',
  'Sopa de cebolla',
  'Caldo de verduras',
  'Polenta con tuco',
  'Polenta con queso',
  'Humita en olla',
  'Ajiaco',
  // Verduras y livianos
  'Tortilla de papas',
  'Tortilla de verduras',
  'Tortilla de espinaca',
  'Revuelto gramajo',
  'Revuelto de zapallitos',
  'Budín de zapallitos',
  'Budín de espinaca',
  'Zapallitos rellenos',
  'Berenjenas rellenas',
  'Morrones rellenos',
  'Tomates rellenos',
  'Papas rellenas',
  'Croquetas de verdura',
  'Buñuelos de acelga',
  'Souflé de verduras',
  'Calabaza rellena',
  'Verduras al horno',
  'Ratatouille',
  'Wok de verduras',
  'Salteado de verduras',
  'Ensalada César',
  'Ensalada de quinoa',
  'Ensalada de lentejas',
  'Ensalada de garbanzos',
  'Ensalada de pollo',
  'Ensalada rusa',
  'Ensalada de arroz',
  'Bowl de pollo y quinoa',
  'Bowl vegetariano',
  'Wraps de pollo',
  'Tacos de carne',
  'Burritos de pollo',
  'Fajitas de pollo',
  'Sándwich de pollo',
  'Tostado de jamón y queso',
  'Omelette de verduras',
  'Huevos revueltos con palta',
  'Tortilla de avena',
  // Desayunos y dulces
  'Panqueques de avena',
  'Panqueques de banana',
  'Avena con frutas',
  'Yogur con granola',
  'Licuado de banana',
  'Budín de banana',
  'Budín de naranja',
  'Muffins de avena',
  'Galletitas de avena',
  'Brownie saludable',
  'Torta de zanahoria',
  'Flan casero',
  'Arroz con leche',
  'Ensalada de frutas',
  'Crumble de manzana',
  'Panqueques con dulce de leche',
];

function normalize(s: string): string {
  return s
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9ñ ]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Fotos chicas que vienen con la app (las grandes las genera el servidor). */
export const DISH_PHOTOS: Record<string, number> = {
  'Tarta de pollo': require('../assets/dishes/tarta-de-pollo.jpg'),
  'Wok de verduras': require('../assets/dishes/wok-de-verduras.jpg'),
  'Milanesas de pollo al horno': require('../assets/dishes/milanesas-al-horno.jpg'),
  'Guiso de lentejas': require('../assets/dishes/guiso-de-lentejas.jpg'),
  'Omelette de verduras': require('../assets/dishes/omelette-de-verduras.jpg'),
  'Wraps de pollo': require('../assets/dishes/wraps-de-pollo.jpg'),
  'Fideos con brócoli': require('../assets/dishes/fideos-con-brocoli.jpg'),
  'Pollo al horno con verduras': require('../assets/dishes/pollo-al-horno-con-verduras.jpg'),
  'Bowl de pollo y quinoa': require('../assets/dishes/bowl-de-pollo-y-quinoa.jpg'),
  'Sopa de calabaza': require('../assets/dishes/sopa-de-calabaza.jpg'),
  Locro: require('../assets/dishes/locro.jpg'),
  Carbonada: require('../assets/dishes/carbonada.jpg'),
  'Ensalada César': require('../assets/dishes/ensalada-cesar.jpg'),
  'Ensalada de quinoa': require('../assets/dishes/ensalada-de-quinoa.jpg'),
  'Budín de zapallitos': require('../assets/dishes/budin-de-zapallitos.jpg'),
  'Merluza al horno': require('../assets/dishes/merluza-al-horno.jpg'),
};

/** Las mismas fotos recortadas sobre la comida, para las tarjetas de "Ideas para hoy". */
export const DISH_CLOSEUPS: Record<string, number> = {
  'Tarta de pollo': require('../assets/dishes/close/tarta-de-pollo.jpg'),
  'Wok de verduras': require('../assets/dishes/close/wok-de-verduras.jpg'),
  'Milanesas de pollo al horno': require('../assets/dishes/close/milanesas-al-horno.jpg'),
  'Guiso de lentejas': require('../assets/dishes/close/guiso-de-lentejas.jpg'),
  'Omelette de verduras': require('../assets/dishes/close/omelette-de-verduras.jpg'),
  'Wraps de pollo': require('../assets/dishes/close/wraps-de-pollo.jpg'),
  'Fideos con brócoli': require('../assets/dishes/close/fideos-con-brocoli.jpg'),
  'Pollo al horno con verduras': require('../assets/dishes/close/pollo-al-horno-con-verduras.jpg'),
  'Bowl de pollo y quinoa': require('../assets/dishes/close/bowl-de-pollo-y-quinoa.jpg'),
  'Sopa de calabaza': require('../assets/dishes/close/sopa-de-calabaza.jpg'),
  Locro: require('../assets/dishes/close/locro.jpg'),
  Carbonada: require('../assets/dishes/close/carbonada.jpg'),
  'Ensalada César': require('../assets/dishes/close/ensalada-cesar.jpg'),
  'Ensalada de quinoa': require('../assets/dishes/close/ensalada-de-quinoa.jpg'),
  'Budín de zapallitos': require('../assets/dishes/close/budin-de-zapallitos.jpg'),
  'Merluza al horno': require('../assets/dishes/close/merluza-al-horno.jpg'),
};

/** Ideas de la pantalla de inicio, por ganas. */
export const IDEA_GROUPS: { label: string; ideas: { name: string; meta: string }[] }[] = [
  {
    label: 'Rápidas',
    ideas: [
      { name: 'Wok de verduras', meta: '20 min · en una sartén' },
      { name: 'Omelette de verduras', meta: '15 min · con lo que haya' },
      { name: 'Wraps de pollo', meta: '20 min · para llevar' },
      { name: 'Fideos con brócoli', meta: '20 min · económico' },
    ],
  },
  {
    label: 'Con pollo',
    ideas: [
      { name: 'Tarta de pollo', meta: '45 min · clásica' },
      { name: 'Milanesas de pollo al horno', meta: '35 min · sin fritura' },
      { name: 'Pollo al horno con verduras', meta: '50 min · todo en una fuente' },
      { name: 'Bowl de pollo y quinoa', meta: '30 min · alto en proteína' },
    ],
  },
  {
    label: 'Para el frío',
    ideas: [
      { name: 'Guiso de lentejas', meta: '50 min · rinde mucho' },
      { name: 'Sopa de calabaza', meta: '35 min · cremosa' },
      { name: 'Locro', meta: '2 h · para el finde' },
      { name: 'Carbonada', meta: '1 h · con zapallo' },
    ],
  },
  {
    label: 'Livianas',
    ideas: [
      { name: 'Ensalada César', meta: '20 min · versión liviana' },
      { name: 'Ensalada de quinoa', meta: '25 min · fresca' },
      { name: 'Budín de zapallitos', meta: '45 min · al horno' },
      { name: 'Merluza al horno', meta: '30 min · pescado' },
    ],
  },
];

const INDEX = DISHES.map((name) => ({ name, key: normalize(name) }));

/**
 * Platos que coinciden con lo escrito, primero los que empiezan igual.
 * "tarta" -> "Tarta de pollo", "Tarta de jamón y queso"...; "pollo" -> todo lo que tiene pollo.
 */
export function suggestDishes(query: string, limit = 8): string[] {
  const q = normalize(query);
  if (!q) return [];
  const words = q.split(' ');
  const scored: { name: string; score: number }[] = [];
  for (const { name, key } of INDEX) {
    if (!words.every((w) => key.includes(w))) continue;
    const score = key.startsWith(q)
      ? 0
      : key.split(' ').some((w) => w.startsWith(words[0]))
        ? 1
        : 2;
    scored.push({ name, score });
  }
  return scored
    .sort((a, b) => a.score - b.score)
    .slice(0, limit)
    .map((s) => s.name);
}
