// Estilo de la app: crema + naranja cálido, títulos serif grandes y verde suave para la salud.
export const colors = {
  bg: '#FBF5EE',
  card: '#FFFFFF',
  ink: '#1F1A17',
  muted: '#6E6259',
  faint: '#9A8B7F',
  line: '#F1E7DD',
  border: '#EADBCD',
  chip: '#F6EEE6',
  tile: '#F3DFCB',
  orange: '#F09A4E',
  orangeText: '#B4531A',
  orangeSoft: '#FFF6EE',
  orangeBorder: '#F0C29A',
  segment: '#F1E4D6',
  green: '#2E6B39',
  greenSoft: '#E4F1E1',
  greenDot: '#4E9A5B',
  dotOff: '#E3DCD3',
  online: '#3D4F7A',
  onlineSoft: '#F3F6FC',
  onlineBorder: '#C9D3EA',
  warn: '#8A3B12',
  warnSoft: '#FBE6D6',
  error: '#B00020',
};

export const fonts = {
  serif: 'InstrumentSerif_400Regular',
  serifItalic: 'InstrumentSerif_400Regular_Italic',
  regular: 'Inter_400Regular',
  medium: 'Inter_500Medium',
  semibold: 'Inter_600SemiBold',
};

export const money = (n: number) =>
  `$ ${n.toLocaleString('es-AR', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;

export const decimal = (n: number) =>
  n.toLocaleString('es-AR', { minimumFractionDigits: 0, maximumFractionDigits: 1 });
