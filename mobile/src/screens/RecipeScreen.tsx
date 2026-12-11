import { useState } from 'react';
import {
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { dishImageUrl, productImageUrl, type NutritionResponse, type RecipeDraft } from '../api';
import { DISH_PHOTOS } from '../dishes';
import { buyAmount, persons, portions, useAmount } from '../format';
import { MacrosCard } from '../MacrosCard';
import { Bone, IngredientRowSkeleton, IngredientsSkeleton, MacrosSkeleton, StepsSkeleton } from '../Skeleton';
import { colors, fonts } from '../theme';
import { BackButton, Chip, Photo, PrimaryButton } from '../ui';

export function RecipeScreen({
  dish,
  recipe,
  done,
  nutrition,
  nutritionLoading,
  have,
  onToggleHave,
  onBack,
  onShop,
  eaten,
  onAte,
}: {
  /** Lo que pidió el usuario: con eso se busca la foto, antes de que llegue la receta. */
  dish: string;
  recipe: RecipeDraft;
  /** false mientras la receta se sigue escribiendo. */
  done: boolean;
  nutrition: NutritionResponse | null;
  nutritionLoading: boolean;
  /** Ingredientes que el usuario ya tiene en casa: no van a la lista de compras. */
  have: Set<string>;
  onToggleHave: (name: string) => void;
  onBack: () => void;
  onShop: () => void;
  /** Ya se anotó hoy en el historial. */
  eaten: boolean;
  onAte: () => void;
}) {
  const [photoLoaded, setPhotoLoaded] = useState(false);
  // La foto grande la da el servidor; la chica de la app (si hay) se ve mientras carga.
  const photo = { uri: dishImageUrl(dish) };
  const preview = DISH_PHOTOS[dish];
  const ingredients = recipe.ingredients ?? [];
  const steps = recipe.steps ?? [];
  const changes = recipe.healthy_changes ?? [];
  // La lista de ingredientes está cerrada cuando el modelo empezó con los pasos.
  const ingredientsReady = done || recipe.steps !== undefined;
  const toBuy = ingredients.filter((i) => !have.has(i.name)).length;
  // Una tarta entera rinde 4 aunque coma uno: lo que sobra queda para otra comida.
  const leftover = done && recipe.people ? Math.max(0, (recipe.servings ?? 0) - recipe.people) : 0;
  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={{ paddingBottom: 120 }}>
        <View style={styles.hero}>
          <Image
            source={photo}
            style={[StyleSheet.absoluteFill, { opacity: photoLoaded ? 1 : 0 }]}
            onLoad={() => setPhotoLoaded(true)}
            accessibilityIgnoresInvertColors
          />
          {!photoLoaded && preview != null && (
            <Image source={preview} style={StyleSheet.absoluteFill} blurRadius={2} />
          )}
          {!photoLoaded && preview == null && (
            <Bone height="100%" radius={0} style={StyleSheet.absoluteFill} />
          )}
          <View style={styles.heroTop}>
            <BackButton onPress={onBack} floating />
          </View>
        </View>

        <View style={styles.body}>
          <View style={{ gap: 10 }}>
            <Text style={styles.title} accessibilityRole="header">
              {recipe.title}
            </Text>
            <View style={styles.chips}>
              <Chip tone="white">Para {persons(recipe.people ?? recipe.servings ?? 1)}</Chip>
              {!!recipe.makes && <Chip tone="white">Rinde {recipe.makes}</Chip>}
              {leftover > 0 && <Chip tone="white">Te sobran {portions(leftover)}</Chip>}
              {recipe.prep_minutes != null && <Chip tone="white">{recipe.prep_minutes} min</Chip>}
              <Chip tone="green">Versión más sana</Chip>
            </View>
            {done && (
              <Pressable
                accessibilityRole="button"
                accessibilityState={{ disabled: eaten }}
                accessibilityHint="La anota en tu historial de hoy"
                onPress={onAte}
                disabled={eaten}
                style={({ pressed }) => [
                  styles.ateBtn,
                  eaten && styles.ateBtnDone,
                  pressed && { opacity: 0.7 },
                ]}
              >
                <Text style={[styles.ateText, eaten && styles.ateTextDone]}>
                  {eaten ? 'Anotada en tu historial de hoy' : 'Hoy comí esto'}
                </Text>
              </Pressable>
            )}
            {!done && (
              <View style={styles.writing}>
                <Text style={styles.hint}>
                  {ingredients.length === 0
                    ? 'Pensando la receta…'
                    : ingredientsReady
                      ? 'Escribiendo el paso a paso…'
                      : 'Eligiendo ingredientes…'}
                </Text>
              </View>
            )}
          </View>

          {nutrition ? (
            <MacrosCard data={nutrition} />
          ) : (
            // Antes de los ingredientes todavía no se pidieron los macros, pero van a venir.
            (nutritionLoading || !ingredientsReady) && <MacrosSkeleton />
          )}

          {changes.length > 0 && (
            <View style={{ gap: 8 }}>
              <Text style={styles.h2} accessibilityRole="header">
                Por qué es más sana
              </Text>
              {changes.map((c) => (
                <View key={c} style={styles.bulletRow}>
                  <View style={styles.check} />
                  <Text style={styles.bulletText}>{c}</Text>
                </View>
              ))}
            </View>
          )}

          {(ingredients.length > 0 || !ingredientsReady) && (
            <View>
              <Text style={styles.h2} accessibilityRole="header">
                Ingredientes
              </Text>
              <Text style={styles.hint}>
                {ingredientsReady
                  ? 'Tocá lo que ya tenés en casa y no lo sumamos a la compra.'
                  : 'Llegando…'}
              </Text>
              {ingredients.length === 0 ? (
                <IngredientsSkeleton />
              ) : (
              <View style={styles.list}>
              {ingredients.map((i, idx) => {
                const owned = have.has(i.name);
                const used = useAmount(i);
                const buy = buyAmount(i);
                return (
                  <Pressable
                    key={i.name}
                    accessibilityRole="checkbox"
                    accessibilityState={{ checked: owned, disabled: !ingredientsReady }}
                    accessibilityLabel={`${i.name}: usás ${used}, comprás ${buy}. Ya lo tengo`}
                    onPress={() => onToggleHave(i.name)}
                    disabled={!ingredientsReady}
                    style={[styles.ingRow, idx > 0 && styles.ingDivider]}
                  >
                    {owned ? (
                      <View style={styles.photoOff} />
                    ) : (
                      <Photo uri={productImageUrl(i.name)} size={46} label={i.name} />
                    )}
                    <View style={{ flex: 1, gap: 2 }}>
                      <Text style={[styles.ingName, owned && styles.owned]}>{i.name}</Text>
                      <Text style={styles.ingQty}>
                        Usás <Text style={owned ? undefined : styles.qtyStrong}>{used}</Text>
                        {owned ? '' : ` · comprás ${buy}`}
                      </Text>
                    </View>
                    <View style={[styles.have, owned && styles.haveOn]}>
                      <Text style={[styles.haveText, owned && styles.haveTextOn]}>
                        Ya lo tengo
                      </Text>
                    </View>
                  </Pressable>
                );
              })}
              {!ingredientsReady && <IngredientRowSkeleton divider />}
              </View>
              )}
            </View>
          )}
          {(steps.length > 0 || (ingredientsReady && !done)) && (
            <View style={{ gap: 10 }}>
              <Text style={styles.h2} accessibilityRole="header">
                Paso a paso
              </Text>
              {steps.map((s, idx) => (
                <View key={idx} style={styles.stepRow}>
                  <View style={styles.stepNum}>
                    <Text style={styles.stepNumText}>{idx + 1}</Text>
                  </View>
                  <Text style={styles.bulletText}>{s}</Text>
                </View>
              ))}
              {!done && <StepsSkeleton rows={steps.length === 0 ? 3 : 1} />}
            </View>
          )}
        </View>
      </ScrollView>

      <View style={styles.footer}>
        <PrimaryButton
          label={
            !ingredientsReady
              ? 'Armando la lista…'
              : toBuy === 0
                ? 'Ya tenés todo'
                : `Armar lista de compras (${toBuy} ${toBuy === 1 ? 'producto' : 'productos'})`
          }
          onPress={onShop}
          disabled={!ingredientsReady || toBuy === 0}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  ateBtn: {
    alignSelf: 'flex-start',
    minHeight: 40,
    justifyContent: 'center',
    paddingHorizontal: 14,
    borderRadius: 10,
    borderWidth: 1.5,
    borderColor: colors.ink,
  },
  ateBtnDone: { borderColor: colors.greenSoft, backgroundColor: colors.greenSoft },
  ateText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  ateTextDone: { color: colors.green },
  screen: { flex: 1, backgroundColor: colors.bg },
  hero: {
    height: 320,
    backgroundColor: colors.card,
    overflow: 'hidden',
  },
  heroTop: { paddingTop: 56, paddingHorizontal: 16, flexDirection: 'row' },
  body: {
    marginTop: -24,
    backgroundColor: colors.bg,
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    paddingHorizontal: 20,
    paddingTop: 22,
    gap: 24,
  },
  title: {
    fontFamily: fonts.displayHeavy,
    fontSize: 38,
    lineHeight: 40,
    color: colors.ink,
  },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  h2: {
    fontFamily: fonts.displayHeavy,
    fontSize: 28,
    lineHeight: 32,
    color: colors.ink,
    marginBottom: 2,
  },
  bulletRow: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  check: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: colors.greenDot,
    marginTop: 7,
  },
  bulletText: {
    flex: 1,
    fontFamily: fonts.regular,
    fontSize: 15,
    lineHeight: 22,
    color: colors.ink,
  },
  list: { backgroundColor: colors.card, borderRadius: 16, paddingHorizontal: 12, marginTop: 8 },
  ingRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 10,
    gap: 12,
    minHeight: 56,
  },
  ingDivider: { borderTopWidth: 1, borderTopColor: colors.line },
  ingName: { fontFamily: fonts.semibold, fontSize: 16, color: colors.ink },
  ingQty: { fontFamily: fonts.regular, fontSize: 14, color: colors.muted },
  qtyStrong: { fontFamily: fonts.semibold, color: colors.ink },
  owned: { color: colors.faint, textDecorationLine: 'line-through' },
  writing: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  hint: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 20, color: colors.muted },
  have: {
    borderRadius: 10,
    borderWidth: 1.5,
    borderColor: colors.border,
    paddingHorizontal: 10,
    minHeight: 36,
    justifyContent: 'center',
  },
  haveOn: { backgroundColor: colors.greenSoft, borderColor: colors.greenSoft },
  haveText: { fontFamily: fonts.semibold, fontSize: 13, color: colors.ink },
  haveTextOn: { color: colors.green },
  photoOff: { width: 46, height: 46, borderRadius: 10, backgroundColor: colors.chip },
  stepRow: { flexDirection: 'row', gap: 12 },
  stepNum: {
    width: 28,
    height: 28,
    borderRadius: 8,
    backgroundColor: colors.card,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepNumText: { fontFamily: fonts.displayHeavy, fontSize: 17, color: colors.ink },
  footer: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 30,
    backgroundColor: colors.bg,
  },
});
