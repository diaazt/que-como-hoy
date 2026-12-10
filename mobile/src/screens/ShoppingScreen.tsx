import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';

import type { Recipe, ShoppingResponse } from '../api';
import { PromosCard } from '../PromosCard';
import { ShoppingLists } from '../ShoppingLists';
import { colors, fonts } from '../theme';
import { PrimaryButton, RoundButton } from '../ui';

export function ShoppingScreen({
  recipe,
  have,
  shopping,
  loading,
  pending,
  error,
  onBack,
  onRetry,
}: {
  recipe: Recipe;
  have: Set<string>;
  shopping: ShoppingResponse | null;
  loading: boolean;
  pending: number;
  error: string | null;
  onBack: () => void;
  onRetry: () => void;
}) {
  const arrived = shopping?.modes.cheapest.length ?? 0;
  const pantry = recipe.ingredients.filter((i) => have.has(i.name)).map((i) => i.name);
  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      <View style={{ flexDirection: 'row' }}>
        <RoundButton label="Volver a la receta" glyph="‹" onPress={onBack} />
      </View>

      <View style={{ gap: 6 }}>
        <Text style={styles.title} accessibilityRole="header">
          Lista de compras, <Text style={styles.titleSoft}>{recipe.title.toLowerCase()}</Text>
        </Text>
        {shopping && (
          <Text style={styles.sub}>
            Precios SEPA del {shopping.price_date} · sucursales cerca tuyo
          </Text>
        )}
        {pantry.length > 0 && <Text style={styles.sub}>Ya tenés: {pantry.join(', ')}</Text>}
      </View>

      {loading && (
        <View style={styles.loading}>
          <ActivityIndicator color={colors.orangeText} />
          <Text style={styles.sub}>
            {arrived === 0
              ? 'Comparando precios en los súper cerca tuyo…'
              : `Faltan ${pending} ${pending === 1 ? 'súper' : 'súper más'}…`}
          </Text>
        </View>
      )}
      {error && (
        <View style={{ gap: 12 }}>
          <Text style={styles.error}>{error}</Text>
          <PrimaryButton label="Reintentar" onPress={onRetry} />
        </View>
      )}
      {shopping && arrived > 0 && (
        <ShoppingLists data={shopping} have={have} complete={!loading} />
      )}
      {shopping && arrived > 0 && <PromosCard lists={shopping.modes.cheapest} have={have} />}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { paddingTop: 56, paddingHorizontal: 20, paddingBottom: 48, gap: 18 },
  title: {
    fontFamily: fonts.bold,
    fontSize: 28,
    lineHeight: 34,
    letterSpacing: -0.5,
    color: colors.ink,
  },
  titleSoft: { color: colors.faint },
  sub: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.muted },
  loading: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 12 },
  error: { fontFamily: fonts.regular, color: colors.error },
});
