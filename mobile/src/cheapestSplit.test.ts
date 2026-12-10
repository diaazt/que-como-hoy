// Correr con: npm test (usa el runner de Node, sin dependencias extra).
import assert from 'node:assert/strict';
import { test } from 'node:test';

import type { ChainShoppingList, ShoppingItem, StoreInfo } from './api';
import { cheapestSplit } from './cheapestSplit.ts';

const store = (id: string, chain: string, km: number): StoreInfo => ({
  store_id: id,
  chain,
  chain_name: chain,
  name: id,
  address: 'Calle 123',
  locality: 'CABA',
  distance_km: km,
  online: false,
});

const item = (ingredient: string, cost: number, other: StoreInfo | null = null): ShoppingItem => ({
  ingredient,
  product_id: '779',
  product: ingredient,
  brand: '',
  quantity: 1,
  unit_label: 'u',
  cost,
  promo_text: null,
  exact_quantity: true,
  health_score: 3,
  alternatives: 0,
  other_store: other,
});

const list = (s: StoreInfo, items: ShoppingItem[], missing: string[] = []): ChainShoppingList => ({
  store: s,
  items,
  missing,
  total: items.reduce((t, i) => t + i.cost, 0),
  avg_health: 3,
});

const coto = store('coto-1', 'Coto', 1);
const carrefour = store('carrefour-1', 'Carrefour', 2);
const dia = store('dia-1', 'Día', 0.5);
const diaLejos = store('dia-2', 'Día', 4);

const lists = [
  list(coto, [item('morrón', 100), item('pollo', 500), item('tapa', 300)]),
  list(carrefour, [item('morrón', 150), item('pollo', 450), item('tapa', 200)]),
  list(dia, [item('morrón', 100), item('queso', 90, diaLejos)], ['pollo', 'tapa']),
];

test('cada ingrediente va al súper donde está más barato', () => {
  const split = cheapestSplit(lists, new Set());
  const stops = split.stops.map((s) => [s.store.store_id, s.items.map((i) => i.ingredient)]);
  assert.deepEqual(stops, [
    ['carrefour-1', ['pollo', 'tapa']],
    ['dia-1', ['morrón']],
    ['dia-2', ['queso']],
  ]);
  assert.equal(split.total, 840);
  assert.deepEqual(split.missing, []);
});

test('compara contra el mejor súper único en lo que ese súper tiene', () => {
  const split = cheapestSplit(lists, new Set());
  assert.equal(split.bestSingle?.store.chain, 'Carrefour');
  assert.equal(split.savings, 50); // 800 en Carrefour contra 750 repartido
  assert.deepEqual(split.extra, ['queso']);
});

test('los empates van a la parada que ya junta más cosas', () => {
  const tie = [
    list(coto, [item('morrón', 100), item('pollo', 400), item('tapa', 200)]),
    list(dia, [item('morrón', 100)]),
  ];
  const split = cheapestSplit(tie, new Set());
  assert.equal(split.stops.length, 1);
  assert.equal(split.stops[0].store.store_id, 'coto-1');
});

test('lo que ya tenés no entra', () => {
  const split = cheapestSplit(lists, new Set(['queso', 'tapa']));
  assert.deepEqual(
    split.stops.flatMap((s) => s.items.map((i) => i.ingredient)).sort(),
    ['morrón', 'pollo'],
  );
  assert.equal(split.total, 550);
});

test('lo que no tiene nadie queda como faltante', () => {
  const split = cheapestSplit([list(coto, [item('pollo', 500)], ['ricota'])], new Set());
  assert.deepEqual(split.missing, ['ricota']);
});
