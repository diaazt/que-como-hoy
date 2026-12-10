import {
  Inter_400Regular,
  Inter_500Medium,
  Inter_600SemiBold,
  Inter_700Bold,
} from '@expo-google-fonts/inter';
import {
  BarlowCondensed_700Bold,
  BarlowCondensed_800ExtraBold,
} from '@expo-google-fonts/barlow-condensed';
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { BackHandler, View } from 'react-native';

import {
  asRecipe,
  fetchNutrition,
  addChain,
  streamRecipe,
  streamShoppingLists,
  type NutritionResponse,
  type Recipe,
  type RecipeDraft,
  type ShoppingResponse,
} from './src/api';
import { addMeal, loadMeals, localDay, removeMeal, type Meal } from './src/history';
import { getCoords } from './src/location';
import { HistoryScreen } from './src/screens/HistoryScreen';
import { RecipeScreen } from './src/screens/RecipeScreen';
import { SearchScreen } from './src/screens/SearchScreen';
import { ShoppingScreen } from './src/screens/ShoppingScreen';
import { colors } from './src/theme';

type Screen = 'search' | 'recipe' | 'shopping' | 'history';

export default function App() {
  const [fontsLoaded] = useFonts({
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
    Inter_700Bold,
    BarlowCondensed_700Bold,
    BarlowCondensed_800ExtraBold,
  });

  const [screen, setScreen] = useState<Screen>('search');
  const [dish, setDish] = useState('');
  const [servings, setServings] = useState(1);
  const [recipe, setRecipe] = useState<RecipeDraft | null>(null);
  const [recipeDone, setRecipeDone] = useState(false);
  // El plato tal cual se pidió (la foto se busca con esto apenas se toca buscar).
  const [query, setQuery] = useState('');
  const searchRequest = useRef(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shopping, setShopping] = useState<ShoppingResponse | null>(null);
  const [shoppingLoading, setShoppingLoading] = useState(false);
  // Cadenas que todavía no llegaron (las listas se muestran a medida que llegan).
  const [shoppingPending, setShoppingPending] = useState(0);
  const [shoppingError, setShoppingError] = useState<string | null>(null);
  const [nutrition, setNutrition] = useState<NutritionResponse | null>(null);
  const [nutritionLoading, setNutritionLoading] = useState(false);
  // Lo que el usuario ya tiene en casa (arranca con sal, aceite, especias).
  const [have, setHave] = useState<Set<string>>(new Set());
  // Ingredientes que entraron en la última búsqueda de precios.
  const [shoppingFor, setShoppingFor] = useState<Set<string>>(new Set());
  // Solo vale la respuesta de la última búsqueda de precios.
  const shoppingRequest = useRef(0);
  // Qué comió cada día (se guarda en el teléfono).
  const [meals, setMeals] = useState<Meal[]>([]);

  useEffect(() => {
    void loadMeals().then(setMeals);
  }, []);

  // Botón "atrás" de Android: vuelve una pantalla en lugar de cerrar la app.
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (screen === 'shopping') setScreen('recipe');
      else if (screen === 'recipe' || screen === 'history') setScreen('search');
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
    const current = () => id === shoppingRequest.current;
    setShopping(null);
    setShoppingPending(0);
    try {
      await streamShoppingLists(request, await getCoords(), (event) => {
        if (!current()) return;
        if (event.type === 'start') {
          setShopping({
            price_date: event.price_date,
            modes: { cheapest: [], balanced: [], healthiest: [] },
          });
          setShoppingPending(event.stores.length);
        } else if (event.type === 'chain') {
          setShopping((prev) => (prev ? addChain(prev, event.modes) : prev));
          setShoppingPending((n) => Math.max(0, n - 1));
        } else if (event.type === 'skipped') {
          setShoppingPending((n) => Math.max(0, n - 1));
        }
      });
    } catch (e) {
      if (current()) {
        setShoppingError(e instanceof Error ? e.message : 'No pudimos buscar precios');
      }
    } finally {
      if (current()) {
        setShoppingLoading(false);
        setShoppingPending(0);
      }
    }
  }

  /** Arranca precios y macros apenas están los ingredientes, sin esperar los pasos. */
  function startSideLoads(r: Recipe) {
    const owned = new Set(r.ingredients.filter((i) => i.pantry_staple).map((i) => i.name));
    setHave(owned);
    void loadShopping(r, owned);
    // Los macros son un extra: si fallan, la receta y la compra igual se muestran.
    setNutritionLoading(true);
    fetchNutrition(r)
      .then(setNutrition)
      .catch(() => setNutrition(null))
      .finally(() => setNutritionLoading(false));
  }

  async function search(override?: string) {
    const query = (override ?? dish).trim();
    if (query.length < 2) return;
    if (override) setDish(override);
    const id = ++searchRequest.current;
    setLoading(true);
    setError(null);
    setShopping(null);
    setNutrition(null);
    setHave(new Set());
    setQuery(query);
    setRecipe({ title: query, servings });
    setRecipeDone(false);
    // La pantalla de la receta aparece ya y se va llenando mientras llega.
    setScreen('recipe');
    let started = false;
    try {
      await streamRecipe(query, servings, (event) => {
        if (id !== searchRequest.current) return;
        if (event.type === 'done') {
          setRecipe(event.recipe);
          setRecipeDone(true);
          if (!started) startSideLoads(event.recipe);
          started = true;
          return;
        }
        setRecipe(event.recipe);
        if (event.type === 'ingredients' && !started && event.recipe.ingredients) {
          started = true;
          startSideLoads({
            title: event.recipe.title ?? query,
            people: event.recipe.people ?? servings,
            servings: event.recipe.servings ?? servings,
            makes: event.recipe.makes ?? '',
            prep_minutes: event.recipe.prep_minutes ?? 0,
            ingredients: event.recipe.ingredients,
            steps: [],
            healthy_changes: [],
          });
        }
      });
    } catch (e) {
      if (id !== searchRequest.current) return;
      setError(e instanceof Error ? e.message : 'Algo salió mal');
      setScreen('search');
    } finally {
      if (id === searchRequest.current) setLoading(false);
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

  const eatenToday =
    recipe != null &&
    meals.some((m) => m.day === localDay() && m.dish.toLowerCase() === query.toLowerCase());

  async function markEaten() {
    if (!recipe || eatenToday) return;
    try {
      setMeals(
        await addMeal({
          dish: query,
          title: recipe.title ?? query,
          kcal: nutrition ? Math.round(nutrition.per_serving.kcal) : null,
          protein_g: nutrition ? Math.round(nutrition.per_serving.protein_g) : null,
        }),
      );
    } catch {
      // Si no se pudo guardar, no se marca: puede volver a tocar.
    }
  }

  async function forgetMeal(id: string) {
    try {
      setMeals(await removeMeal(id));
    } catch {
      // Queda como estaba.
    }
  }

  function goShopping() {
    if (!recipe?.ingredients) return;
    const full = asRecipe(recipe);
    // Si destildó algo que no se buscó (ej. "no tengo aceite"), hay que buscar de nuevo.
    // Lo que tildó como "ya tengo" se filtra en la app, sin esperar.
    const missing = full.ingredients.some((i) => !have.has(i.name) && !shoppingFor.has(i.name));
    if (missing) void loadShopping(full, have);
    setScreen('shopping');
  }

  if (!fontsLoaded) return <View style={{ flex: 1, backgroundColor: colors.bg }} />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <StatusBar style="dark" />
      {screen === 'history' ? (
        <HistoryScreen
          meals={meals}
          onBack={() => setScreen('search')}
          onOpen={(d) => void search(d)}
          onRemove={(id) => void forgetMeal(id)}
        />
      ) : screen === 'search' || !recipe ? (
        <SearchScreen
          dish={dish}
          onChangeDish={setDish}
          servings={servings}
          onChangeServings={setServings}
          onSearch={search}
          loading={loading}
          error={error}
          onOpenHistory={() => setScreen('history')}
        />
      ) : screen === 'recipe' ? (
        <RecipeScreen
          key={query}
          dish={query}
          recipe={recipe}
          done={recipeDone}
          nutrition={nutrition}
          nutritionLoading={nutritionLoading}
          have={have}
          onToggleHave={toggleHave}
          onBack={() => setScreen('search')}
          onShop={goShopping}
          eaten={eatenToday}
          onAte={() => void markEaten()}
        />
      ) : (
        <ShoppingScreen
          recipe={asRecipe(recipe)}
          have={have}
          shopping={shopping}
          loading={shoppingLoading}
          pending={shoppingPending}
          error={shoppingError}
          onBack={() => setScreen('recipe')}
          onRetry={() => void loadShopping(asRecipe(recipe), have)}
        />
      )}
    </View>
  );
}
