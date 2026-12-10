import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { ChainShoppingList, Mode, ShoppingItem, ShoppingResponse } from './api';
import { colors, decimal, fonts, money } from './theme';
import { productImageUrl } from './api';
import { Chip, HealthDots, Photo } from './ui';

const MODES: { key: Mode; label: string; tag: string }[] = [
  { key: 'cheapest', label: 'Más barato', tag: 'Más barato' },
  { key: 'balanced', label: 'Equilibrado', tag: 'Equilibrado' },
  { key: 'healthiest', label: 'Más sano', tag: 'Más sano' },
];

function formatQty(q: number, unit: string) {
  return unit === 'kg' ? `${q.toLocaleString('es-AR')} kg` : `${q} u.`;
}

// Igual que backend/app/matching/select.py: cada punto de salud vale como pagar un 25 % más.
const HEALTH_POINT_VALUE = 0.25;

/** Saca lo que el usuario ya tiene, recalcula totales y vuelve a ordenar las cadenas. */
function withoutOwned(lists: ChainShoppingList[], have: Set<string>, mode: Mode) {
  const adjusted = lists.map((l) => {
    const items = l.items.filter((i) => !have.has(i.ingredient));
    return {
      ...l,
      items,
      missing: l.missing.filter((m) => !have.has(m)),
      total: items.reduce((sum, i) => sum + i.cost, 0),
      avg_health: items.length
        ? Math.round((items.reduce((sum, i) => sum + i.health_score, 0) / items.length) * 10) / 10
        : null,
    };
  });
  const cheapest = Math.min(...adjusted.map((l) => l.total).filter((t) => t > 0)) || 1;
  const rank = (l: ChainShoppingList): number[] => {
    const health = l.avg_health ?? 0;
    if (mode === 'cheapest') return [l.missing.length, l.total];
    if (mode === 'healthiest') return [l.missing.length, -health, l.total];
    return [l.missing.length, l.total / cheapest - HEALTH_POINT_VALUE * (health - 1), l.total];
  };
  return adjusted.sort((a, b) => {
    const ra = rank(a);
    const rb = rank(b);
    for (let k = 0; k < ra.length; k++) if (ra[k] !== rb[k]) return ra[k] - rb[k];
    return 0;
  });
}

const usesOtherStore = (l: ChainShoppingList) =>
  l.items.some((i) => i.other_store && !i.other_store.online);
const usesOnline = (l: ChainShoppingList) =>
  l.store.online || l.items.some((i) => i.other_store?.online);

function HealthPill({ value }: { value: number | null }) {
  if (value == null) return null;
  return <Chip tone="green">Salud {decimal(value)}/5</Chip>;
}

function ItemRow({ item }: { item: ShoppingItem }) {
  const other = item.other_store;
  return (
    <View style={styles.item}>
      <Photo
        uri={productImageUrl(item.ingredient, item.product_id)}
        size={56}
        label={item.product}
      />
      <View style={{ flex: 1, gap: 6 }}>
        <View style={styles.itemTop}>
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={styles.product}>{item.product}</Text>
            <Text style={styles.detail}>
              {item.brand ? `${item.brand} · ` : ''}
              {formatQty(item.quantity, item.unit_label)} · para {item.ingredient}
              {item.exact_quantity ? '' : ' (revisar cantidad)'}
            </Text>
          </View>
          <Text style={styles.cost}>{money(item.cost)}</Text>
        </View>
        <View style={styles.badges}>
          <HealthDots score={item.health_score} />
          {other && !other.online && (
            <Chip tone="orange">
              Otra sucursal · {other.address}, {decimal(other.distance_km)} km
            </Chip>
          )}
          {other?.online && <Chip tone="online">Precio online</Chip>}
          {item.promo_text && <Chip tone="promo">{item.promo_text}</Chip>}
        </View>
      </View>
    </View>
  );
}

function BestCard({ list, tag }: { list: ChainShoppingList; tag: string }) {
  return (
    <View style={styles.best}>
      <View style={styles.cardHeader}>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={styles.tag}>{tag}</Text>
          <Text style={styles.bestChain}>{list.store.chain_name}</Text>
          <Text style={styles.store}>
            {list.store.address} · {decimal(list.store.distance_km)} km
          </Text>
        </View>
        <View style={{ alignItems: 'flex-end', gap: 6 }}>
          <Text style={styles.bestTotal}>{money(list.total)}</Text>
          <HealthPill value={list.avg_health} />
        </View>
      </View>
      <View>
        {list.items.map((item) => (
          <ItemRow key={item.ingredient} item={item} />
        ))}
        {list.missing.length > 0 && (
          <Text style={styles.missing}>No encontramos: {list.missing.join(', ')}</Text>
        )}
      </View>
    </View>
  );
}

function ChainRow({ list }: { list: ChainShoppingList }) {
  const [open, setOpen] = useState(false);
  return (
    <View style={styles.row}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={styles.cardHeader}
      >
        <View style={{ flex: 1, gap: 5 }}>
          <Text style={styles.chain}>{list.store.chain_name}</Text>
          <Text style={styles.store}>
            {list.store.address} · {decimal(list.store.distance_km)} km
          </Text>
          <View style={styles.badges}>
            {list.missing.length > 0 && (
              <Chip tone="warn">
                {list.missing.length === 1 ? 'Falta 1' : `Faltan ${list.missing.length}`}
              </Chip>
            )}
            {usesOtherStore(list) && <Chip tone="orange">Otra sucursal</Chip>}
            {usesOnline(list) && <Chip tone="online">Precio online</Chip>}
          </View>
        </View>
        <View style={{ alignItems: 'flex-end', gap: 5 }}>
          <Text style={styles.rowTotal}>{money(list.total)}</Text>
          <HealthPill value={list.avg_health} />
        </View>
      </Pressable>
      {open && (
        <View style={{ marginTop: 6 }}>
          {list.items.map((item) => (
            <ItemRow key={item.ingredient} item={item} />
          ))}
          {list.missing.length > 0 && (
            <Text style={styles.missing}>No encontramos: {list.missing.join(', ')}</Text>
          )}
        </View>
      )}
    </View>
  );
}

export function ShoppingLists({ data, have }: { data: ShoppingResponse; have: Set<string> }) {
  const [mode, setMode] = useState<Mode>('balanced');
  const current = MODES.find((m) => m.key === mode)!;
  const [best, ...others] = withoutOwned(data.modes[mode], have, mode);
  return (
    <View style={{ gap: 18 }}>
      <View style={styles.segment} accessibilityRole="tablist">
        {MODES.map((m) => {
          const active = mode === m.key;
          return (
            <Pressable
              key={m.key}
              accessibilityRole="tab"
              accessibilityState={{ selected: active }}
              onPress={() => setMode(m.key)}
              style={[styles.segBtn, active && styles.segActive]}
            >
              <Text style={[styles.segText, active && styles.segTextActive]}>{m.label}</Text>
            </Pressable>
          );
        })}
      </View>

      {best ? (
        <BestCard key={`${mode}-${best.store.store_id}`} list={best} tag={current.tag} />
      ) : (
        <Text style={styles.store}>No encontramos productos en las cadenas cercanas.</Text>
      )}

      {others.length > 0 && (
        <View style={{ gap: 10 }}>
          <Text style={styles.h2} accessibilityRole="header">
            Otras cadenas
          </Text>
          {others.map((list) => (
            <ChainRow key={`${mode}-${list.store.store_id}`} list={list} />
          ))}
        </View>
      )}

      <Text style={styles.foot}>
        Salud de 1 (ultraprocesado) a 5 (sin procesar). Los precios online son solo para uso
        personal.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  segment: {
    flexDirection: 'row',
    gap: 4,
    backgroundColor: colors.segment,
    borderRadius: 14,
    padding: 4,
  },
  segBtn: {
    flex: 1,
    height: 44,
    borderRadius: 11,
    alignItems: 'center',
    justifyContent: 'center',
  },
  segActive: { backgroundColor: colors.orange },
  segText: { fontFamily: fonts.semibold, fontSize: 13, color: colors.muted },
  segTextActive: { color: colors.ink },
  best: { backgroundColor: colors.card, borderRadius: 22, padding: 18, gap: 8 },
  row: {
    backgroundColor: colors.card,
    borderRadius: 18,
    paddingHorizontal: 16,
    paddingVertical: 14,
  },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
  tag: {
    fontFamily: fonts.semibold,
    fontSize: 11,
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.orangeText,
  },
  bestChain: { fontFamily: fonts.serif, fontSize: 28, lineHeight: 30, color: colors.ink },
  bestTotal: { fontFamily: fonts.serif, fontSize: 30, lineHeight: 32, color: colors.ink },
  chain: { fontFamily: fonts.semibold, fontSize: 15, color: colors.ink },
  rowTotal: { fontFamily: fonts.serif, fontSize: 24, lineHeight: 26, color: colors.ink },
  store: { fontFamily: fonts.regular, fontSize: 12, color: colors.muted },
  item: {
    flexDirection: 'row',
    paddingVertical: 11,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    gap: 12,
  },
  itemTop: { flexDirection: 'row', gap: 10 },
  product: { fontFamily: fonts.medium, fontSize: 14, color: colors.ink },
  detail: { fontFamily: fonts.regular, fontSize: 12, color: colors.muted },
  cost: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  badges: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 },
  missing: { fontFamily: fonts.regular, fontSize: 12, color: colors.warn, marginTop: 6 },
  h2: { fontFamily: fonts.serif, fontSize: 26, color: colors.ink },
  foot: { fontFamily: fonts.regular, fontSize: 11, lineHeight: 16, color: colors.muted },
});
