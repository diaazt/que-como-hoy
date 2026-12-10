import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { useState } from 'react';

import { suggestDishes } from '../dishes';
import { portions } from '../format';
import { colors, fonts } from '../theme';

const IDEAS = [
  { name: 'Tarta de pollo', tint: '#F3DFCB' },
  { name: 'Wok de verduras', tint: '#E9E6D2' },
  { name: 'Milanesas al horno', tint: '#EFD9C9' },
  { name: 'Guiso de lentejas', tint: '#E8DCCB' },
];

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
  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <Text style={styles.title} accessibilityRole="header">
        ¿Qué comés hoy? <Text style={styles.titleSoft}>Hagámosla fácil.</Text>
      </Text>

      <View style={styles.searchBox}>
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

      {suggestions.length > 0 && !exact && (
        <View style={styles.suggestions} accessibilityRole="list">
          {suggestions.map((name, idx) => (
            <Pressable
              key={name}
              accessibilityRole="button"
              accessibilityLabel={`Buscar ${name}`}
              onPress={() => {
                setFocused(false);
                onSearch(name);
              }}
              style={({ pressed }) => [
                styles.suggestion,
                idx > 0 && styles.suggestionLine,
                pressed && { backgroundColor: colors.chip },
              ]}
            >
              <Text style={styles.suggestionText}>{name}</Text>
            </Pressable>
          ))}
        </View>
      )}

      <View style={styles.servingsRow}>
        <Text style={styles.label}>Porciones</Text>
        <View style={styles.stepper}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Menos porciones"
            onPress={() => onChangeServings(Math.max(1, servings - 1))}
            style={styles.stepBtn}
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
            style={styles.stepBtn}
          >
            <Text style={styles.stepGlyph}>+</Text>
          </Pressable>
        </View>
      </View>

      {loading && <Text style={styles.label}>Armando una receta sana…</Text>}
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
            <View style={[styles.ideaTile, { backgroundColor: idea.tint }]} />
            <Text style={styles.ideaName}>{idea.name}</Text>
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
    borderRadius: 16,
    paddingLeft: 16,
    paddingRight: 6,
    height: 58,
  },
  input: { flex: 1, fontFamily: fonts.regular, fontSize: 16, color: colors.ink },
  go: {
    width: 46,
    height: 46,
    borderRadius: 12,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  goGlyph: { fontSize: 22, color: colors.ink, fontFamily: fonts.semibold },
  servingsRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  label: { fontFamily: fonts.medium, fontSize: 14, color: colors.muted },
  stepper: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.card,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 12,
  },
  stepBtn: { width: 44, height: 40, alignItems: 'center', justifyContent: 'center' },
  stepGlyph: { fontSize: 18, color: colors.ink, fontFamily: fonts.medium },
  stepValue: {
    minWidth: 20,
    textAlign: 'center',
    fontFamily: fonts.semibold,
    fontSize: 15,
    color: colors.ink,
  },
  suggestions: {
    backgroundColor: colors.card,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 16,
    marginTop: -8,
    overflow: 'hidden',
  },
  suggestion: { paddingHorizontal: 16, minHeight: 46, justifyContent: 'center' },
  suggestionLine: { borderTopWidth: 1, borderTopColor: colors.line },
  suggestionText: { fontFamily: fonts.regular, fontSize: 15, color: colors.ink },
  error: { fontFamily: fonts.regular, color: colors.error },
  h2: { fontFamily: fonts.serif, fontSize: 28, color: colors.ink, marginTop: 6 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  idea: { width: '47%', flexGrow: 1, gap: 8 },
  ideaTile: { width: '100%', aspectRatio: 4 / 3, borderRadius: 16 },
  ideaName: { fontFamily: fonts.serif, fontSize: 19, color: colors.ink },
});
