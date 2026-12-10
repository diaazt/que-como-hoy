// Estilo "góndola": gris claro de súper, tarjetas blancas, tinta casi negra y la etiqueta
// amarilla de precio. El amarillo es solo para precios y para lo elegido/lo más barato.
export const colors = {
  bg: '#F4F3EF',
  card: '#FFFFFF',
  ink: '#121212',
  /** Texto secundario: 6.3:1 sobre el fondo. */
  muted: '#5C5B55',
  /** Texto terciario y tachados (solo tamaños grandes o datos de apoyo). */
  faint: '#7D7C75',
  line: '#E8E6DF',
  border: '#D9D7CF',
  chip: '#EDEBE5',
  /** Etiqueta de precio de góndola. */
  tag: '#FFD93B',
  tagSoft: '#FFF4C2',
  green: '#1F7A3A',
  greenSoft: '#E3F1E6',
  greenDot: '#2F9150',
  dotOff: '#DCDAD2',
  online: '#34466F',
  onlineSoft: '#EEF1F8',
  onlineBorder: '#CDD5E6',
  warn: '#9A3412',
  warnSoft: '#FDE8DC',
  error: '#B00020',
};

export const fonts = {
  regular: 'Inter_400Regular',
  medium: 'Inter_500Medium',
  semibold: 'Inter_600SemiBold',
  bold: 'Inter_700Bold',
  /** Títulos y todos los precios, como en la etiqueta del súper. */
  display: 'BarlowCondensed_700Bold',
  displayHeavy: 'BarlowCondensed_800ExtraBold',
};

export const money = (n: number) =>
  `$ ${n.toLocaleString('es-AR', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;

export const decimal = (n: number) =>
  n.toLocaleString('es-AR', { minimumFractionDigits: 0, maximumFractionDigits: 1 });
