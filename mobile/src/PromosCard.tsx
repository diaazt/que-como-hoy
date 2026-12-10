import { useEffect, useMemo, useState } from 'react';
import {
  ActivityIndicator,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import type { ChainShoppingList } from './api';
import {
  CAP_PERIOD_LABEL,
  WEEKDAY_LABEL,
  fetchEntities,
  fetchPromos,
  getMyEntities,
  loadMyEntities,
  setMyEntities,
  type ChainDay,
  type InstallmentOption,
  type PromoEntity,
  type PromoResponse,
  type PromoSaving,
} from './promos';
import { colors, fonts, money } from './theme';
import { Chip, PrimaryButton } from './ui';

const KIND_LABEL: Record<string, string> = {
  banco: 'Bancos',
  billetera: 'Billeteras y tarjetas',
  programa: 'Programas y beneficios',
};

function capText(s: PromoSaving) {
  if (s.cap_amount == null) return 'sin tope';
  const period = s.cap_period ? ` ${CAP_PERIOD_LABEL[s.cap_period]}` : '';
  return `tope ${money(s.cap_amount)}${period}`;
}

function PromoLine({ s }: { s: PromoSaving }) {
  const scope = s.applies_to.length ? `Solo en ${s.applies_to.slice(0, 4).join(', ')}` : null;
  return (
    <View style={{ gap: 4 }}>
      <Text style={styles.saving}>
        Con {s.entity_name}: ahorrás {money(s.saving)}{' '}
        <Text style={styles.savingSoft}>({s.discount_pct}%)</Text>
      </Text>
      <Text style={styles.detail}>
        {s.payment} · {capText(s)}
        {s.instant ? '' : ' · es reintegro'}
      </Text>
      <View style={styles.badges}>
        {s.requires && <Chip tone="warn">{s.requires}</Chip>}
        {scope && <Chip tone="promo">{scope}</Chip>}
        {s.capped && <Chip tone="neutral">Llegás al tope</Chip>}
      </View>
    </View>
  );
}

function Installments({ options }: { options: InstallmentOption[] }) {
  if (!options.length) return null;
  const mine = options.filter((o) => o.mine);
  const texts = (mine.length ? mine : options).map(
    (o) => `${o.installments} cuotas sin interés con ${o.entity_name}`,
  );
  const text = [...new Set(texts)].slice(0, 2).join(' · ');
  return (
    <Text style={styles.detail}>
      {mine.length ? '' : 'Con otro medio de pago: '}
      {text}
    </Text>
  );
}

function ChainRow({ c, name }: { c: ChainDay; name: string }) {
  const final = c.best ? c.best.total_with_promo : c.total;
  return (
    <View style={styles.chainRow}>
      <View style={styles.chainTop}>
        <Text style={styles.chain}>{name}</Text>
        <View style={{ alignItems: 'flex-end' }}>
          {c.best && <Text style={styles.strike}>{money(c.total)}</Text>}
          <Text style={styles.total}>{money(final)}</Text>
        </View>
      </View>
      {c.best ? (
        <PromoLine s={c.best} />
      ) : (
        <Text style={styles.detail}>Sin promo con tus medios de pago este día.</Text>
      )}
      {c.missed && (
        <Text style={styles.missed}>
          Si tuvieras {c.missed.entity_name}, ahorrabas {money(c.missed.saving)}.
        </Text>
      )}
      <Installments options={c.installments} />
    </View>
  );
}

function BankPicker({
  visible,
  entities,
  selected,
  onClose,
}: {
  visible: boolean;
  entities: PromoEntity[];
  selected: string[];
  onClose: (slugs: string[]) => void;
}) {
  const [picked, setPicked] = useState<Set<string>>(new Set(selected));
  useEffect(() => setPicked(new Set(selected)), [selected, visible]);
  const groups = useMemo(() => {
    const out: Record<string, PromoEntity[]> = {};
    for (const e of entities) if (e.promo_count > 0) (out[e.kind] ??= []).push(e);
    return out;
  }, [entities]);

  function toggle(slug: string) {
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(slug)) next.delete(slug);
      else next.add(slug);
      return next;
    });
  }

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={() => onClose([...picked])}>
      <View style={styles.modal}>
        <Text style={styles.modalTitle} accessibilityRole="header">
          ¿Qué bancos y billeteras tenés?
        </Text>
        <Text style={styles.detail}>Así te mostramos solo las promos que podés usar.</Text>
        <ScrollView contentContainerStyle={{ gap: 18, paddingVertical: 16 }}>
          {Object.entries(groups).map(([kind, list]) => (
            <View key={kind} style={{ gap: 8 }}>
              <Text style={styles.group}>{KIND_LABEL[kind] ?? kind}</Text>
              <View style={styles.pills}>
                {list.map((e) => {
                  const on = picked.has(e.slug);
                  return (
                    <Pressable
                      key={e.slug}
                      accessibilityRole="checkbox"
                      accessibilityState={{ checked: on }}
                      onPress={() => toggle(e.slug)}
                      style={[styles.pill, on && styles.pillOn]}
                    >
                      <Text style={[styles.pillText, on && styles.pillTextOn]}>
                        {on ? '✓ ' : ''}
                        {e.name}
                      </Text>
                    </Pressable>
                  );
                })}
              </View>
            </View>
          ))}
        </ScrollView>
        <PrimaryButton label="Listo" onPress={() => onClose([...picked])} />
      </View>
    </Modal>
  );
}

/** Promos bancarias sobre la lista más barata: qué medio de pago usar y qué día comprar. */
export function PromosCard({ lists, have }: { lists: ChainShoppingList[]; have: Set<string> }) {
  const [mine, setMine] = useState<string[]>(getMyEntities());
  const [entities, setEntities] = useState<PromoEntity[]>([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [data, setData] = useState<PromoResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dayIdx, setDayIdx] = useState(0);

  const names = useMemo(
    () => Object.fromEntries(lists.map((l) => [l.store.chain, l.store.chain_name])),
    [lists],
  );

  useEffect(() => {
    let alive = true;
    loadMyEntities().then((slugs) => alive && setMine(slugs));
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    fetchEntities()
      .then(setEntities)
      .catch(() => setEntities([]));
  }, []);

  useEffect(() => {
    let alive = true;
    setError(null);
    fetchPromos(lists, have, mine)
      .then((r) => alive && setData(r))
      .catch(
        (e) => alive && setError(e instanceof Error ? e.message : 'No pudimos ver las promos'),
      );
    return () => {
      alive = false;
    };
  }, [lists, have, mine]);

  const nameOf = (slug: string) => entities.find((e) => e.slug === slug)?.name ?? slug;
  const day = data?.days[dayIdx];
  const chains = day
    ? [...day.chains].sort(
        (a, b) => (a.best?.total_with_promo ?? a.total) - (b.best?.total_with_promo ?? b.total),
      )
    : [];

  return (
    <View style={styles.card}>
      <View style={{ gap: 6 }}>
        <Text style={styles.title} accessibilityRole="header">
          Pagá menos con tu banco
        </Text>
        <View style={styles.badges}>
          {mine.length ? (
            mine.map((s) => (
              <Chip key={s} tone="orange">
                {nameOf(s)}
              </Chip>
            ))
          ) : (
            <Text style={styles.detail}>Elegí tus bancos y billeteras para ver tus promos.</Text>
          )}
        </View>
        <Pressable accessibilityRole="button" onPress={() => setPickerOpen(true)} hitSlop={6}>
          <Text style={styles.link}>
            {mine.length ? 'Cambiar mis bancos' : 'Elegir mis bancos'}
          </Text>
        </Pressable>
      </View>

      {error && <Text style={styles.error}>{error}</Text>}
      {!data && !error && <ActivityIndicator color={colors.orangeText} />}

      {data && (
        <>
          <Text style={styles.group}>¿Qué día conviene?</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false}>
            <View style={styles.days}>
              {data.days.map((d, i) => {
                const on = i === dayIdx;
                return (
                  <Pressable
                    key={d.date}
                    accessibilityRole="button"
                    accessibilityState={{ selected: on }}
                    onPress={() => setDayIdx(i)}
                    style={[styles.day, on && styles.dayOn]}
                  >
                    <Text style={[styles.dayName, on && styles.dayTextOn]}>
                      {i === 0 ? 'Hoy' : WEEKDAY_LABEL[d.weekday]?.slice(0, 3)}
                    </Text>
                    {d.cheapest_total != null && (
                      <Text style={[styles.dayTotal, on && styles.dayTextOn]}>
                        {money(d.cheapest_total)}
                      </Text>
                    )}
                    {d.cheapest_chain && (
                      <Text style={[styles.dayChain, on && styles.dayTextOn]} numberOfLines={1}>
                        {names[d.cheapest_chain] ?? d.cheapest_chain}
                      </Text>
                    )}
                  </Pressable>
                );
              })}
            </View>
          </ScrollView>

          <View style={{ gap: 2 }}>
            {chains.map((c) => (
              <ChainRow key={c.chain} c={c} name={names[c.chain] ?? c.chain} />
            ))}
          </View>
          <Text style={styles.disclaimer}>{data.disclaimer}</Text>
        </>
      )}

      <BankPicker
        visible={pickerOpen}
        entities={entities}
        selected={mine}
        onClose={(slugs) => {
          setPickerOpen(false);
          void setMyEntities(slugs);
          setMine(slugs);
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.card,
    borderRadius: 22,
    padding: 18,
    gap: 14,
    borderWidth: 1,
    borderColor: colors.line,
  },
  title: { fontFamily: fonts.bold, fontSize: 20, color: colors.ink, letterSpacing: -0.3 },
  group: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  detail: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.muted },
  link: { fontFamily: fonts.semibold, fontSize: 14, color: colors.orangeText },
  error: { fontFamily: fonts.regular, color: colors.error },
  badges: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  days: { flexDirection: 'row', gap: 8 },
  day: {
    width: 86,
    paddingVertical: 10,
    paddingHorizontal: 8,
    borderRadius: 16,
    backgroundColor: colors.chip,
    alignItems: 'center',
    gap: 2,
  },
  dayOn: { backgroundColor: colors.orange },
  dayName: { fontFamily: fonts.semibold, fontSize: 13, color: colors.ink },
  dayTotal: { fontFamily: fonts.bold, fontSize: 14, color: colors.ink },
  dayChain: { fontFamily: fonts.regular, fontSize: 11, color: colors.muted },
  dayTextOn: { color: colors.ink },
  chainRow: {
    paddingVertical: 12,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    gap: 6,
  },
  chainTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start' },
  chain: { fontFamily: fonts.semibold, fontSize: 16, color: colors.ink },
  strike: {
    fontFamily: fonts.regular,
    fontSize: 12,
    color: colors.faint,
    textDecorationLine: 'line-through',
  },
  total: { fontFamily: fonts.bold, fontSize: 17, color: colors.ink },
  saving: { fontFamily: fonts.semibold, fontSize: 14, color: colors.green },
  savingSoft: { fontFamily: fonts.regular, color: colors.green },
  missed: { fontFamily: fonts.regular, fontSize: 13, color: colors.orangeText },
  disclaimer: { fontFamily: fonts.regular, fontSize: 11, lineHeight: 15, color: colors.faint },
  modal: {
    flex: 1,
    backgroundColor: colors.bg,
    paddingTop: 56,
    paddingHorizontal: 20,
    paddingBottom: 32,
  },
  modalTitle: { fontFamily: fonts.bold, fontSize: 24, color: colors.ink, marginBottom: 4 },
  pills: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  pill: {
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: 999,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
  },
  pillOn: { backgroundColor: colors.orangeSoft, borderColor: colors.orange },
  pillText: { fontFamily: fonts.medium, fontSize: 14, color: colors.ink },
  pillTextOn: { color: colors.orangeText },
});
