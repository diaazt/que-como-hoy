import { StyleSheet, Text, View } from 'react-native';

import type { NutritionResponse } from './api';
import { colors, fonts } from './theme';

const fmt = (n: number) => Math.round(n).toLocaleString('es-AR');

const MACRO_COLORS = {
  protein: '#E07B2E',
  carbs: '#F2B37A',
  fat: '#E9CDB2',
  fiber: '#7DB487',
};

export function MacrosCard({ data }: { data: NutritionResponse }) {
  const m = data.per_serving;
  // Reparto de calorías: 4 kcal/g proteínas y carbohidratos, 9 kcal/g grasas.
  const split = [
    { key: 'protein', kcal: m.protein_g * 4, color: MACRO_COLORS.protein },
    { key: 'carbs', kcal: m.carbs_g * 4, color: MACRO_COLORS.carbs },
    { key: 'fat', kcal: m.fat_g * 9, color: MACRO_COLORS.fat },
  ].filter((s) => s.kcal > 0);
  const cells = [
    { label: 'Proteínas', value: `${fmt(m.protein_g)} g`, color: MACRO_COLORS.protein },
    { label: 'Carbohidratos', value: `${fmt(m.carbs_g)} g`, color: MACRO_COLORS.carbs },
    { label: 'Grasas', value: `${fmt(m.fat_g)} g`, color: MACRO_COLORS.fat },
    { label: 'Fibra', value: `${fmt(m.fiber_g)} g`, color: MACRO_COLORS.fiber },
  ];
  return (
    <View style={styles.card}>
      <View style={styles.header}>
        <Text style={styles.title}>Macros por porción</Text>
        <Text style={styles.small}>fuente USDA</Text>
      </View>
      <View style={styles.kcalRow}>
        <Text style={styles.kcal}>{fmt(m.kcal)}</Text>
        <Text style={styles.kcalUnit}>kcal</Text>
      </View>
      {split.length > 0 && (
        <View style={styles.bar}>
          {split.map((s) => (
            <View key={s.key} style={{ flex: s.kcal, backgroundColor: s.color }} />
          ))}
        </View>
      )}
      <View style={styles.grid}>
        {cells.map((c) => (
          <View key={c.label} style={styles.cell}>
            <View style={styles.cellLabelRow}>
              <View style={[styles.swatch, { backgroundColor: c.color }]} />
              <Text style={styles.small}>{c.label}</Text>
            </View>
            <Text style={styles.value}>{c.value}</Text>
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
  card: { backgroundColor: colors.bg, borderRadius: 20, padding: 18, gap: 12 },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' },
  title: { fontFamily: fonts.serif, fontSize: 22, color: colors.ink },
  small: { fontFamily: fonts.regular, fontSize: 12, color: colors.muted },
  kcalRow: { flexDirection: 'row', alignItems: 'baseline', gap: 6 },
  kcal: { fontFamily: fonts.serif, fontSize: 44, lineHeight: 48, color: colors.ink },
  kcalUnit: { fontFamily: fonts.medium, fontSize: 14, color: colors.muted },
  bar: { flexDirection: 'row', height: 10, borderRadius: 5, overflow: 'hidden' },
  grid: { flexDirection: 'row', flexWrap: 'wrap', rowGap: 10 },
  cell: { width: '50%', gap: 2 },
  cellLabelRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  swatch: { width: 8, height: 8, borderRadius: 4 },
  value: { fontFamily: fonts.semibold, fontSize: 17, color: colors.ink },
  note: { fontFamily: fonts.regular, fontSize: 12, color: colors.muted },
});
