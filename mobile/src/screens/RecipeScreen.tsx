import { useState } from 'react';
import {
  ActivityIndicator,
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
import { colors, fonts } from '../theme';
import { Chip, Photo, PrimaryButton, RoundButton } from '../ui';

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
  const kcal = nutrition ? Math.round(nutrition.per_serving.kcal) : null;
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
            <View style={styles.photoWait}>
              <ActivityIndicator color={colors.orangeText} />
            </View>
          )}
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
              {recipe.title},{' '}
              <Text style={styles.titleSoft}>para {persons(recipe.people ?? recipe.servings ?? 1)}</Text>
            </Text>
            <View style={styles.chips}>
              {!!recipe.makes && <Chip>Rinde {recipe.makes}</Chip>}
              {leftover > 0 && <Chip>Te sobran {portions(leftover)}</Chip>}
              {recipe.prep_minutes != null && <Chip>{recipe.prep_minutes} min</Chip>}
              {ingredientsReady && <Chip>{ingredients.length} ingredientes</Chip>}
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
                  {eaten ? '✓ Anotada en tu historial de hoy' : '+ Hoy comí esto'}
                </Text>
              </Pressable>
            )}
            {!done && (
              <View style={styles.writing}>
                <ActivityIndicator size="small" color={colors.orangeText} />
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
            nutritionLoading && <ActivityIndicator color={colors.orangeText} />
          )}

          {changes.length > 0 && (
            <View style={{ gap: 8 }}>
              <Text style={styles.h2} accessibilityRole="header">
                Por qué es más sana
              </Text>
              {changes.map((c) => (
                <View key={c} style={styles.bulletRow}>
                  <Text style={styles.check}>✓</Text>
                  <Text style={styles.bulletText}>{c}</Text>
                </View>
              ))}
            </View>
          )}

          {ingredients.length > 0 && (
            <View>
              <Text style={styles.h2} accessibilityRole="header">
                Ingredientes
              </Text>
              <Text style={styles.hint}>
                {ingredientsReady
                  ? 'Tocá lo que ya tenés en casa y no lo sumamos a la compra.'
                  : 'Llegando…'}
              </Text>
              {ingredients.map((i) => {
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
                    style={styles.ingRow}
                  >
                    {owned ? (
                      <View style={styles.photoOff} />
                    ) : (
                      <Photo uri={productImageUrl(i.name)} size={44} label={i.name} />
                    )}
                    <View style={{ flex: 1, gap: 2 }}>
                      <Text style={[styles.ingName, owned && styles.owned]}>{i.name}</Text>
                      <Text style={styles.ingQty}>
                        Usás {used}
                        {owned ? '' : ` · Comprás ${buy}`}
                      </Text>
                    </View>
                    <View style={[styles.have, owned && styles.haveOn]}>
                      <Text style={[styles.haveText, owned && styles.haveTextOn]}>
                        {owned ? '✓ Ya lo tengo' : 'Ya lo tengo'}
                      </Text>
                    </View>
                  </Pressable>
                );
              })}
            </View>
          )}
          {steps.length > 0 && (
            <View style={{ gap: 10 }}>
              <Text style={styles.h2} accessibilityRole="header">
                Paso a paso
              </Text>
              {steps.map((s, idx) => (
                <View key={idx} style={styles.stepRow}>
                  <Text style={styles.stepNum}>{idx + 1}</Text>
                  <Text style={styles.bulletText}>{s}</Text>
                </View>
              ))}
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
    borderRadius: 999,
    borderWidth: 1,
    borderColor: colors.orangeBorder,
    backgroundColor: colors.orangeSoft,
  },
  ateBtnDone: { borderColor: colors.greenSoft, backgroundColor: colors.greenSoft },
  ateText: { fontFamily: fonts.semibold, fontSize: 13, color: colors.orangeText },
  ateTextDone: { color: colors.green },
  screen: { flex: 1, backgroundColor: colors.card },
  hero: {
    height: 320,
    backgroundColor: colors.tile,
    justifyContent: 'space-between',
    overflow: 'hidden',
  },
  photoWait: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
  },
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
  title: {
    fontFamily: fonts.bold,
    fontSize: 28,
    lineHeight: 34,
    letterSpacing: -0.5,
    color: colors.ink,
  },
  titleSoft: { color: colors.faint },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  h2: {
    fontFamily: fonts.bold,
    fontSize: 20,
    letterSpacing: -0.3,
    color: colors.ink,
    marginBottom: 4,
  },
  bulletRow: { flexDirection: 'row', gap: 10 },
  check: { fontFamily: fonts.semibold, fontSize: 14, color: '#3F8A4C', lineHeight: 20 },
  bulletText: {
    flex: 1,
    fontFamily: fonts.regular,
    fontSize: 14,
    lineHeight: 20,
    color: '#3A322C',
  },
  ingRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 10,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
    gap: 10,
    minHeight: 46,
  },
  ingName: { flex: 1, fontFamily: fonts.regular, fontSize: 15, color: colors.ink },
  ingQty: { fontFamily: fonts.medium, fontSize: 14, color: colors.muted },
  buyQty: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  owned: { color: colors.faint, textDecorationLine: 'line-through' },
  writing: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  hint: { fontFamily: fonts.regular, fontSize: 13, color: colors.muted, marginBottom: 4 },
  have: {
    borderRadius: 999,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  haveOn: { backgroundColor: colors.greenSoft, borderColor: colors.greenSoft },
  haveText: { fontFamily: fonts.medium, fontSize: 12, color: colors.muted },
  haveTextOn: { color: colors.green },
  photoOff: { width: 44, height: 44, borderRadius: 12, backgroundColor: colors.chip },
  box: {
    width: 22,
    height: 22,
    borderRadius: 6,
    borderWidth: 1.5,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  boxOn: { backgroundColor: colors.greenDot, borderColor: colors.greenDot },
  boxCheck: { color: '#FFFFFF', fontFamily: fonts.semibold, fontSize: 13, lineHeight: 16 },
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
