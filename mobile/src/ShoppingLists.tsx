import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { ChainShoppingList, Mode, ShoppingResponse } from './api';

const MODES: { key: Mode; label: string }[] = [
  { key: 'cheapest', label: 'Más barato' },
  { key: 'balanced', label: 'Equilibrado' },
  { key: 'healthiest', label: 'Más sano' },
];

const health = (n: number) => `Salud ${n.toLocaleString('es-AR')}/5`;

const money = (n: number) =>
  `$${n.toLocaleString('es-AR', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;

function formatQty(q: number, unit: string) {
  return unit === 'kg' ? `${q.toLocaleString('es-AR')} kg` : `${q} u.`;
}

function ChainCard({ list, best }: { list: ChainShoppingList; best: boolean }) {
  const [open, setOpen] = useState(best);
  return (
    <View style={[styles.card, best && styles.bestCard]}>
      <Pressable onPress={() => setOpen(!open)}>
        <View style={styles.cardHeader}>
          <Text style={styles.chain}>
            {list.store.chain_name}
            {best ? '  ★ recomendado' : ''}
          </Text>
          <Text style={styles.total}>{money(list.total)}</Text>
        </View>
        <Text style={styles.store}>
          {list.store.address}, {list.store.locality} · {list.store.distance_km} km
          {list.avg_health != null ? ` · ${health(list.avg_health)}` : ''}
        </Text>
      </Pressable>
      {open && (
        <View style={{ marginTop: 8 }}>
          {list.items.map((item) => (
            <View key={item.ingredient} style={styles.item}>
              <View style={{ flex: 1 }}>
                <Text style={styles.product}>{item.product}</Text>
                <Text style={styles.detail}>
                  para {item.ingredient} · {formatQty(item.quantity, item.unit_label)}
                  {item.exact_quantity ? '' : ' (revisar cantidad)'} · {health(item.health_score)}
                </Text>
                {item.promo_text && <Text style={styles.promo}>{item.promo_text}</Text>}
                {item.other_store && (
                  <Text style={styles.otherStore}>
                    {item.other_store.online
                      ? 'Precio online (no está en tu sucursal)'
                      : `En otra sucursal: ${item.other_store.name}, ${item.other_store.address} · ${item.other_store.distance_km} km`}
                  </Text>
                )}
              </View>
              <Text style={styles.cost}>{money(item.cost)}</Text>
            </View>
          ))}
          {list.missing.length > 0 && (
            <Text style={styles.missing}>No encontramos: {list.missing.join(', ')}</Text>
          )}
        </View>
      )}
    </View>
  );
}

export function ShoppingLists({ data }: { data: ShoppingResponse }) {
  const [mode, setMode] = useState<Mode>('balanced');
  return (
    <View>
      <View style={styles.modes}>
        {MODES.map((m) => (
          <Pressable
            key={m.key}
            onPress={() => setMode(m.key)}
            style={[styles.modeButton, mode === m.key && styles.modeActive]}
          >
            <Text style={[styles.modeText, mode === m.key && styles.modeTextActive]}>
              {m.label}
            </Text>
          </Pressable>
        ))}
      </View>
      <Text style={styles.date}>Precios del {data.price_date} (datos de Precios Claros)</Text>
      {data.modes[mode].map((list, idx) => (
        <ChainCard key={`${mode}-${list.store.store_id}`} list={list} best={idx === 0} />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  modes: { flexDirection: 'row', gap: 6, marginBottom: 10 },
  modeButton: {
    flex: 1,
    borderWidth: 1,
    borderColor: '#2f7d32',
    borderRadius: 20,
    paddingVertical: 8,
    alignItems: 'center',
  },
  modeActive: { backgroundColor: '#2f7d32' },
  modeText: { color: '#2f7d32', fontWeight: '600' },
  modeTextActive: { color: '#fff' },
  date: { color: '#666', marginBottom: 8 },
  card: { borderWidth: 1, borderColor: '#ddd', borderRadius: 12, padding: 12, marginBottom: 10 },
  bestCard: { borderColor: '#2f7d32', borderWidth: 2 },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between' },
  chain: { fontSize: 17, fontWeight: '700' },
  total: { fontSize: 17, fontWeight: '700' },
  store: { color: '#666', marginTop: 2 },
  item: { flexDirection: 'row', paddingVertical: 6, gap: 8 },
  product: { fontSize: 15 },
  detail: { color: '#666', fontSize: 13 },
  promo: { color: '#2f7d32', fontSize: 13 },
  otherStore: { color: '#8a5a00', fontSize: 13 },
  cost: { fontSize: 15, fontWeight: '600' },
  missing: { color: '#b00020', marginTop: 6 },
});
