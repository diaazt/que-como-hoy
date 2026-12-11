import { useState, type ReactNode } from 'react';
import {
  Image,
  Pressable,
  StyleSheet,
  Text,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import { Bone } from './Skeleton';
import { colors, fonts, money } from './theme';

/** Flecha "volver" dibujada (no un carácter de texto, que cambia según la fuente). */
function Chevron({ color = colors.ink }: { color?: string }) {
  return <View style={[styles.chevron, { borderColor: color }]} />;
}

/** Flecha "ir" dibujada: una línea y una punta. */
export function ArrowRight({ color = colors.card }: { color?: string }) {
  return (
    <View style={styles.arrow} accessible={false}>
      <View style={[styles.arrowLine, { backgroundColor: color }]} />
      <View style={[styles.arrowHead, { borderColor: color }]} />
    </View>
  );
}

export function BackButton({
  label = 'Volver',
  onPress,
  floating,
}: {
  label?: string;
  onPress: () => void;
  /** Sobre una foto: círculo blanco con sombra. */
  floating?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      hitSlop={6}
      style={({ pressed }) => [
        styles.round,
        floating && styles.roundFloating,
        pressed && { opacity: 0.7 },
      ]}
    >
      <Chevron />
    </Pressable>
  );
}

/**
 * Precio como la etiqueta de la góndola: número condensado grande y "$" chiquito arriba.
 * `highlight` la pinta amarilla (lo más barato, lo elegido).
 */
export function PriceTag({
  value,
  label,
  highlight,
  size = 'md',
}: {
  value: number;
  label?: string;
  highlight?: boolean;
  size?: 'sm' | 'md';
}) {
  const big = size === 'md';
  return (
    <View
      style={[styles.tag, highlight ? styles.tagOn : styles.tagOff, !big && styles.tagSm]}
      accessible
      accessibilityLabel={`${label ? `${label}, ` : ''}${money(value)}`}
    >
      {label != null && <Text style={styles.tagLabel}>{label}</Text>}
      <Text style={[styles.tagValue, !big && styles.tagValueSm]}>
        <Text style={[styles.tagSign, !big && styles.tagSignSm]}>$ </Text>
        {value.toLocaleString('es-AR', { maximumFractionDigits: 0 })}
      </Text>
    </View>
  );
}

export function PrimaryButton({
  label,
  onPress,
  disabled,
  style,
}: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }) => [styles.primary, (pressed || disabled) && { opacity: 0.75 }, style]}
    >
      <Text style={styles.primaryText}>{label}</Text>
    </Pressable>
  );
}

type ChipTone = 'neutral' | 'white' | 'green' | 'orange' | 'online' | 'promo' | 'warn';

const CHIP_TONES: Record<ChipTone, { bg: string; fg: string; border?: string }> = {
  neutral: { bg: colors.chip, fg: colors.muted },
  white: { bg: colors.card, fg: colors.ink },
  green: { bg: colors.greenSoft, fg: colors.green },
  orange: { bg: colors.tagSoft, fg: colors.ink },
  online: { bg: colors.onlineSoft, fg: colors.online, border: colors.onlineBorder },
  promo: { bg: colors.tag, fg: colors.ink },
  warn: { bg: colors.warnSoft, fg: colors.warn },
};

export function Chip({ children, tone = 'neutral' }: { children: ReactNode; tone?: ChipTone }) {
  const t = CHIP_TONES[tone];
  return (
    <View
      style={[
        styles.chip,
        { backgroundColor: t.bg },
        t.border ? { borderColor: t.border, borderWidth: 1 } : null,
      ]}
    >
      <Text style={[styles.chipText, { color: t.fg }]}>{children}</Text>
    </View>
  );
}

/** Foto cuadrada sobre blanco (las fotos son de catálogo, fondo blanco) con borde suave. */
export function Photo({ uri, size, label }: { uri: string; size: number; label: string }) {
  const [loaded, setLoaded] = useState(false);
  return (
    <View
      style={[styles.photo, { width: size, height: size, borderRadius: Math.round(size / 4.6) }]}
      accessible
      accessibilityLabel={label}
      accessibilityRole="image"
    >
      {!loaded && <Bone height="100%" radius={0} style={StyleSheet.absoluteFill} />}
      <Image
        source={{ uri }}
        style={{ width: size, height: size, opacity: loaded ? 1 : 0 }}
        onLoad={() => setLoaded(true)}
      />
    </View>
  );
}

/** Puntaje de salud de 1 a 5 como cinco puntos verdes. */
export function HealthDots({ score }: { score: number }) {
  return (
    <View style={styles.dots} accessible accessibilityLabel={`Salud ${score} de 5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <View
          key={i}
          style={[styles.dot, { backgroundColor: i <= score ? colors.greenDot : colors.dotOff }]}
        />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  round: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: colors.card,
    alignItems: 'center',
    justifyContent: 'center',
  },
  roundFloating: {
    shadowColor: '#000',
    shadowOpacity: 0.14,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
    elevation: 3,
  },
  chevron: {
    width: 11,
    height: 11,
    borderLeftWidth: 2.5,
    borderBottomWidth: 2.5,
    borderRadius: 1,
    marginLeft: 4,
    transform: [{ rotate: '45deg' }],
  },
  arrow: { width: 18, height: 14, justifyContent: 'center' },
  arrowLine: { height: 2.5, borderRadius: 2, width: 16 },
  arrowHead: {
    position: 'absolute',
    right: 1,
    width: 10,
    height: 10,
    borderTopWidth: 2.5,
    borderRightWidth: 2.5,
    borderRadius: 1,
    transform: [{ rotate: '45deg' }],
  },
  primary: {
    height: 56,
    borderRadius: 14,
    backgroundColor: colors.ink,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 16,
  },
  primaryText: { fontFamily: fonts.semibold, fontSize: 17, color: colors.card },
  chip: {
    borderRadius: 8,
    paddingHorizontal: 9,
    paddingVertical: 5,
    alignSelf: 'flex-start',
  },
  chipText: { fontFamily: fonts.semibold, fontSize: 12 },
  photo: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.line,
    overflow: 'hidden',
  },
  tag: {
    borderRadius: 7,
    paddingHorizontal: 10,
    paddingTop: 4,
    paddingBottom: 2,
    alignItems: 'flex-end',
    minWidth: 104,
  },
  tagSm: { minWidth: 0, paddingHorizontal: 8, paddingTop: 2, paddingBottom: 1, borderRadius: 6 },
  tagOn: { backgroundColor: colors.tag },
  tagOff: { backgroundColor: colors.bg },
  tagLabel: {
    alignSelf: 'stretch',
    fontFamily: fonts.semibold,
    fontSize: 10,
    letterSpacing: 0.4,
    textTransform: 'uppercase',
    color: colors.ink,
  },
  tagValue: {
    fontFamily: fonts.displayHeavy,
    fontSize: 32,
    lineHeight: 36,
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  tagValueSm: { fontSize: 20, lineHeight: 24 },
  tagSign: { fontFamily: fonts.display, fontSize: 18 },
  tagSignSm: { fontSize: 14 },
  dots: { flexDirection: 'row', gap: 3, alignItems: 'center' },
  dot: { width: 8, height: 8, borderRadius: 4 },
});
