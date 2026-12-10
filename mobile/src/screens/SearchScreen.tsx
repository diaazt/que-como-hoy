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

import { DISH_PHOTOS, IDEA_GROUPS, suggestDishes } from '../dishes';
import { portions } from '../format';
import { colors, fonts } from '../theme';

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
  onOpenHistory,
}: {
  dish: string;
  onChangeDish: (s: string) => void;
  servings: number;
  onChangeServings: (n: number) => void;
  onSearch: (dish?: string) => void;
  loading: boolean;
  error: string | null;
  onOpenHistory: () => void;
}) {
  const [focused, setFocused] = useState(false);
  const [group, setGroup] = useState(0);
  const suggestions = focused && !loading ? suggestDishes(dish) : [];
  const exact = suggestions.some((s) => s.toLowerCase() === dish.trim().toLowerCase());
  const showSuggestions = suggestions.length > 0 && !exact;

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Mi historial de comidas"
        onPress={onOpenHistory}
        hitSlop={6}
        style={({ pressed }) => [styles.historyBtn, pressed && { opacity: 0.7 }]}
      >
        <Text style={styles.historyText}>Mi historial</Text>
      </Pressable>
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
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.groups}
        style={styles.groupsRow}
        accessibilityRole="tablist"
      >
        {IDEA_GROUPS.map((g, idx) => {
          const active = idx === group;
          const cover = g.ideas[0].name;
          return (
            <Pressable
              key={g.label}
              accessibilityRole="tab"
              accessibilityState={{ selected: active }}
              onPress={() => setGroup(idx)}
              style={[styles.groupChip, active && styles.groupChipActive]}
            >
              <Image source={DISH_PHOTOS[cover]} style={styles.groupPhoto} />
              <Text style={[styles.groupText, active && styles.groupTextActive]}>{g.label}</Text>
            </Pressable>
          );
        })}
      </ScrollView>

      <View style={styles.ideas}>
        {IDEA_GROUPS[group].ideas.map((idea) => (
          <Pressable
            key={idea.name}
            accessibilityRole="button"
            accessibilityLabel={`Buscar ${idea.name}, ${idea.meta}`}
            onPress={() => onSearch(idea.name)}
            disabled={loading}
            style={({ pressed }) => [styles.idea, pressed && { opacity: 0.7 }]}
          >
            <Image source={DISH_PHOTOS[idea.name]} style={styles.ideaPhoto} />
            <Text style={styles.ideaName} numberOfLines={2}>
              {idea.name}
            </Text>
          </Pressable>
        ))}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  historyBtn: {
    alignSelf: 'flex-end',
    marginTop: -40,
    marginBottom: -6,
    backgroundColor: colors.card,
    borderRadius: 999,
    paddingHorizontal: 14,
    minHeight: 36,
    justifyContent: 'center',
  },
  historyText: { fontFamily: fonts.semibold, fontSize: 13, color: colors.ink },
  content: { paddingTop: 72, paddingHorizontal: 24, paddingBottom: 48, gap: 18 },
  title: {
    fontFamily: fonts.bold,
    fontSize: 34,
    lineHeight: 40,
    letterSpacing: -1,
    color: colors.ink,
  },
  titleSoft: { color: colors.orangeText },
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
  suggestionText: { fontFamily: fonts.medium, fontSize: 16, color: colors.ink },
  suggestionMatch: { color: colors.orangeText },
  suggestionArrow: { fontSize: 16, color: colors.orangeText, fontFamily: fonts.semibold },
  thumb: { alignItems: 'center', justifyContent: 'center' },
  thumbLetter: { fontFamily: fonts.bold, color: colors.orangeText },
  servingsCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.card,
    borderRadius: 22,
    paddingVertical: 10,
    paddingLeft: 18,
    paddingRight: 10,
    gap: 12,
  },
  servingsTitle: { fontFamily: fonts.semibold, fontSize: 16, color: colors.ink },
  servingsSub: { fontFamily: fonts.regular, fontSize: 13, color: colors.muted, marginTop: 2 },
  stepper: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  stepBtn: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepBtnSoft: { backgroundColor: colors.chip },
  stepGlyph: { fontSize: 18, lineHeight: 22, color: colors.ink, fontFamily: fonts.semibold },
  stepValue: {
    minWidth: 28,
    textAlign: 'center',
    fontFamily: fonts.bold,
    fontSize: 20,
    color: colors.ink,
  },
  error: { fontFamily: fonts.regular, color: colors.error },
  h2: {
    fontFamily: fonts.bold,
    fontSize: 20,
    letterSpacing: -0.3,
    color: colors.ink,
    marginTop: 6,
  },
  groupsRow: { marginHorizontal: -24, marginTop: -6 },
  groups: { paddingHorizontal: 24, gap: 8 },
  groupChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: colors.card,
    borderRadius: 999,
    paddingLeft: 5,
    paddingRight: 14,
    height: 44,
  },
  groupChipActive: { backgroundColor: colors.ink },
  groupPhoto: { width: 34, height: 34, borderRadius: 17 },
  groupText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  groupTextActive: { color: colors.bg },
  ideas: { flexDirection: 'row', gap: 10 },
  idea: { flex: 1, gap: 6 },
  ideaPhoto: { width: '100%', aspectRatio: 1, borderRadius: 16, backgroundColor: colors.tile },
  ideaName: { fontFamily: fonts.medium, fontSize: 12, lineHeight: 15, color: colors.ink },
});
