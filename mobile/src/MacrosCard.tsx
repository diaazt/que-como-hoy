import { StyleSheet, Text, View } from 'react-native';

import type { NutritionResponse } from './api';
import { colors, fonts } from './theme';

const fmt = (n: number) => Math.round(n).toLocaleString('es-AR');

/** Calorías y macros por porción en una fila; la fibra va abajo, en la nota. */
export function MacrosCard({ data }: { data: NutritionResponse }) {
  const m = data.per_serving;
  const cells = [
    { label: 'kcal', value: fmt(m.kcal) },
    { label: 'proteínas', value: `${fmt(m.protein_g)} g` },
    { label: 'carbos', value: `${fmt(m.carbs_g)} g` },
    { label: 'grasas', value: `${fmt(m.fat_g)} g` },
  ];
  return (
    <View style={{ gap: 8 }}>
      <View
        style={styles.card}
        accessible
        accessibilityLabel={`Por porción: ${cells.map((c) => `${c.value} ${c.label}`).join(', ')}`}
      >
        {cells.map((c, i) => (
          <View key={c.label} style={[styles.cell, i > 0 && styles.cellDivider]}>
            <Text style={styles.value}>{c.value}</Text>
            <Text style={styles.label}>{c.label}</Text>
          </View>
        ))}
      </View>
      <Text style={styles.note}>
        Por porción · {fmt(m.fiber_g)} g de fibra
        {data.unmatched.length > 0 ? ` · no incluye: ${data.unmatched.join(', ')}` : ''}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    flexDirection: 'row',
    backgroundColor: colors.card,
    borderRadius: 16,
    paddingVertical: 12,
  },
  cell: { flex: 1, paddingHorizontal: 10, gap: 2 },
  cellDivider: { borderLeftWidth: 1, borderLeftColor: colors.line },
  value: {
    fontFamily: fonts.displayHeavy,
    fontSize: 24,
    lineHeight: 28,
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  label: { fontFamily: fonts.regular, fontSize: 12, color: colors.muted },
  note: { fontFamily: fonts.regular, fontSize: 12, color: colors.muted },
});
