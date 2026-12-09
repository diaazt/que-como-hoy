export type Unit = 'g' | 'ml' | 'unidad';

export interface Ingredient {
  name: string;
  quantity: number;
  unit: Unit;
  search_query: string;
  pantry_staple: boolean;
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
