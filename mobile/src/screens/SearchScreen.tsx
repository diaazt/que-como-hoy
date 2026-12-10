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

import { LinearGradient } from 'expo-linear-gradient';

import { DISH_CLOSEUPS, DISH_PHOTOS, IDEA_GROUPS, suggestDishes } from '../dishes';
import { portions } from '../format';
import { colors, fonts } from '../theme';
import { ArrowRight } from '../ui';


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
  const radius = Math.round(size / 4.6);
  if (photo) {
    return (
      <Image
        source={photo}
        style={[styles.thumbPhoto, { width: size, height: size, borderRadius: radius }]}
      />
    );
  }
  return (
    <View style={[styles.thumb, { width: size, height: size, borderRadius: radius }]}>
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
      <View style={{ gap: 6 }}>
        <Text style={styles.title} accessibilityRole="header">
          ¿Qué comés hoy?
        </Text>
        <Text style={styles.subtitle}>
          Hagámosla fácil: decinos el plato y te armamos la receta y la compra.
        </Text>
      </View>

      <View style={[styles.searchBox, focused && styles.searchBoxFocused]}>
        <TextInput
          style={styles.input}
          placeholder="Ej: tarta de pollo"
          placeholderTextColor={colors.faint}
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
          {loading ? <ActivityIndicator color={colors.card} /> : <ArrowRight />}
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
          return (
            <Pressable
              key={g.label}
              accessibilityRole="tab"
              accessibilityState={{ selected: active }}
              onPress={() => setGroup(idx)}
              style={[styles.groupChip, active && styles.groupChipActive]}
            >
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
            <Image
              source={DISH_CLOSEUPS[idea.name] ?? DISH_PHOTOS[idea.name]}
              style={styles.ideaImg}
              resizeMode="cover"
            />
            <LinearGradient
              colors={['rgba(0,0,0,0)', 'rgba(0,0,0,0.72)']}
              style={styles.ideaScrim}
            >
              <Text style={styles.ideaName} numberOfLines={2}>
                {idea.name}
              </Text>
              <Text style={styles.ideaMeta} numberOfLines={1}>
                {idea.meta}
              </Text>
            </LinearGradient>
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
    marginBottom: -8,
    backgroundColor: colors.card,
    borderRadius: 999,
    paddingHorizontal: 14,
    minHeight: 36,
    justifyContent: 'center',
  },
  historyText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  content: { paddingTop: 72, paddingHorizontal: 20, paddingBottom: 48, gap: 14 },
  title: {
    fontFamily: fonts.displayHeavy,
    fontSize: 46,
    lineHeight: 48,
    letterSpacing: -0.5,
    color: colors.ink,
  },
  subtitle: { fontFamily: fonts.regular, fontSize: 16, lineHeight: 22, color: colors.muted },
  searchBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginTop: 6,
    backgroundColor: colors.card,
    borderColor: colors.card,
    borderWidth: 2,
    borderRadius: 14,
    paddingLeft: 16,
    paddingRight: 4,
    height: 60,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  searchBoxFocused: { borderColor: colors.ink },
  input: { flex: 1, fontFamily: fonts.regular, fontSize: 17, color: colors.ink },
  go: {
    width: 48,
    height: 48,
    borderRadius: 11,
    backgroundColor: colors.ink,
    alignItems: 'center',
    justifyContent: 'center',
  },
  suggestions: {
    backgroundColor: colors.card,
    borderRadius: 16,
    paddingVertical: 8,
    paddingHorizontal: 6,
    marginTop: -4,
    shadowColor: '#000',
    shadowOpacity: 0.1,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 8 },
    elevation: 6,
  },
  suggestionsLabel: {
    fontFamily: fonts.semibold,
    fontSize: 13,
    color: colors.muted,
    paddingHorizontal: 10,
    paddingBottom: 4,
  },
  suggestion: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingHorizontal: 8,
    paddingVertical: 6,
    borderRadius: 10,
    minHeight: 52,
  },
  suggestionPressed: { backgroundColor: colors.bg },
  suggestionText: { fontFamily: fonts.medium, fontSize: 16, color: colors.ink },
  suggestionMatch: { fontFamily: fonts.bold },
  thumbPhoto: { borderWidth: 1, borderColor: colors.line },
  thumb: { alignItems: 'center', justifyContent: 'center', backgroundColor: colors.chip },
  thumbLetter: { fontFamily: fonts.displayHeavy, color: colors.muted },
  servingsCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.card,
    borderRadius: 14,
    paddingVertical: 8,
    paddingLeft: 16,
    paddingRight: 8,
    gap: 12,
  },
  servingsTitle: { fontFamily: fonts.semibold, fontSize: 16, color: colors.ink },
  servingsSub: { fontFamily: fonts.regular, fontSize: 13, color: colors.muted, marginTop: 2 },
  stepper: { flexDirection: 'row', alignItems: 'center', gap: 2 },
  stepBtn: {
    width: 44,
    height: 44,
    borderRadius: 10,
    backgroundColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepBtnSoft: {},
  stepGlyph: { fontSize: 20, lineHeight: 24, color: colors.ink, fontFamily: fonts.semibold },
  stepValue: {
    minWidth: 32,
    textAlign: 'center',
    fontFamily: fonts.displayHeavy,
    fontSize: 26,
    color: colors.ink,
  },
  error: { fontFamily: fonts.regular, color: colors.error },
  h2: {
    fontFamily: fonts.displayHeavy,
    fontSize: 30,
    lineHeight: 34,
    color: colors.ink,
    marginTop: 14,
  },
  groupsRow: { marginHorizontal: -20, marginTop: -4 },
  groups: { paddingHorizontal: 20, gap: 6 },
  groupChip: {
    backgroundColor: colors.card,
    borderRadius: 10,
    paddingHorizontal: 14,
    height: 40,
    justifyContent: 'center',
  },
  groupChipActive: { backgroundColor: colors.ink },
  groupText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  groupTextActive: { color: colors.card },
  ideas: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  idea: {
    flexBasis: '47%',
    flexGrow: 1,
    aspectRatio: 0.82,
    borderRadius: 14,
    overflow: 'hidden',
    backgroundColor: colors.chip,
    justifyContent: 'flex-end',
  },
  ideaImg: { position: 'absolute', top: 0, left: 0, width: '100%', height: '100%' },
  ideaScrim: { paddingTop: 40, paddingHorizontal: 12, paddingBottom: 10 },
  ideaName: { fontFamily: fonts.bold, fontSize: 17, lineHeight: 20, color: colors.card },
  ideaMeta: { fontFamily: fonts.medium, fontSize: 12, color: 'rgba(255,255,255,0.9)', marginTop: 3 },
});
