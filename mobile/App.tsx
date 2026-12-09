import { StatusBar } from 'expo-status-bar';
import { useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import {
  fetchNutrition,
  fetchRecipe,
  fetchShoppingLists,
  type Ingredient,
  type NutritionResponse,
  type Recipe,
  type ShoppingResponse,
} from './src/api';
import { MacrosCard } from './src/MacrosCard';
import { getCoords } from './src/location';
import { ShoppingLists } from './src/ShoppingLists';

function formatQuantity(i: Ingredient): string {
  if (i.unit === 'unidad') return `${i.quantity} u.`;
  if (i.quantity >= 1000) return `${i.quantity / 1000} ${i.unit === 'g' ? 'kg' : 'l'}`;
  return `${i.quantity} ${i.unit}`;
}

export default function App() {
  const [dish, setDish] = useState('');
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shopping, setShopping] = useState<ShoppingResponse | null>(null);
  const [shoppingLoading, setShoppingLoading] = useState(false);
  const [shoppingError, setShoppingError] = useState<string | null>(null);
  const [nutrition, setNutrition] = useState<NutritionResponse | null>(null);

  async function loadShopping(r: Recipe) {
    setShoppingLoading(true);
    setShoppingError(null);
    try {
      setShopping(await fetchShoppingLists(r, await getCoords()));
    } catch (e) {
      setShoppingError(e instanceof Error ? e.message : 'No pudimos buscar precios');
    } finally {
      setShoppingLoading(false);
    }
  }

  async function search() {
    if (dish.trim().length < 2) return;
    setLoading(true);
    setError(null);
    setShopping(null);
    setNutrition(null);
    try {
      const r = await fetchRecipe(dish.trim(), 2);
      setRecipe(r);
      void loadShopping(r);
      // Los macros son un extra: si fallan, la receta y la compra igual se muestran.
      fetchNutrition(r)
        .then(setNutrition)
        .catch(() => setNutrition(null));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Algo salió mal');
    } finally {
      setLoading(false);
    }
  }

  const toBuy = recipe?.ingredients.filter((i) => !i.pantry_staple) ?? [];
  const pantry = recipe?.ingredients.filter((i) => i.pantry_staple) ?? [];

  return (
    <View style={styles.screen}>
      <StatusBar style="dark" />
      <Text style={styles.title}>¿Qué como hoy?</Text>
      <View style={styles.searchRow}>
        <TextInput
          style={styles.input}
          placeholder="Ej: tarta de pollo"
          value={dish}
          onChangeText={setDish}
          onSubmitEditing={search}
          returnKeyType="search"
        />
        <Pressable style={styles.button} onPress={search} disabled={loading}>
          <Text style={styles.buttonText}>Buscar</Text>
        </Pressable>
      </View>

      {loading && <ActivityIndicator style={{ marginTop: 24 }} />}
      {error && <Text style={styles.error}>{error}</Text>}

      {recipe && !loading && (
        <ScrollView contentContainerStyle={{ paddingBottom: 48 }}>
          <Text style={styles.recipeTitle}>{recipe.title}</Text>
          <Text style={styles.meta}>
            {recipe.servings} porciones · {recipe.prep_minutes} min
          </Text>
          {nutrition && <MacrosCard data={nutrition} />}

          <Text style={styles.section}>Lista de compras</Text>
          {toBuy.map((i) => (
            <Text key={i.name} style={styles.item}>
              • {i.name} — {formatQuantity(i)}
            </Text>
          ))}
          {pantry.length > 0 && (
            <Text style={styles.pantry}>
              Ya tendrías en casa: {pantry.map((i) => i.name).join(', ')}
            </Text>
          )}

          <Text style={styles.section}>Dónde comprar</Text>
          {shoppingLoading && <ActivityIndicator />}
          {shoppingError && <Text style={styles.error}>{shoppingError}</Text>}
          {shopping && <ShoppingLists data={shopping} />}

          <Text style={styles.section}>Paso a paso</Text>
          {recipe.steps.map((s, idx) => (
            <Text key={idx} style={styles.item}>
              {idx + 1}. {s}
            </Text>
          ))}

          <Text style={styles.section}>Qué la hace más sana</Text>
          {recipe.healthy_changes.map((c) => (
            <Text key={c} style={styles.item}>
              • {c}
            </Text>
          ))}
        </ScrollView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#fff', paddingTop: 64, paddingHorizontal: 20 },
  title: { fontSize: 28, fontWeight: '700', marginBottom: 16 },
  searchRow: { flexDirection: 'row', gap: 8 },
  input: {
    flex: 1,
    borderWidth: 1,
    borderColor: '#ccc',
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 16,
  },
  button: {
    backgroundColor: '#2f7d32',
    borderRadius: 10,
    paddingHorizontal: 16,
    justifyContent: 'center',
  },
  buttonText: { color: '#fff', fontWeight: '600', fontSize: 16 },
  error: { color: '#b00020', marginTop: 16 },
  recipeTitle: { fontSize: 22, fontWeight: '700', marginTop: 24 },
  meta: { color: '#666', marginTop: 4 },
  section: { fontSize: 18, fontWeight: '600', marginTop: 20, marginBottom: 8 },
  item: { fontSize: 16, lineHeight: 24 },
  pantry: { color: '#666', marginTop: 8 },
});
