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
import { useEffect, useState } from 'react';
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
  const [servings, setServings] = useState(2);
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shopping, setShopping] = useState<ShoppingResponse | null>(null);
  const [shoppingLoading, setShoppingLoading] = useState(false);
  const [shoppingError, setShoppingError] = useState<string | null>(null);
  const [nutrition, setNutrition] = useState<NutritionResponse | null>(null);
  const [nutritionLoading, setNutritionLoading] = useState(false);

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
      setRecipe(r);
      setScreen('recipe');
      // La compra se busca en segundo plano mientras el usuario lee la receta.
      void loadShopping(r);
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
          onBack={() => setScreen('search')}
          onShop={() => setScreen('shopping')}
        />
      ) : (
        <ShoppingScreen
          recipe={recipe}
          shopping={shopping}
          loading={shoppingLoading}
          error={shoppingError}
          onBack={() => setScreen('recipe')}
          onRetry={() => void loadShopping(recipe)}
        />
      )}
    </View>
  );
}
