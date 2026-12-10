import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { dishImageUrl } from '../api';
import { byDay, dayLabel, localDay, type Meal } from '../history';
import { colors, fonts } from '../theme';
import { BackButton, Photo } from '../ui';

const round = (n: number) => Math.round(n).toLocaleString('es-AR');

function DayTotals({ meals }: { meals: Meal[] }) {
  const withKcal = meals.filter((m) => m.kcal != null);
  if (withKcal.length === 0) return null;
  const kcal = withKcal.reduce((s, m) => s + (m.kcal ?? 0), 0);
  const protein = withKcal.reduce((s, m) => s + (m.protein_g ?? 0), 0);
  return (
    <Text style={styles.dayTotals}>
      {round(kcal)} kcal · {round(protein)} g proteína
    </Text>
  );
}

function MealRow({
  meal,
  onOpen,
  onRemove,
}: {
  meal: Meal;
  onOpen: () => void;
  onRemove: () => void;
}) {
  const time = new Date(meal.at).toLocaleTimeString('es-AR', {
    hour: '2-digit',
    minute: '2-digit',
  });
  return (
    <View style={styles.row}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Ver la receta de ${meal.title}`}
        onPress={onOpen}
        style={({ pressed }) => [styles.rowMain, pressed && { opacity: 0.7 }]}
      >
        <Photo uri={dishImageUrl(meal.dish)} size={48} label={meal.title} />
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={styles.mealTitle} numberOfLines={2}>
            {meal.title}
          </Text>
          <Text style={styles.mealSub}>
            {time}
            {meal.kcal != null ? ` · ${round(meal.kcal)} kcal` : ''}
            {meal.protein_g != null ? ` · ${round(meal.protein_g)} g prot.` : ''}
          </Text>
        </View>
      </Pressable>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Borrar ${meal.title} del historial`}
        onPress={onRemove}
        hitSlop={8}
        style={styles.remove}
      >
        <View style={[styles.xBar, { transform: [{ rotate: '45deg' }] }]} />
        <View style={[styles.xBar, { transform: [{ rotate: '-45deg' }] }]} />
      </Pressable>
    </View>
  );
}

export function HistoryScreen({
  meals,
  onBack,
  onOpen,
  onRemove,
}: {
  meals: Meal[];
  onBack: () => void;
  onOpen: (dish: string) => void;
  onRemove: (id: string) => void;
}) {
  const days = byDay(meals);
  const weekAgo = new Date();
  weekAgo.setDate(weekAgo.getDate() - 6);
  const thisWeek = meals.filter((m) => m.day >= localDay(weekAgo)).length;
  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      <View style={{ flexDirection: 'row' }}>
        <BackButton onPress={onBack} />
      </View>

      <View style={{ gap: 6 }}>
        <Text style={styles.title} accessibilityRole="header">
          Mi historial
        </Text>
        <Text style={styles.sub}>
          {meals.length === 0
            ? 'Todavía no anotaste nada.'
            : `${thisWeek} ${thisWeek === 1 ? 'comida' : 'comidas'} en los últimos 7 días`}
        </Text>
      </View>

      {meals.length === 0 && (
        <View style={styles.empty}>
          <Text style={styles.emptyText}>
            Cuando cocines algo, tocá “Hoy comí esto” en la receta y queda anotado acá, día por
            día, con sus calorías.
          </Text>
        </View>
      )}

      {days.map(({ day, meals: list }) => (
        <View key={day} style={{ gap: 8 }}>
          <View style={styles.dayHeader}>
            <Text style={styles.day}>{dayLabel(day)}</Text>
            <DayTotals meals={list} />
          </View>
          <View style={styles.card}>
            {list.map((m, idx) => (
              <View key={m.id} style={idx > 0 && styles.divider}>
                <MealRow meal={m} onOpen={() => onOpen(m.dish)} onRemove={() => onRemove(m.id)} />
              </View>
            ))}
          </View>
        </View>
      ))}

      {meals.length > 0 && (
        <Text style={styles.foot}>Las calorías son por porción. El historial queda en tu teléfono.</Text>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { paddingTop: 56, paddingHorizontal: 20, paddingBottom: 48, gap: 18 },
  title: {
    fontFamily: fonts.displayHeavy,
    fontSize: 42,
    lineHeight: 44,
    color: colors.ink,
  },
  sub: { fontFamily: fonts.regular, fontSize: 15, lineHeight: 20, color: colors.muted },
  empty: { backgroundColor: colors.card, borderRadius: 16, padding: 18 },
  emptyText: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 20, color: colors.muted },
  dayHeader: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between' },
  day: { fontFamily: fonts.displayHeavy, fontSize: 22, lineHeight: 26, color: colors.ink },
  dayTotals: { fontFamily: fonts.semibold, fontSize: 13, color: colors.green },
  card: { backgroundColor: colors.card, borderRadius: 16, paddingHorizontal: 12 },
  divider: { borderTopWidth: 1, borderTopColor: colors.line },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 10 },
  rowMain: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 12 },
  mealTitle: { fontFamily: fonts.semibold, fontSize: 15, color: colors.ink },
  mealSub: { fontFamily: fonts.regular, fontSize: 13, color: colors.muted },
  remove: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  xBar: {
    position: 'absolute',
    width: 14,
    height: 2,
    borderRadius: 1,
    backgroundColor: colors.faint,
  },
  foot: { fontFamily: fonts.regular, fontSize: 12, lineHeight: 16, color: colors.muted },
});
