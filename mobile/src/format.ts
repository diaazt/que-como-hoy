import type { Ingredient } from './api';

const FRACTIONS: [number, string][] = [
  [0.125, '⅛'],
  [0.25, '¼'],
  [0.33, '⅓'],
  [0.5, '½'],
  [0.66, '⅔'],
  [0.75, '¾'],
];

/** 0.5 -> "½", 1.5 -> "1 ½", 2 -> "2". */
export function niceNumber(n: number): string {
  const whole = Math.floor(n);
  const rest = n - whole;
  if (rest < 0.05) return String(whole);
  const frac = FRACTIONS.find(([v]) => Math.abs(v - rest) < 0.03);
  if (frac) return whole ? `${whole} ${frac[1]}` : frac[1];
  return n.toLocaleString('es-AR', { maximumFractionDigits: 1 });
}

export const portions = (n: number) => `${n} ${n === 1 ? 'porción' : 'porciones'}`;
export const persons = (n: number) => `${n} ${n === 1 ? 'persona' : 'personas'}`;

function amount(q: number, unit: Ingredient['unit']): string {
  if (unit === 'unidad') {
    if (q <= 1) return niceNumber(q) === '1' ? '1 unidad' : `${niceNumber(q)} unidad`;
    return `${niceNumber(q)} unidades`;
  }
  if (q >= 1000) {
    return `${(q / 1000).toLocaleString('es-AR', { maximumFractionDigits: 2 })} ${unit === 'g' ? 'kg' : 'l'}`;
  }
  return `${Math.round(q * 10) / 10} ${unit}`;
}

/** Lo que usa la receta. */
export const useAmount = (i: Ingredient) => amount(i.quantity, i.unit);

/** Lo que hay que comprar: nunca menos que lo que se usa. */
export const buyAmount = (i: Ingredient) =>
  amount(Math.max(i.buy_quantity ?? i.quantity, i.quantity), i.unit);
