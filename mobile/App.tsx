import {
  InstrumentSerif_400Regular,
  InstrumentSerif_400Regular_Italic,
} from '@expo-google-fonts/instrument-serif';
import {
  Inter_400Regular,
  Inter_500Medium,
  Inter_600SemiBold,
} from '@expo-google-fonts/inter';
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { BackHandler, View } from 'react-native';

import {
  fetchNutrition,
  fetchRecipe,
  fetchShoppingLists,
  type NutritionResponse,
  type Recipe,
  type ShoppingResponse,
} from './src/api';
import { getCoords } from './src/location';
import { RecipeScreen } from './src/screens/RecipeScreen';
import { SearchScreen } from './src/screens/SearchScreen';
import { ShoppingScreen } from './src/screens/ShoppingScreen';
import { colors } from './src/theme';

type Screen = 'search' | 'recipe' | 'shopping';

export default function App() {
  const [fontsLoaded] = useFonts({
    InstrumentSerif_400Regular,
    InstrumentSerif_400Regular_Italic,
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
  });

  const [screen, setScreen] = useState<Screen>('search');
  const [dish, setDish] = useState('');
  const [servings, setServings] = useState(1);
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shopping, setShopping] = useState<ShoppingResponse | null>(null);
  const [shoppingLoading, setShoppingLoading] = useState(false);
  const [shoppingError, setShoppingError] = useState<string | null>(null);
  const [nutrition, setNutrition] = useState<NutritionResponse | null>(null);
  const [nutritionLoading, setNutritionLoading] = useState(false);
  // Lo que el usuario ya tiene en casa (arranca con sal, aceite, especias).
  const [have, setHave] = useState<Set<string>>(new Set());
  // Ingredientes que entraron en la última búsqueda de precios.
  const [shoppingFor, setShoppingFor] = useState<Set<string>>(new Set());
  // Solo vale la respuesta de la última búsqueda de precios.
  const shoppingRequest = useRef(0);

  // Botón "atrás" de Android: vuelve una pantalla en lugar de cerrar la app.
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (screen === 'shopping') setScreen('recipe');
      else if (screen === 'recipe') setScreen('search');
      else return false;
      return true;
    });
    return () => sub.remove();
  }, [screen]);

  async function loadShopping(r: Recipe, owned: Set<string>) {
    setShoppingLoading(true);
    setShoppingError(null);
    // El backend no busca precios de lo marcado como de alacena.
    const request = {
      ...r,
      ingredients: r.ingredients.map((i) => ({ ...i, pantry_staple: owned.has(i.name) })),
    };
    setShoppingFor(new Set(r.ingredients.filter((i) => !owned.has(i.name)).map((i) => i.name)));
    const id = ++shoppingRequest.current;
    try {
      const result = await fetchShoppingLists(request, await getCoords());
      if (id === shoppingRequest.current) setShopping(result);
    } catch (e) {
      if (id === shoppingRequest.current) {
        setShoppingError(e instanceof Error ? e.message : 'No pudimos buscar precios');
      }
    } finally {
      if (id === shoppingRequest.current) setShoppingLoading(false);
    }
  }

  async function search(override?: string) {
    const query = (override ?? dish).trim();
    if (query.length < 2) return;
    if (override) setDish(override);
    setLoading(true);
    setError(null);
    setShopping(null);
    setNutrition(null);
    try {
      const r = await fetchRecipe(query, servings);
      const owned = new Set(r.ingredients.filter((i) => i.pantry_staple).map((i) => i.name));
      setRecipe(r);
      setHave(owned);
      setScreen('recipe');
      // La compra se busca en segundo plano mientras el usuario lee la receta.
      void loadShopping(r, owned);
      // Los macros son un extra: si fallan, la receta y la compra igual se muestran.
      setNutritionLoading(true);
      fetchNutrition(r)
        .then(setNutrition)
        .catch(() => setNutrition(null))
        .finally(() => setNutritionLoading(false));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Algo salió mal');
    } finally {
      setLoading(false);
    }
  }

  function toggleHave(name: string) {
    setHave((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }

  function goShopping() {
    if (!recipe) return;
    // Si destildó algo que no se buscó (ej. "no tengo aceite"), hay que buscar de nuevo.
    // Lo que tildó como "ya tengo" se filtra en la app, sin esperar.
    const missing = recipe.ingredients.some((i) => !have.has(i.name) && !shoppingFor.has(i.name));
    if (missing) void loadShopping(recipe, have);
    setScreen('shopping');
  }

  if (!fontsLoaded) return <View style={{ flex: 1, backgroundColor: colors.bg }} />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <StatusBar style="dark" />
      {screen === 'search' || !recipe ? (
        <SearchScreen
          dish={dish}
          onChangeDish={setDish}
          servings={servings}
          onChangeServings={setServings}
          onSearch={search}
          loading={loading}
          error={error}
        />
      ) : screen === 'recipe' ? (
        <RecipeScreen
          recipe={recipe}
          nutrition={nutrition}
          nutritionLoading={nutritionLoading}
          have={have}
          onToggleHave={toggleHave}
          onBack={() => setScreen('search')}
          onShop={goShopping}
        />
      ) : (
        <ShoppingScreen
          recipe={recipe}
          have={have}
          shopping={shopping}
          loading={shoppingLoading}
          error={shoppingError}
          onBack={() => setScreen('recipe')}
          onRetry={() => void loadShopping(recipe, have)}
        />
      )}
    </View>
  );
}
