import AsyncStorage from '@react-native-async-storage/async-storage';

/** Una comida anotada en el historial ("hoy comí tarta de pollo"). */
export interface Meal {
  id: string;
  /** Lo que se buscó, para volver a abrir la receta. */
  dish: string;
  title: string;
  /** Día local, YYYY-MM-DD. */
  day: string;
  /** Momento exacto (ISO), para ordenar dentro del día. */
  at: string;
  /** Por porción, si ya estaban los macros. */
  kcal: number | null;
  protein_g: number | null;
}

// Por ahora vive en el teléfono: no hay cuentas todavía.
const KEY = 'meal-history:v1';
const MAX_MEALS = 500;

export const localDay = (d: Date = new Date()) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

export async function loadMeals(): Promise<Meal[]> {
  try {
    const raw = await AsyncStorage.getItem(KEY);
    const meals = raw ? (JSON.parse(raw) as Meal[]) : [];
    return Array.isArray(meals) ? meals : [];
  } catch {
    return [];
  }
}

async function save(meals: Meal[]) {
  await AsyncStorage.setItem(KEY, JSON.stringify(meals.slice(0, MAX_MEALS)));
}

/** Anota una comida (la más nueva primero) y devuelve el historial actualizado. */
export async function addMeal(meal: Omit<Meal, 'id' | 'day' | 'at'>, when = new Date()) {
  const meals = await loadMeals();
  const entry: Meal = {
    ...meal,
    id: `${when.getTime()}-${Math.random().toString(36).slice(2, 8)}`,
    day: localDay(when),
    at: when.toISOString(),
  };
  const next = [entry, ...meals];
  await save(next);
  return next;
}

export async function removeMeal(id: string) {
  const next = (await loadMeals()).filter((m) => m.id !== id);
  await save(next);
  return next;
}

/** Agrupa por día, del más reciente al más viejo. */
export function byDay(meals: Meal[]): { day: string; meals: Meal[] }[] {
  const groups = new Map<string, Meal[]>();
  for (const m of [...meals].sort((a, b) => b.at.localeCompare(a.at))) {
    const list = groups.get(m.day) ?? [];
    list.push(m);
    groups.set(m.day, list);
  }
  return [...groups].map(([day, list]) => ({ day, meals: list }));
}

const WEEKDAYS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

/** "Hoy", "Ayer" o "martes 8 dic". */
export function dayLabel(day: string, today: Date = new Date()) {
  if (day === localDay(today)) return 'Hoy';
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);
  if (day === localDay(yesterday)) return 'Ayer';
  const [y, m, d] = day.split('-').map(Number);
  const date = new Date(y, m - 1, d);
  const label = `${WEEKDAYS[date.getDay()]} ${d} ${MONTHS[m - 1]}`;
  return y === today.getFullYear() ? label : `${label} ${y}`;
}
