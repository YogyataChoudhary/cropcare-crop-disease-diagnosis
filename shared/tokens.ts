export const color = {
  ground: '#f5ead8', surface: '#ebddc5', surfacePressed: '#dcd3c4',
  ink: '#201e1d', inkHover: '#2e2b25', inkSecondary: '#474238', inkMuted: '#645c50', inkFaint: '#a19786',
  cameraDark: '#1d1b20', onDark: '#eee7db',
  accent: '#c67139', accentHover: '#b2622d', accentDeep: '#8c491a', accentDeepest: '#402310',
  accentInk: '#643312', accentMid: '#f6a06b', accentPale: '#ffe1d0', accentPaler: '#ffc6a5',
  sageDeep: '#272e1b', sageInk: '#3d472b', sageDark: '#56633f', sage: '#728157',
  sageLight: '#aebf92', sagePale: '#e1eecc', sagePalest: '#f0fae1',
} as const;

export const line = {
  insideCard: 'rgba(32,30,29,0.14)', tableRow: 'rgba(32,30,29,0.08)', tableHeader: 'rgba(32,30,29,0.20)',
  control: 'rgba(32,30,29,0.22)', onDark: 'rgba(245,234,216,0.20)', scrimPhoto: 'rgba(32,30,29,0.50)',
} as const;

export type Band = 'healthy' | 'mild' | 'moderate' | 'severe' | 'critical';
export const bandOrder: readonly Band[] = ['healthy', 'mild', 'moderate', 'severe', 'critical'];
export const band: Record<Band, { fill: string; ink: string }> = {
  healthy:  { fill: color.sagePale,      ink: color.sageInk },
  mild:     { fill: color.accentPale,    ink: color.accentInk },
  moderate: { fill: color.accentMid,     ink: color.accentDeepest },
  severe:   { fill: color.accentDeep,    ink: color.accentPale },
  critical: { fill: color.accentDeepest, ink: color.accentPaler },
};
export const neutral = { fill: color.surfacePressed, ink: color.inkSecondary } as const;
export const plate = { color: color.accentDeepest, width: 2 } as const;

export const space = [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 30, 34, 46] as const;
export const radius = { pill: 999, cardLg: 28, card: 24, tile: 24, thumb: 16, strip: 10 } as const;
export const target = { button: 60, listRow: 66, settingsRow: 72, tabItem: 58, tile: 72, portalButton: 44 } as const;

export type Lang = 'en' | 'kn' | 'hi' | 'ta';
export type Weight = 400 | 600 | 700;

// Exact family names registered by useFonts in mobile/app/_layout.tsx.
// Android ignores fontWeight for custom fonts, so each weight is its own family.
const heading: Record<Lang, Record<Weight, string>> = {
  en: { 400: 'Baloo2_500Medium', 600: 'Baloo2_600SemiBold', 700: 'Baloo2_700Bold' },
  hi: { 400: 'Baloo2_500Medium', 600: 'Baloo2_600SemiBold', 700: 'Baloo2_700Bold' },
  kn: { 400: 'BalooTamma2_500Medium', 600: 'BalooTamma2_600SemiBold', 700: 'BalooTamma2_700Bold' },
  ta: { 400: 'NotoSansTamil_600SemiBold', 600: 'NotoSansTamil_600SemiBold', 700: 'NotoSansTamil_700Bold' },
};
const body: Record<Lang, Record<Weight, string>> = {
  en: { 400: 'NotoSans_400Regular', 600: 'NotoSans_600SemiBold', 700: 'NotoSans_700Bold' },
  hi: { 400: 'NotoSansDevanagari_400Regular', 600: 'NotoSansDevanagari_600SemiBold', 700: 'NotoSansDevanagari_700Bold' },
  kn: { 400: 'NotoSansKannada_400Regular', 600: 'NotoSansKannada_600SemiBold', 700: 'NotoSansKannada_700Bold' },
  ta: { 400: 'NotoSansTamil_400Regular', 600: 'NotoSansTamil_600SemiBold', 700: 'NotoSansTamil_700Bold' },
};
export const headingFamily = (lang: Lang, weight: Weight = 600) => heading[lang][weight];
export const bodyFamily = (lang: Lang, weight: Weight = 400) => body[lang][weight];
// On the web (portal), the same functions return CSS family names instead:
// 'Baloo 2', 'Baloo Tamma 2', 'Noto Sans', 'Noto Sans Kannada', 'Noto Sans Devanagari', 'Noto Sans Tamil'.
