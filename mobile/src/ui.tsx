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

import { colors, fonts } from './theme';

export function RoundButton({
  label,
  glyph,
  onPress,
}: {
  label: string;
  glyph: string;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      hitSlop={6}
      style={({ pressed }) => [styles.round, pressed && { opacity: 0.7 }]}
    >
      <Text style={styles.roundGlyph}>{glyph}</Text>
    </Pressable>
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

type ChipTone = 'neutral' | 'green' | 'orange' | 'online' | 'promo' | 'warn';

const CHIP_TONES: Record<ChipTone, { bg: string; fg: string; border?: string }> = {
  neutral: { bg: colors.chip, fg: colors.muted },
  green: { bg: colors.greenSoft, fg: colors.green },
  orange: { bg: colors.orangeSoft, fg: colors.orangeText, border: colors.orangeBorder },
  online: { bg: colors.onlineSoft, fg: colors.online, border: colors.onlineBorder },
  promo: { bg: '#F9D9B8', fg: colors.ink },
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

/** Foto cuadrada con fondo crema mientras carga (o si falla). */
export function Photo({ uri, size, label }: { uri: string; size: number; label: string }) {
  const [loaded, setLoaded] = useState(false);
  return (
    <View
      style={[styles.photo, { width: size, height: size, borderRadius: size / 3.6 }]}
      accessible
      accessibilityLabel={label}
      accessibilityRole="image"
    >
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
  roundGlyph: { fontSize: 22, lineHeight: 26, color: colors.ink, fontFamily: fonts.medium },
  primary: {
    height: 56,
    borderRadius: 16,
    backgroundColor: colors.orange,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primaryText: { fontFamily: fonts.semibold, fontSize: 16, color: colors.ink },
  chip: {
    borderRadius: 999,
    paddingHorizontal: 9,
    paddingVertical: 4,
    alignSelf: 'flex-start',
  },
  chipText: { fontFamily: fonts.medium, fontSize: 11 },
  photo: { backgroundColor: colors.tile, overflow: 'hidden' },
  dots: { flexDirection: 'row', gap: 3, alignItems: 'center' },
  dot: { width: 8, height: 8, borderRadius: 4 },
});
