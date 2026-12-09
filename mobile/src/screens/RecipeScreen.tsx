import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';

import type { Ingredient, NutritionResponse, Recipe } from '../api';
import { MacrosCard } from '../MacrosCard';
import { colors, fonts } from '../theme';
import { Chip, PrimaryButton, RoundButton } from '../ui';

function formatQuantity(i: Ingredient): string {
  if (i.unit === 'unidad') return `${i.quantity} u.`;
  if (i.quantity >= 1000) return `${i.quantity / 1000} ${i.unit === 'g' ? 'kg' : 'l'}`;
  return `${i.quantity} ${i.unit}`;
}

export function RecipeScreen({
  recipe,
  nutrition,
  nutritionLoading,
  onBack,
  onShop,
}: {
  recipe: Recipe;
  nutrition: NutritionResponse | null;
  nutritionLoading: boolean;
  onBack: () => void;
  onShop: () => void;
}) {
  const kcal = nutrition ? Math.round(nutrition.per_serving.kcal) : null;
  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={{ paddingBottom: 120 }}>
        <View style={styles.hero}>
          <View style={styles.heroTop}>
            <RoundButton label="Volver" glyph="‹" onPress={onBack} />
          </View>
          {kcal != null && (
            <View style={styles.kcalPill}>
              <Text style={styles.kcalPillText}>
                {kcal} kcal <Text style={styles.kcalPillSoft}>/ porción</Text>
              </Text>
            </View>
          )}
        </View>

        <View style={styles.body}>
          <View style={{ gap: 10 }}>
            <Text style={styles.title} accessibilityRole="header">
              {recipe.title}, <Text style={styles.titleSoft}>{recipe.servings} porciones</Text>
            </Text>
            <View style={styles.chips}>
              <Chip>{recipe.prep_minutes} min</Chip>
              <Chip>{recipe.ingredients.length} ingredientes</Chip>
              <Chip tone="green">Versión más sana</Chip>
            </View>
          </View>

          {nutrition ? (
            <MacrosCard data={nutrition} />
          ) : (
            nutritionLoading && <ActivityIndicator color={colors.orangeText} />
          )}

          {recipe.healthy_changes.length > 0 && (
            <View style={{ gap: 8 }}>
              <Text style={styles.h2} accessibilityRole="header">
                Por qué es más sana
              </Text>
              {recipe.healthy_changes.map((c) => (
                <View key={c} style={styles.bulletRow}>
                  <Text style={styles.check}>✓</Text>
                  <Text style={styles.bulletText}>{c}</Text>
                </View>
              ))}
            </View>
          )}

          <View>
            <Text style={styles.h2} accessibilityRole="header">
              Ingredientes
            </Text>
            {recipe.ingredients.map((i) => (
              <View key={i.name} style={styles.ingRow}>
                <Text style={styles.ingName}>{i.name}</Text>
                <View style={styles.ingRight}>
                  {i.pantry_staple && <Chip>en casa</Chip>}
                  <Text style={styles.ingQty}>{formatQuantity(i)}</Text>
                </View>
              </View>
            ))}
          </View>

          <View style={{ gap: 10 }}>
            <Text style={styles.h2} accessibilityRole="header">
              Paso a paso
            </Text>
            {recipe.steps.map((s, idx) => (
              <View key={idx} style={styles.stepRow}>
                <Text style={styles.stepNum}>{idx + 1}</Text>
                <Text style={styles.bulletText}>{s}</Text>
              </View>
            ))}
          </View>
        </View>
      </ScrollView>

      <View style={styles.footer}>
        <PrimaryButton label="Armar lista de compras" onPress={onShop} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.card },
  hero: { height: 240, backgroundColor: colors.tile, justifyContent: 'space-between' },
  heroTop: { paddingTop: 56, paddingHorizontal: 16, flexDirection: 'row' },
  kcalPill: {
    alignSelf: 'flex-end',
    margin: 16,
    backgroundColor: 'rgba(255,255,255,0.92)',
    borderRadius: 999,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  kcalPillText: { fontFamily: fonts.semibold, fontSize: 13, color: colors.ink },
  kcalPillSoft: { fontFamily: fonts.regular, color: colors.muted },
  body: { paddingHorizontal: 24, paddingTop: 22, gap: 22 },
  title: { fontFamily: fonts.serif, fontSize: 38, lineHeight: 40, color: colors.ink },
  titleSoft: { color: colors.faint },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  h2: { fontFamily: fonts.serif, fontSize: 24, color: colors.ink, marginBottom: 4 },
  bulletRow: { flexDirection: 'row', gap: 10 },
  check: { fontFamily: fonts.semibold, fontSize: 14, color: '#3F8A4C', lineHeight: 20 },
  bulletText: { flex: 1, fontFamily: fonts.regular, fontSize: 14, lineHeight: 20, color: '#3A322C' },
  ingRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 10,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
    gap: 8,
  },
  ingName: { flex: 1, fontFamily: fonts.regular, fontSize: 15, color: colors.ink },
  ingRight: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  ingQty: { fontFamily: fonts.medium, fontSize: 14, color: colors.muted },
  stepRow: { flexDirection: 'row', gap: 12 },
  stepNum: {
    width: 24,
    height: 24,
    borderRadius: 12,
    backgroundColor: colors.chip,
    textAlign: 'center',
    lineHeight: 24,
    fontFamily: fonts.semibold,
    fontSize: 12,
    color: colors.orangeText,
    overflow: 'hidden',
  },
  footer: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: 24,
    paddingTop: 14,
    paddingBottom: 30,
    backgroundColor: colors.card,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
});
