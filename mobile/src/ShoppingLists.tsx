import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { ChainShoppingList, ShoppingResponse } from './api';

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
            {best ? '  ★ más conveniente' : ''}
          </Text>
          <Text style={styles.total}>{money(list.total)}</Text>
        </View>
        <Text style={styles.store}>
          {list.store.address}, {list.store.locality} · {list.store.distance_km} km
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
                  {item.exact_quantity ? '' : ' (revisar cantidad)'}
                </Text>
                {item.promo_text && <Text style={styles.promo}>{item.promo_text}</Text>}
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
  return (
    <View>
      <Text style={styles.date}>Precios del {data.price_date} (datos de Precios Claros)</Text>
      {data.lists.map((list, idx) => (
        <ChainCard key={list.store.store_id} list={list} best={idx === 0} />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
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
  cost: { fontSize: 15, fontWeight: '600' },
  missing: { color: '#b00020', marginTop: 6 },
});
