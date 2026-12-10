import { useState } from 'react';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import type { ChainShoppingList, Mode, ShoppingItem, ShoppingResponse, StoreInfo } from './api';
import { productImageUrl } from './api';
import { cheapestSplit } from './cheapestSplit';
import { colors, decimal, fonts, money } from './theme';
import { Chip, HealthDots, Photo, PriceTag } from './ui';

/** Los modos del backend más "lo más rata": cada cosa en el súper donde está más barata. */
type View_ = Mode | 'split';

const MODES: { key: View_; label: string; tag: string; hint: string }[] = [
  { key: 'cheapest', label: 'Más barato', tag: 'el más barato', hint: 'El total más bajo' },
  {
    key: 'balanced',
    label: 'Equilibrado',
    tag: 'precio y salud',
    hint: 'Paga un poco más si es bastante más sano',
  },
  { key: 'healthiest', label: 'Más sano', tag: 'el más sano', hint: 'Lo menos procesado' },
  {
    key: 'split',
    label: 'Lo más rata',
    tag: 'lo más rata',
    hint: 'Cada cosa en el súper donde está más barata',
  },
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
          <PriceTag value={item.cost} size="sm" />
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

/** Cómo llegar a la sucursal en Google Maps (abre la app si está instalada). */
function openMaps(store: StoreInfo) {
  const destination =
    store.lat != null && store.lon != null
      ? `${store.lat},${store.lon}`
      : `${store.chain_name} ${store.address}, ${store.locality}, Argentina`;
  void Linking.openURL(
    `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`,
  );
}

const distance = (km: number) => (km < 1 ? `${Math.round(km * 10) * 100} m` : `${decimal(km)} km`);

/** Dirección y distancia de la sucursal (o "Precio online"). */
function StoreLine({ store }: { store: StoreInfo }) {
  if (store.online) return <Text style={styles.store}>Precio online</Text>;
  return (
    <Text style={styles.store} numberOfLines={1}>
      {store.address} · {distance(store.distance_km)}
    </Text>
  );
}

/** Pie de la tarjeta: abrir/cerrar los productos y "cómo llegar". */
function CardFoot({
  store,
  count,
  open,
  onToggle,
}: {
  store: StoreInfo;
  count: number;
  open: boolean;
  onToggle: () => void;
}) {
  return (
    <View style={styles.cardFoot}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={onToggle}
        hitSlop={8}
        style={styles.footBtn}
      >
        <Text style={styles.footText}>
          {open
            ? 'Ocultar productos'
            : count === 1
              ? 'Ver el producto'
              : `Ver los ${count} productos`}
        </Text>
      </Pressable>
      {!store.online && (
        <Pressable
          accessibilityRole="link"
          accessibilityLabel={`Cómo llegar a ${store.chain_name}, ${store.address}`}
          onPress={() => openMaps(store)}
          hitSlop={8}
          style={styles.footBtn}
        >
          <Text style={styles.mapGo}>Cómo llegar</Text>
        </Pressable>
      )}
    </View>
  );
}

/** Modo "lo más rata": un resumen y una tarjeta por súper con lo que conviene comprar ahí. */
function SplitView({ lists, have }: { lists: ChainShoppingList[]; have: Set<string> }) {
  const split = cheapestSplit(lists, have);
  const [openId, setOpenId] = useState<string | null>(null);
  if (split.stops.length === 0) {
    return <Text style={styles.store}>No encontramos productos en las cadenas cercanas.</Text>;
  }
  const n = split.stops.length;
  return (
    <View style={{ gap: 12 }}>
      <View style={styles.card}>
        <View style={styles.cardHeader}>
          <Text style={[styles.chain, { flex: 1 }]}>
            {n === 1 ? 'Todo en un solo súper' : `Repartido en ${n} súpers`}
          </Text>
          <PriceTag value={split.total} label="Lo más rata" highlight />
        </View>
        {split.bestSingle && (
          <Text style={split.savings >= 1 ? styles.saving : styles.store}>
            {split.savings >= 1
              ? `Ahorrás ${money(split.savings)} frente a comprar todo en ${split.bestSingle.store.chain_name}`
              : `Comprando todo en ${split.bestSingle.store.chain_name} pagás lo mismo`}
            {split.extra.length > 0
              ? `, y además conseguís ${split.extra.join(', ')}, que ahí no hay.`
              : '.'}
          </Text>
        )}
        {split.missing.length > 0 && (
          <Text style={styles.missing}>No encontramos: {split.missing.join(', ')}</Text>
        )}
      </View>
      {split.stops.map((stop) => {
        const id = stop.store.store_id;
        const open = openId === id;
        const count = stop.items.length;
        return (
          <View key={id} style={styles.card}>
            <View style={styles.cardHeader}>
              <View style={{ flex: 1, gap: 3 }}>
                <Text style={styles.chain}>{stop.store.chain_name}</Text>
                <StoreLine store={stop.store} />
                <Text style={styles.detail} numberOfLines={open ? undefined : 2}>
                  {stop.items.map((i) => i.ingredient).join(', ')}
                </Text>
              </View>
              <PriceTag value={stop.total} />
            </View>
            <CardFoot
              store={stop.store}
              count={count}
              open={open}
              onToggle={() => setOpenId(open ? null : id)}
            />
            {open && (
              <View style={{ marginTop: 4 }}>
                {stop.items.map((item) => (
                  <ItemRow key={item.ingredient} item={{ ...item, other_store: null }} />
                ))}
              </View>
            )}
          </View>
        );
      })}
    </View>
  );
}

function ChainCard({
  list,
  tag,
  open,
  onToggle,
}: {
  list: ChainShoppingList;
  /** Etiqueta amarilla para la primera según el orden elegido ("el más barato"). */
  tag: string | null;
  open: boolean;
  onToggle: () => void;
}) {
  const store = list.store;
  return (
    <View style={styles.card}>
      <View style={styles.cardHeader}>
        <View style={{ flex: 1, gap: 3 }}>
          <Text style={styles.chain}>{store.chain_name}</Text>
          <StoreLine store={store} />
          <View style={[styles.badges, { marginTop: 4 }]}>
            <HealthPill value={list.avg_health} />
            {list.missing.length > 0 && (
              <Chip tone="warn">
                {list.missing.length === 1 ? 'Falta 1' : `Faltan ${list.missing.length}`}
              </Chip>
            )}
            {usesOtherStore(list) && <Chip tone="orange">Otra sucursal</Chip>}
            {usesOnline(list) && !store.online && <Chip tone="online">Precio online</Chip>}
          </View>
        </View>
        <PriceTag value={list.total} label={tag ?? undefined} highlight={tag != null} />
      </View>
      <CardFoot store={store} count={list.items.length} open={open} onToggle={onToggle} />
      {open && (
        <View style={{ marginTop: 4 }}>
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

export function ShoppingLists({
  data,
  have,
  complete = true,
}: {
  data: ShoppingResponse;
  have: Set<string>;
  /** False mientras siguen llegando cadenas: el "Recomendado" espera a tenerlas todas. */
  complete?: boolean;
}) {
  const [mode, setMode] = useState<View_>('balanced');
  const [sortOpen, setSortOpen] = useState(false);
  // De a una abierta; arrancan todas cerradas.
  const [openId, setOpenId] = useState<string | null>(null);
  const current = MODES.find((m) => m.key === mode)!;
  const lists = mode === 'split' ? [] : withoutOwned(data.modes[mode], have, mode);
  const chains = data.modes.cheapest.length;
  return (
    <View style={{ gap: 12 }}>
      <View style={styles.toolbar}>
        <Text style={styles.count}>
          {chains} {chains === 1 ? 'súper cerca' : 'súper cerca tuyo'}
        </Text>
        <Pressable
          accessibilityRole="button"
          accessibilityState={{ expanded: sortOpen }}
          accessibilityLabel={`Ordenar: ${current.label}`}
          onPress={() => setSortOpen(!sortOpen)}
          style={styles.sortBtn}
        >
          <Text style={styles.sortText}>
            Ordenar: <Text style={styles.sortValue}>{current.label}</Text>
          </Text>
        </Pressable>
      </View>
      {sortOpen && (
        <View style={styles.sortMenu} accessibilityRole="menu">
          {MODES.map((m) => {
            const active = m.key === mode;
            return (
              <Pressable
                key={m.key}
                accessibilityRole="menuitem"
                accessibilityState={{ selected: active }}
                onPress={() => {
                  setMode(m.key);
                  setSortOpen(false);
                }}
                style={({ pressed }) => [
                  styles.sortItem,
                  pressed && { backgroundColor: colors.bg },
                ]}
              >
                <View style={{ flex: 1 }}>
                  <Text style={[styles.sortItemText, active && styles.sortItemActive]}>
                    {m.label}
                  </Text>
                  <Text style={styles.sortItemHint}>{m.hint}</Text>
                </View>
                {active && <View style={styles.sortDot} />}
              </Pressable>
            );
          })}
        </View>
      )}

      {mode === 'split' && <SplitView lists={data.modes.cheapest} have={have} />}
      {mode !== 'split' && lists.length === 0 && (
        <Text style={styles.store}>No encontramos productos en las cadenas cercanas.</Text>
      )}
      {lists.map((list, idx) => {
        const id = list.store.store_id;
        return (
          <ChainCard
            key={id}
            list={list}
            tag={idx === 0 && complete ? current.tag : null}
            open={openId === id}
            onToggle={() => setOpenId(openId === id ? null : id)}
          />
        );
      })}

      <Text style={styles.foot}>
        Salud de 1 (ultraprocesado) a 5 (sin procesar).
        {lists.some(usesOnline) ? ' Los precios online son solo para uso personal.' : ''}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  toolbar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  count: { fontFamily: fonts.regular, fontSize: 14, color: colors.muted },
  sortBtn: {
    backgroundColor: colors.card,
    borderRadius: 10,
    paddingHorizontal: 12,
    minHeight: 40,
    justifyContent: 'center',
  },
  sortText: { fontFamily: fonts.regular, fontSize: 14, color: colors.muted },
  sortValue: { fontFamily: fonts.semibold, color: colors.ink },
  sortMenu: { backgroundColor: colors.card, borderRadius: 14, padding: 6 },
  sortItem: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    minHeight: 48,
  },
  sortItemText: { fontFamily: fonts.semibold, fontSize: 15, color: colors.ink },
  sortItemActive: { fontFamily: fonts.bold },
  sortItemHint: { fontFamily: fonts.regular, fontSize: 13, color: colors.muted, marginTop: 2 },
  sortDot: { width: 12, height: 12, borderRadius: 3, backgroundColor: colors.tag },
  card: { backgroundColor: colors.card, borderRadius: 16, padding: 16, paddingBottom: 6, gap: 10 },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    gap: 12,
  },
  cardFoot: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  footBtn: { minHeight: 44, justifyContent: 'center' },
  footText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  mapGo: {
    fontFamily: fonts.semibold,
    fontSize: 14,
    color: colors.ink,
    textDecorationLine: 'underline',
  },
  chain: { fontFamily: fonts.semibold, fontSize: 18, color: colors.ink },
  store: { fontFamily: fonts.regular, fontSize: 13, color: colors.muted },
  detail: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.muted },
  item: {
    flexDirection: 'row',
    paddingVertical: 11,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    gap: 12,
  },
  itemTop: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  product: { fontFamily: fonts.semibold, fontSize: 15, color: colors.ink },
  badges: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 },
  saving: { fontFamily: fonts.semibold, fontSize: 14, color: colors.green },
  missing: { fontFamily: fonts.regular, fontSize: 13, color: colors.warn, marginTop: 6 },
  foot: { fontFamily: fonts.regular, fontSize: 12, lineHeight: 17, color: colors.muted },
});
