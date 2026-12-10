import type { ChainShoppingList, ShoppingItem, StoreInfo } from './api';

/** Lo que conviene comprar en una sucursal en el modo "lo más rata". */
export interface SplitStop {
  store: StoreInfo;
  items: ShoppingItem[];
  total: number;
}

export interface CheapestSplit {
  stops: SplitStop[];
  total: number;
  /** Lo que nadie tiene. */
  missing: string[];
  /** El súper que mejor sale yendo a uno solo: el que tiene más cosas, y el más barato. */
  bestSingle: ChainShoppingList | null;
  /** Cuánto se ahorra frente a ese súper, en lo que ese súper tiene. */
  savings: number;
  /** Lo que la lista partida consigue y ese súper no tiene. */
  extra: string[];
}

/**
 * Cada ingrediente en el súper donde está más barato.
 *
 * Usa las listas del modo "más barato" (en cada cadena ya está el producto más barato que
 * sirve) y, por ingrediente, se queda con el de menor costo entre todas. Lo que una cadena
 * consigue en otra sucursal va a esa sucursal. Con empate gana la sucursal que ya junta
 * más cosas, y si no la más cercana, para no sumar paradas de más.
 */
export function cheapestSplit(lists: ChainShoppingList[], have: Set<string>): CheapestSplit {
  const options = new Map<string, { item: ShoppingItem; store: StoreInfo }[]>();
  for (const list of lists) {
    for (const item of list.items) {
      if (have.has(item.ingredient)) continue;
      const store = item.other_store ?? list.store;
      const opts = options.get(item.ingredient) ?? [];
      opts.push({ item, store });
      options.set(item.ingredient, opts);
    }
  }

  // Primera pasada: lo más barato (y lo más cerca si empata).
  const cheapest = new Map<string, { item: ShoppingItem; store: StoreInfo }[]>();
  const load = new Map<string, number>();
  for (const [name, opts] of options) {
    const min = Math.min(...opts.map((o) => o.item.cost));
    const ties = opts
      .filter((o) => o.item.cost === min)
      .sort((a, b) => a.store.distance_km - b.store.distance_km);
    cheapest.set(name, ties);
    load.set(ties[0].store.store_id, (load.get(ties[0].store.store_id) ?? 0) + 1);
  }
  // Segunda pasada: los empates van a la parada que ya junta más cosas.
  const chosen = new Map<string, { item: ShoppingItem; store: StoreInfo }>();
  for (const [name, ties] of cheapest) {
    const pick = ties.reduce((a, b) =>
      (load.get(b.store.store_id) ?? 0) > (load.get(a.store.store_id) ?? 0) ? b : a,
    );
    chosen.set(name, pick);
  }

  const stops = new Map<string, SplitStop>();
  for (const { item, store } of chosen.values()) {
    const stop = stops.get(store.store_id) ?? { store, items: [], total: 0 };
    stop.items.push(item);
    stop.total += item.cost;
    stops.set(store.store_id, stop);
  }
  const sortedStops = [...stops.values()].sort(
    (a, b) => b.items.length - a.items.length || b.total - a.total,
  );
  const total = sortedStops.reduce((sum, s) => sum + s.total, 0);

  const allNames = new Set(lists.flatMap((l) => [...l.items.map((i) => i.ingredient), ...l.missing]));
  const missing = [...allNames].filter((n) => !have.has(n) && !chosen.has(n));

  // Contra el súper que mejor sale yendo a uno solo: el que tiene más cosas y, entre esos,
  // el más barato. El ahorro se cuenta sobre lo que ese súper tiene.
  const singles = lists
    .map((l) => {
      const items = l.items.filter((i) => !have.has(i.ingredient));
      return { list: l, items, total: items.reduce((s, i) => s + i.cost, 0) };
    })
    .filter((s) => s.items.length > 0)
    .sort((a, b) => b.items.length - a.items.length || a.total - b.total);
  const single = singles[0];
  let savings = 0;
  let extra: string[] = [];
  if (single) {
    const names = new Set(single.items.map((i) => i.ingredient));
    const same = [...chosen].filter(([n]) => names.has(n)).reduce((s, [, c]) => s + c.item.cost, 0);
    savings = Math.max(0, single.total - same);
    extra = [...chosen.keys()].filter((n) => !names.has(n));
  }

  return {
    stops: sortedStops,
    total,
    missing,
    bestSingle: single?.list ?? null,
    savings,
    extra,
  };
}
