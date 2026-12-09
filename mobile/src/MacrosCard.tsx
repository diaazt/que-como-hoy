import { StyleSheet, Text, View } from 'react-native';

import type { NutritionResponse } from './api';

const fmt = (n: number) => Math.round(n).toLocaleString('es-AR');

export function MacrosCard({ data }: { data: NutritionResponse }) {
  const m = data.per_serving;
  const cells = [
    { label: 'kcal', value: fmt(m.kcal) },
    { label: 'proteínas', value: `${fmt(m.protein_g)} g` },
    { label: 'carbohidratos', value: `${fmt(m.carbs_g)} g` },
    { label: 'grasas', value: `${fmt(m.fat_g)} g` },
    { label: 'fibra', value: `${fmt(m.fiber_g)} g` },
  ];
  return (
    <View style={styles.card}>
      <Text style={styles.title}>Por porción</Text>
      <View style={styles.row}>
        {cells.map((c) => (
          <View key={c.label} style={styles.cell}>
            <Text style={styles.value}>{c.value}</Text>
            <Text style={styles.label}>{c.label}</Text>
          </View>
        ))}
      </View>
      {data.unmatched.length > 0 && (
        <Text style={styles.note}>Sin calcular: {data.unmatched.join(', ')}</Text>
      )}
      <Text style={styles.note}>Fuente: {data.source}. Valores aproximados.</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: '#f2f7f2', borderRadius: 12, padding: 12, marginTop: 16 },
  title: { fontWeight: '700', marginBottom: 8 },
  row: { flexDirection: 'row', justifyContent: 'space-between' },
  cell: { alignItems: 'center', flex: 1 },
  value: { fontSize: 17, fontWeight: '700' },
  label: { fontSize: 12, color: '#555' },
  note: { fontSize: 12, color: '#666', marginTop: 8 },
});
