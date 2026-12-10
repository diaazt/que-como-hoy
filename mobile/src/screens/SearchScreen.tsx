import { useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { DISH_PHOTOS, suggestDishes } from '../dishes';
import { portions } from '../format';
import { colors, fonts } from '../theme';

const IDEAS = [
  { name: 'Tarta de pollo', meta: 'Clásica de siempre' },
  { name: 'Wok de verduras', meta: 'Lista en 20 min' },
  { name: 'Milanesas de pollo al horno', meta: 'Sin fritura' },
  { name: 'Guiso de lentejas', meta: 'Para el frío' },
];

const TINTS = ['#F3DFCB', '#E9E6D2', '#EFD9C9', '#E8DCCB', '#F6E3D1'];

/** "Tarta de pollo" con lo que coincide con lo escrito en naranja. */
function Highlighted({ name, query }: { name: string; query: string }) {
  const plain = (s: string) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  const q = plain(query.trim());
  const at = q ? plain(name).indexOf(q) : -1;
  if (at < 0) return <Text style={styles.suggestionText}>{name}</Text>;
  return (
    <Text style={styles.suggestionText}>
      {name.slice(0, at)}
      <Text style={styles.suggestionMatch}>{name.slice(at, at + q.length)}</Text>
      {name.slice(at + q.length)}
    </Text>
  );
}

function Thumb({ name, size }: { name: string; size: number }) {
  const photo = DISH_PHOTOS[name];
  const radius = size / 3.2;
  if (photo) {
    return <Image source={photo} style={{ width: size, height: size, borderRadius: radius }} />;
  }
  const tint = TINTS[name.length % TINTS.length];
  return (
    <View
      style={[
        styles.thumb,
        { width: size, height: size, borderRadius: radius, backgroundColor: tint },
      ]}
    >
      <Text style={[styles.thumbLetter, { fontSize: size * 0.5 }]}>{name[0]}</Text>
    </View>
  );
}

export function SearchScreen({
  dish,
  onChangeDish,
  servings,
  onChangeServings,
  onSearch,
  loading,
  error,
}: {
  dish: string;
  onChangeDish: (s: string) => void;
  servings: number;
  onChangeServings: (n: number) => void;
  onSearch: (dish?: string) => void;
  loading: boolean;
  error: string | null;
}) {
  const [focused, setFocused] = useState(false);
  const suggestions = focused && !loading ? suggestDishes(dish) : [];
  const exact = suggestions.some((s) => s.toLowerCase() === dish.trim().toLowerCase());
  const showSuggestions = suggestions.length > 0 && !exact;

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <Text style={styles.title} accessibilityRole="header">
        ¿Qué comés hoy? <Text style={styles.titleSoft}>Hagámosla fácil.</Text>
      </Text>

      <View style={[styles.searchBox, focused && styles.searchBoxFocused]}>
        <TextInput
          style={styles.input}
          placeholder="Ej: tarta de pollo"
          placeholderTextColor="#8A7C71"
          accessibilityLabel="Plato que querés cocinar"
          value={dish}
          onChangeText={onChangeDish}
          onSubmitEditing={() => onSearch()}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          autoCorrect={false}
          returnKeyType="search"
          editable={!loading}
        />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Buscar receta"
          onPress={() => onSearch()}
          disabled={loading}
          style={({ pressed }) => [styles.go, pressed && { opacity: 0.75 }]}
        >
          {loading ? (
            <ActivityIndicator color={colors.ink} />
          ) : (
            <Text style={styles.goGlyph}>→</Text>
          )}
        </Pressable>
      </View>

      {showSuggestions && (
        <View style={styles.suggestions} accessibilityRole="list">
          <Text style={styles.suggestionsLabel}>¿Alguno de estos?</Text>
          {suggestions.map((name) => (
            <Pressable
              key={name}
              accessibilityRole="button"
              accessibilityLabel={`Buscar ${name}`}
              onPress={() => {
                setFocused(false);
                onSearch(name);
              }}
              style={({ pressed }) => [styles.suggestion, pressed && styles.suggestionPressed]}
            >
              <Thumb name={name} size={40} />
              <View style={{ flex: 1 }}>
                <Highlighted name={name} query={dish} />
              </View>
              <Text style={styles.suggestionArrow}>↗</Text>
            </Pressable>
          ))}
        </View>
      )}

      <View style={styles.servingsCard}>
        <View style={{ flex: 1 }}>
          <Text style={styles.servingsTitle}>¿Para cuántos?</Text>
          <Text style={styles.servingsSub}>{portions(servings)}</Text>
        </View>
        <View style={styles.stepper}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Menos porciones"
            onPress={() => onChangeServings(Math.max(1, servings - 1))}
            disabled={servings <= 1}
            style={({ pressed }) => [
              styles.stepBtn,
              styles.stepBtnSoft,
              (pressed || servings <= 1) && { opacity: 0.45 },
            ]}
          >
            <Text style={styles.stepGlyph}>−</Text>
          </Pressable>
          <Text style={styles.stepValue} accessibilityLabel={portions(servings)}>
            {servings}
          </Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Más porciones"
            onPress={() => onChangeServings(Math.min(12, servings + 1))}
            style={({ pressed }) => [styles.stepBtn, pressed && { opacity: 0.75 }]}
          >
            <Text style={styles.stepGlyph}>+</Text>
          </Pressable>
        </View>
      </View>

      {error && <Text style={styles.error}>{error}</Text>}

      <Text style={styles.h2} accessibilityRole="header">
        Ideas para hoy
      </Text>
      <View style={styles.grid}>
        {IDEAS.map((idea) => (
          <Pressable
            key={idea.name}
            accessibilityRole="button"
            onPress={() => onSearch(idea.name)}
            disabled={loading}
            style={({ pressed }) => [styles.idea, pressed && { opacity: 0.8 }]}
          >
            <Image source={DISH_PHOTOS[idea.name]} style={styles.ideaPhoto} />
            <Text style={styles.ideaName}>{idea.name}</Text>
            <Text style={styles.ideaMeta}>{idea.meta}</Text>
          </Pressable>
        ))}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { paddingTop: 72, paddingHorizontal: 24, paddingBottom: 48, gap: 18 },
  title: { fontFamily: fonts.serif, fontSize: 46, lineHeight: 48, color: colors.ink },
  titleSoft: { fontFamily: fonts.serifItalic, color: colors.faint },
  searchBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: colors.card,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 18,
    paddingLeft: 18,
    paddingRight: 6,
    height: 60,
  },
  searchBoxFocused: { borderColor: colors.orange, borderWidth: 1.5 },
  input: { flex: 1, fontFamily: fonts.regular, fontSize: 17, color: colors.ink },
  go: {
    width: 48,
    height: 48,
    borderRadius: 14,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  goGlyph: { fontSize: 22, color: colors.ink, fontFamily: fonts.semibold },
  suggestions: {
    backgroundColor: colors.card,
    borderRadius: 22,
    paddingVertical: 10,
    paddingHorizontal: 8,
    marginTop: -6,
    shadowColor: '#7A4A1E',
    shadowOpacity: 0.12,
    shadowRadius: 18,
    shadowOffset: { width: 0, height: 8 },
    elevation: 6,
  },
  suggestionsLabel: {
    fontFamily: fonts.semibold,
    fontSize: 11,
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.orangeText,
    paddingHorizontal: 10,
    paddingBottom: 4,
  },
  suggestion: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingHorizontal: 8,
    paddingVertical: 6,
    borderRadius: 14,
    minHeight: 52,
  },
  suggestionPressed: { backgroundColor: colors.bg },
  suggestionText: { fontFamily: fonts.serif, fontSize: 20, color: colors.ink },
  suggestionMatch: { color: colors.orangeText },
  suggestionArrow: { fontSize: 16, color: colors.orangeText, fontFamily: fonts.semibold },
  thumb: { alignItems: 'center', justifyContent: 'center' },
  thumbLetter: { fontFamily: fonts.serif, color: colors.orangeText },
  servingsCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.card,
    borderRadius: 22,
    paddingVertical: 14,
    paddingLeft: 20,
    paddingRight: 12,
    gap: 12,
  },
  servingsTitle: { fontFamily: fonts.serif, fontSize: 22, color: colors.ink },
  servingsSub: { fontFamily: fonts.regular, fontSize: 13, color: colors.muted, marginTop: 2 },
  stepper: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  stepBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepBtnSoft: { backgroundColor: colors.chip },
  stepGlyph: { fontSize: 22, lineHeight: 26, color: colors.ink, fontFamily: fonts.medium },
  stepValue: {
    minWidth: 40,
    textAlign: 'center',
    fontFamily: fonts.serif,
    fontSize: 34,
    lineHeight: 38,
    color: colors.ink,
  },
  error: { fontFamily: fonts.regular, color: colors.error },
  h2: { fontFamily: fonts.serif, fontSize: 28, color: colors.ink, marginTop: 6 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 14 },
  idea: { width: '47%', flexGrow: 1, gap: 2 },
  ideaPhoto: {
    width: '100%',
    aspectRatio: 1,
    borderRadius: 20,
    backgroundColor: colors.tile,
    marginBottom: 8,
  },
  ideaName: { fontFamily: fonts.serif, fontSize: 19, lineHeight: 22, color: colors.ink },
  ideaMeta: { fontFamily: fonts.regular, fontSize: 12, color: colors.muted },
});
