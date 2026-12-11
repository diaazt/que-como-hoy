import { ScrollView, StyleSheet, Text, View } from 'react-native';

import type { Recipe, ShoppingResponse } from '../api';
import { PromosCard } from '../PromosCard';
import { ShoppingLists } from '../ShoppingLists';
import { ChainCardSkeleton, ChainCardsSkeleton } from '../Skeleton';
import { colors, fonts } from '../theme';
import { BackButton, PrimaryButton } from '../ui';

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
  const toBuy = recipe.ingredients.filter((i) => !have.has(i.name)).length;
  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      <View style={{ flexDirection: 'row' }}>
        <BackButton label="Volver a la receta" onPress={onBack} />
      </View>

      <View style={{ gap: 6 }}>
        <Text style={styles.title} accessibilityRole="header">
          Tu compra
        </Text>
        <Text style={styles.sub}>
          {recipe.title}
          {toBuy > 0 ? ` · ${toBuy} ${toBuy === 1 ? 'producto' : 'productos'}` : ''}
        </Text>
      </View>

      {loading && (
        <View style={styles.loading}>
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
      {loading && arrived === 0 && <ChainCardsSkeleton />}
      {shopping && arrived > 0 && (
        <ShoppingLists data={shopping} have={have} complete={!loading} />
      )}
      {/* Un lugar guardado para el próximo súper que llega. */}
      {loading && arrived > 0 && pending > 0 && <ChainCardSkeleton />}
      {shopping && arrived > 0 && <PromosCard lists={shopping.modes.cheapest} have={have} />}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { paddingTop: 56, paddingHorizontal: 20, paddingBottom: 48, gap: 16 },
  title: {
    fontFamily: fonts.displayHeavy,
    fontSize: 42,
    lineHeight: 44,
    color: colors.ink,
  },
  sub: { fontFamily: fonts.regular, fontSize: 15, lineHeight: 20, color: colors.muted },
  loading: { paddingVertical: 4 },
  error: { fontFamily: fonts.regular, color: colors.error },
});
