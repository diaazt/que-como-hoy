import { API_URL, type ChainShoppingList } from './api';

export interface PromoEntity {
  slug: string;
  name: string;
  kind: 'banco' | 'billetera' | 'programa' | string;
  promo_count: number;
}

export interface PromoSaving {
  promo_id: string;
  entity: string;
  entity_name: string;
  payment: string;
  discount_pct: number;
  saving: number;
  total_with_promo: number;
  eligible_total: number;
  cap_amount: number | null;
  cap_period: 'compra' | 'dia' | 'semana' | 'mes' | null;
  capped: boolean;
  requires: string | null;
  excludes: string[];
  applies_to: string[];
  installments: number | null;
  instant: boolean;
  notes: string | null;
  source_url: string;
}

export interface InstallmentOption {
  promo_id: string;
  entity: string;
  entity_name: string;
  mine: boolean;
  installments: number;
  discount_pct: number;
  payment: string;
  min_purchase: number | null;
  requires: string | null;
  applies_to: string[];
  notes: string | null;
}

export interface ChainDay {
  chain: string;
  total: number;
  best: PromoSaving | null;
  missed: PromoSaving | null;
  installments: InstallmentOption[];
}

export interface DayResult {
  date: string;
  weekday: string;
  chains: ChainDay[];
  cheapest_chain: string | null;
  cheapest_total: number | null;
}

export interface PromoResponse {
  days: DayResult[];
  verified_at: Record<string, string | null>;
  disclaimer: string;
}

export async function fetchEntities(): Promise<PromoEntity[]> {
  const resp = await fetch(`${API_URL}/promos/entities`);
  if (!resp.ok) throw new Error(`Error ${resp.status}`);
  return resp.json();
}

/** Arma el pedido con la lista ya armada (sin lo que el usuario ya tiene). */
export async function fetchPromos(
  lists: ChainShoppingList[],
  have: Set<string>,
  entities: string[],
): Promise<PromoResponse> {
  const body = {
    lists: lists.map((l) => ({
      chain: l.store.chain,
      items: l.items
        .filter((i) => !have.has(i.ingredient))
        .map((i) => ({ name: `${i.ingredient} ${i.product}`, cost: i.cost })),
    })),
    entities,
  };
  const resp = await fetch(`${API_URL}/promos/apply`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => null);
    throw new Error(err?.detail ?? `Error ${resp.status}`);
  }
  return resp.json();
}

// Bancos y billeteras elegidos. Por ahora viven mientras la app está abierta; cuando
// esté AsyncStorage (llega con el historial) se guardan en el teléfono.
let myEntities: string[] = [];
export const getMyEntities = () => myEntities;
export const setMyEntities = (slugs: string[]) => {
  myEntities = slugs;
};

export const WEEKDAY_LABEL: Record<string, string> = {
  lunes: 'Lunes',
  martes: 'Martes',
  miercoles: 'Miércoles',
  jueves: 'Jueves',
  viernes: 'Viernes',
  sabado: 'Sábado',
  domingo: 'Domingo',
};

export const CAP_PERIOD_LABEL: Record<string, string> = {
  compra: 'por compra',
  dia: 'por día',
  semana: 'por semana',
  mes: 'por mes',
};
