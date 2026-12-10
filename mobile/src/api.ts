export type Unit = 'g' | 'ml' | 'unidad';

export interface Ingredient {
  name: string;
  quantity: number;
  unit: Unit;
  /** Lo que hay que comprar (1 morrón entero aunque se use 1/4), misma unidad. */
  buy_quantity: number;
  search_query: string;
  pantry_staple: boolean;
  grams: number;
  name_en: string;
}

export interface Recipe {
  title: string;
  servings: number;
  prep_minutes: number;
  ingredients: Ingredient[];
  steps: string[];
  healthy_changes: string[];
}

const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

export async function fetchRecipe(dish: string, servings: number): Promise<Recipe> {
  const resp = await fetch(`${API_URL}/recipes`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dish, servings }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(body?.detail ?? `Error ${resp.status}`);
  }
  return resp.json();
}

export interface StoreInfo {
  store_id: string;
  chain: string;
  chain_name: string;
  name: string;
  address: string;
  locality: string;
  distance_km: number;
  online: boolean;
}

export interface ShoppingItem {
  ingredient: string;
  product_id: string;
  product: string;
  brand: string;
  quantity: number;
  unit_label: string;
  cost: number;
  promo_text: string | null;
  exact_quantity: boolean;
  health_score: number;
  alternatives: number;
  other_store: StoreInfo | null;
}

export interface ChainShoppingList {
  store: StoreInfo;
  items: ShoppingItem[];
  missing: string[];
  total: number;
  avg_health: number | null;
}

export type Mode = 'cheapest' | 'balanced' | 'healthiest';

export interface ShoppingResponse {
  price_date: string;
  modes: Record<Mode, ChainShoppingList[]>;
}

export interface Coords {
  lat: number;
  lon: number;
}

export async function fetchShoppingLists(
  recipe: Recipe,
  coords: Coords | null,
): Promise<ShoppingResponse> {
  const resp = await fetch(`${API_URL}/shopping-list`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ recipe, ...(coords ?? {}) }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(body?.detail ?? `Error ${resp.status}`);
  }
  return resp.json();
}

export interface Macros {
  kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
}

export interface NutritionResponse {
  per_serving: Macros;
  total: Macros;
  items: { ingredient: string; grams: number; food: string; fdc_id: number; macros: Macros }[];
  unmatched: string[];
  source: string;
}

export async function fetchNutrition(recipe: Recipe): Promise<NutritionResponse> {
  const resp = await fetch(`${API_URL}/nutrition`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ recipe }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(body?.detail ?? `Error ${resp.status}`);
  }
  return resp.json();
}
