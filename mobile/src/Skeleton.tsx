import { useEffect, useState, type ReactNode } from 'react';
import {
  AccessibilityInfo,
  Animated,
  Easing,
  StyleSheet,
  View,
  type DimensionValue,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import { colors } from './theme';

// Un solo latido para todas las piezas: así titilan juntas y no como luces de árbol.
const pulse = new Animated.Value(1);
let loop: Animated.CompositeAnimation | null = null;
let mounted = 0;

function startPulse() {
  if (++mounted > 1) return;
  loop = Animated.loop(
    Animated.sequence([
      Animated.timing(pulse, {
        toValue: 0.45,
        duration: 700,
        easing: Easing.inOut(Easing.ease),
        useNativeDriver: true,
      }),
      Animated.timing(pulse, {
        toValue: 1,
        duration: 700,
        easing: Easing.inOut(Easing.ease),
        useNativeDriver: true,
      }),
    ]),
  );
  loop.start();
}

function stopPulse() {
  if (--mounted > 0) return;
  loop?.stop();
  loop = null;
  pulse.setValue(1);
}

/** Si el teléfono pide "reducir movimiento", las piezas quedan quietas. */
function useReduceMotion() {
  const [reduce, setReduce] = useState(false);
  useEffect(() => {
    let alive = true;
    void AccessibilityInfo.isReduceMotionEnabled().then((r) => alive && setReduce(r));
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduce);
    return () => {
      alive = false;
      sub.remove();
    };
  }, []);
  return reduce;
}

/** Pieza gris que late mientras carga lo que va a ir en su lugar. */
export function Bone({
  width = '100%',
  height = 12,
  radius = 6,
  style,
}: {
  width?: DimensionValue;
  height?: DimensionValue;
  radius?: number;
  style?: StyleProp<ViewStyle>;
}) {
  const reduce = useReduceMotion();
  useEffect(() => {
    if (reduce) return;
    startPulse();
    return stopPulse;
  }, [reduce]);
  return (
    <Animated.View
      accessible={false}
      importantForAccessibility="no-hide-descendants"
      style={[
        { width, height, borderRadius: radius, backgroundColor: colors.chip },
        !reduce && { opacity: pulse },
        style,
      ]}
    />
  );
}

/** Lo que leen los lectores de pantalla en lugar de las piezas grises. */
function Loading({ label, style, children }: {
  label: string;
  style?: StyleProp<ViewStyle>;
  children: ReactNode;
}) {
  return (
    <View style={style} accessible accessibilityLabel={label} accessibilityRole="progressbar">
      {children}
    </View>
  );
}

/** Mismo molde que MacrosCard: cuatro números en una fila y la nota abajo. */
export function MacrosSkeleton() {
  return (
    <Loading label="Calculando calorías y macros" style={{ gap: 8 }}>
      <View style={s.macros}>
        {[0, 1, 2, 3].map((i) => (
          <View key={i} style={[s.macroCell, i > 0 && s.macroDivider]}>
            <Bone width={44} height={22} />
            <Bone width={56} height={10} />
          </View>
        ))}
      </View>
      <Bone width={170} height={10} />
    </Loading>
  );
}

/** Una fila de ingrediente: foto, nombre y cantidad, y el botón "Ya lo tengo". */
export function IngredientRowSkeleton({ divider, nameWidth = '55%' }: {
  divider?: boolean;
  nameWidth?: DimensionValue;
}) {
  return (
    <View style={[s.ingRow, divider && s.divider]}>
      <Bone width={46} height={46} radius={10} />
      <View style={{ flex: 1, gap: 7 }}>
        <Bone width={nameWidth} height={14} />
        <Bone width="75%" height={11} />
      </View>
      <Bone width={92} height={36} radius={10} />
    </View>
  );
}

const NAME_WIDTHS: DimensionValue[] = ['58%', '42%', '66%', '48%', '60%'];

/** La tarjeta de ingredientes antes de que llegue el primero. */
export function IngredientsSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <Loading label="Cargando ingredientes" style={s.list}>
      {Array.from({ length: rows }, (_, i) => (
        <IngredientRowSkeleton key={i} divider={i > 0} nameWidth={NAME_WIDTHS[i % 5]} />
      ))}
    </Loading>
  );
}

/** Pasos numerados con dos renglones cada uno. */
export function StepsSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <Loading label="Escribiendo el paso a paso" style={{ gap: 14 }}>
      {Array.from({ length: rows }, (_, i) => (
        <View key={i} style={s.stepRow}>
          <Bone width={28} height={28} radius={8} style={{ backgroundColor: colors.card }} />
          <View style={{ flex: 1, gap: 8, paddingTop: 4 }}>
            <Bone height={12} />
            <Bone width={i % 2 ? '50%' : '70%'} height={12} />
          </View>
        </View>
      ))}
    </Loading>
  );
}

/** Mismo molde que la tarjeta de un súper: nombre, dirección, chips y la etiqueta de precio. */
export function ChainCardSkeleton() {
  return (
    <View style={s.card}>
      <View style={s.cardHeader}>
        <View style={{ flex: 1, gap: 8 }}>
          <Bone width={110} height={18} />
          <Bone width="80%" height={11} />
          <View style={{ flexDirection: 'row', gap: 6, marginTop: 2 }}>
            <Bone width={78} height={22} radius={8} />
            <Bone width={56} height={22} radius={8} />
          </View>
        </View>
        <Bone width={104} height={44} radius={7} />
      </View>
      <View style={s.cardFoot}>
        <Bone width={120} height={12} />
        <Bone width={80} height={12} />
      </View>
    </View>
  );
}

export function ChainCardsSkeleton({ count = 3 }: { count?: number }) {
  return (
    <Loading label="Buscando precios" style={{ gap: 12 }}>
      {Array.from({ length: count }, (_, i) => (
        <ChainCardSkeleton key={i} />
      ))}
    </Loading>
  );
}

/** Los días de la semana con su total, como en "¿Qué día conviene?". */
export function PromosSkeleton() {
  return (
    <Loading label="Buscando promos" style={{ gap: 14 }}>
      <Bone width={140} height={14} />
      <View style={{ flexDirection: 'row', gap: 8, overflow: 'hidden' }}>
        {[0, 1, 2, 3].map((i) => (
          <Bone key={i} width={92} height={62} radius={10} />
        ))}
      </View>
      <View style={{ gap: 10 }}>
        <Bone width="85%" height={12} />
        <Bone width="65%" height={12} />
      </View>
    </Loading>
  );
}

const s = StyleSheet.create({
  macros: {
    flexDirection: 'row',
    backgroundColor: colors.card,
    borderRadius: 16,
    paddingVertical: 14,
  },
  macroCell: { flex: 1, paddingHorizontal: 10, gap: 8 },
  macroDivider: { borderLeftWidth: 1, borderLeftColor: colors.line },
  list: { backgroundColor: colors.card, borderRadius: 16, paddingHorizontal: 12, marginTop: 8 },
  ingRow: { flexDirection: 'row', alignItems: 'center', paddingVertical: 10, gap: 12, minHeight: 56 },
  divider: { borderTopWidth: 1, borderTopColor: colors.line },
  stepRow: { flexDirection: 'row', gap: 12 },
  card: { backgroundColor: colors.card, borderRadius: 16, padding: 16, paddingBottom: 14, gap: 14 },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
  cardFoot: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    borderTopWidth: 1,
    borderTopColor: colors.line,
    paddingTop: 14,
  },
});
