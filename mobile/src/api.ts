import { fetch as streamingFetch } from 'expo/fetch';

export type Unit = 'g' | 'ml' | 'unidad';

export interface Ingredient {
  name: string;
  quantity: number;
  unit: Unit;
  /** Lo que hay que comprar (1 morrón entero aunque se use 1/2), misma unidad. */
  buy_quantity: number;
  search_query: string;
  pantry_staple: boolean;
  grams: number;
  name_en: string;
}

export interface Recipe {
  title: string;
  /** Cuántos comen. */
  people: number;
  /** Porciones que rinde lo que se cocina: una tarta entera rinde 4 aunque coma uno. */
  servings: number;
  /** Qué sale: "1 tarta de 26 cm", "2 bifes de chorizo". */
  makes: string;
  prep_minutes: number;
  ingredients: Ingredient[];
  steps: string[];
  healthy_changes: string[];
}

export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

/** Clave de la app (APP_API_KEY del backend). Vacía si el backend no la pide. */
const APP_KEY = process.env.EXPO_PUBLIC_APP_KEY ?? '';

/** Headers para cada pedido al backend, con la clave de la app si hay. */
export const apiHeaders = (extra: Record<string, string> = {}): Record<string, string> =>
  APP_KEY ? { ...extra, 'X-App-Key': APP_KEY } : extra;

/** Las fotos las baja el componente Image, que no manda headers en la web: va en la URL. */
const keyParam = () => (APP_KEY ? `&key=${encodeURIComponent(APP_KEY)}` : '');

export async function fetchRecipe(dish: string, people: number): Promise<Recipe> {
  const resp = await fetch(`${API_URL}/recipes`, {
    method: 'POST',
    headers: apiHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ dish, people }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(body?.detail ?? `Error ${resp.status}`);
  }
  return resp.json();
}

/** Foto del plato (la genera el servidor la primera vez, ~6 s). */
export const dishImageUrl = (dish: string) =>
  `${API_URL}/dish-image?dish=${encodeURIComponent(dish.trim())}${keyParam()}`;

/** Foto del producto: la del envase si se conoce, si no la del ingrediente. */
export const productImageUrl = (ingredient: string, ean?: string) =>
  `${API_URL}/product-image?ingredient=${encodeURIComponent(ingredient)}` +
  (ean ? `&ean=${encodeURIComponent(ean)}` : '') +
  keyParam();

/** Receta a medio escribir: lo que ya llegó del servidor. */
export type RecipeDraft = Partial<Recipe> & { title?: string };

/** Completa lo que falte de un borrador para mandarlo al servidor. */
export const asRecipe = (d: RecipeDraft): Recipe => ({
  title: d.title ?? '',
  people: d.people ?? 1,
  servings: d.servings ?? d.people ?? 1,
  makes: d.makes ?? '',
  prep_minutes: d.prep_minutes ?? 0,
  ingredients: d.ingredients ?? [],
  steps: d.steps ?? [],
  healthy_changes: d.healthy_changes ?? [],
});

export type RecipeEvent =
  | { type: 'partial' | 'ingredients'; recipe: RecipeDraft }
  | { type: 'done'; recipe: Recipe }
  | { type: 'error'; detail: string };

/**
 * Pide la receta y la va recibiendo mientras el modelo la escribe (NDJSON).
 * El título aparece en ~1 s; con el evento "ingredients" ya se pueden buscar precios.
 */
export async function streamRecipe(
  dish: string,
  people: number,
  onEvent: (e: Exclude<RecipeEvent, { type: 'error' }>) => void,
): Promise<void> {
  const resp = await streamingFetch(`${API_URL}/recipes/stream`, {
    method: 'POST',
    headers: apiHeaders({ 'Content-Type': 'application/json', Accept: 'application/x-ndjson' }),
    body: JSON.stringify({ dish, people }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(body?.detail ?? `Error ${resp.status}`);
  }
  await readNdjson<RecipeEvent>(resp, 'El servidor no devolvió la receta', (event) => {
    if (event.type === 'error') throw new Error(event.detail);
    onEvent(event);
  });
}

/** Lee una respuesta NDJSON línea por línea a medida que llega. */
async function readNdjson<T>(
  resp: { body: ReadableStream<Uint8Array> | null },
  emptyMessage: string,
  onEvent: (e: T) => void,
): Promise<void> {
  if (!resp.body) throw new Error(emptyMessage);
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (value) buffer += decoder.decode(value, { stream: true });
    let nl: number;
    while ((nl = buffer.indexOf('\n')) >= 0) {
      const line = buffer.slice(0, nl).trim();
      buffer = buffer.slice(nl + 1);
      if (line) onEvent(JSON.parse(line) as T);
    }
    if (done) break;
  }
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
  lat?: number | null;
  lon?: number | null;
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

export type ShoppingEvent =
  | { type: 'start'; price_date: string; stores: StoreInfo[] }
  | { type: 'chain'; store: StoreInfo; modes: Record<Mode, ChainShoppingList> }
  /** Una cadena que no se pudo armar: se sigue con las demás. */
  | { type: 'skipped'; store: StoreInfo }
  | { type: 'done'; timings: Record<string, unknown> }
  | { type: 'error'; detail: string };

/**
 * Pide las listas y las recibe de a una cadena, en el orden en que terminan (NDJSON).
 * Así la primera cadena aparece en unos segundos sin esperar a la más lenta.
 */
export async function streamShoppingLists(
  recipe: Recipe,
  coords: Coords | null,
  onEvent: (e: Exclude<ShoppingEvent, { type: 'error' }>) => void,
): Promise<void> {
  const resp = await streamingFetch(`${API_URL}/shopping-list/stream`, {
    method: 'POST',
    headers: apiHeaders({ 'Content-Type': 'application/json', Accept: 'application/x-ndjson' }),
    body: JSON.stringify({ recipe, ...(coords ?? {}) }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(body?.detail ?? `Error ${resp.status}`);
  }
  await readNdjson<ShoppingEvent>(resp, 'El servidor no devolvió precios', (event) => {
    if (event.type === 'error') throw new Error(event.detail);
    onEvent(event);
  });
}

/** Suma una cadena que llegó a la respuesta armada hasta ahora. */
export function addChain(
  prev: ShoppingResponse,
  modes: Record<Mode, ChainShoppingList>,
): ShoppingResponse {
  const next = { ...prev.modes };
  for (const mode of Object.keys(modes) as Mode[]) {
    next[mode] = [
      ...(prev.modes[mode] ?? []).filter((l) => l.store.store_id !== modes[mode].store.store_id),
      modes[mode],
    ];
  }
  return { ...prev, modes: next };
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
    headers: apiHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ recipe }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(body?.detail ?? `Error ${resp.status}`);
  }
  return resp.json();
}
