// Design tokens for React Native (Design System 2 to 4, 10). Re-exports shared/tokens.ts and adds the
// app type scale. UI code takes colours ONLY from here (or @shared/tokens): no raw hex in mobile/src.
import type { TextStyle } from 'react-native';
import {
  band, bandOrder, bodyFamily, color, headingFamily, line, neutral, plate, radius, space, target,
} from '@shared/tokens';
import type { Band, Lang, Weight } from '@shared/tokens';

export { band, bandOrder, bodyFamily, color, headingFamily, line, neutral, plate, radius, space, target };
export type { Band, Lang, Weight };

/** App screen padding (Design System 4): 24 horizontal, 20 top below the header. */
export const screenPad = { h: 24, top: 20 } as const;

/** Lucide icon defaults in the app (Design System 5). */
export const icon = { size: 24, stroke: 2.25 } as const;

export type TypeStyle =
  | 'wordmark' | 'screenTitle' | 'resultName' | 'figure' | 'figureSmall' | 'tile' | 'button' | 'sectionTitle'
  | 'rowTitle' | 'body' | 'secondary' | 'meta' | 'label' | 'micro' | 'guideTitle';

interface Spec { size: number; weight: Weight; display: boolean; lh?: number }

// Design System 3.2 (app, dp). Display styles get no lineHeight (3.3 rule 1).
const scale: Record<TypeStyle, Spec> = {
  wordmark: { size: 44, weight: 700, display: true },
  screenTitle: { size: 30, weight: 600, display: true },
  resultName: { size: 34, weight: 700, display: true },
  figure: { size: 44, weight: 700, display: true },
  figureSmall: { size: 28, weight: 700, display: true },   // LossCard "figure-small" (6)
  tile: { size: 26, weight: 600, display: true },
  button: { size: 20, weight: 700, display: true },
  sectionTitle: { size: 22, weight: 600, display: true },
  guideTitle: { size: 23, weight: 600, display: true },     // FramingGuide title 23/600 (6)
  rowTitle: { size: 18, weight: 600, display: false, lh: 1.35 },
  body: { size: 16, weight: 400, display: false, lh: 1.6 },
  secondary: { size: 15, weight: 400, display: false, lh: 1.55 },
  meta: { size: 14, weight: 400, display: false, lh: 1.5 },
  label: { size: 13, weight: 600, display: false, lh: 1.4 },
  micro: { size: 12, weight: 400, display: false, lh: 1.3 },
};

// Design System 3.3 rule 4: Tamil display text one step smaller (tile 24, resultName 30).
const tamilDisplay: Partial<Record<TypeStyle, number>> = {
  tile: 24, resultName: 30, screenTitle: 28, wordmark: 40, sectionTitle: 20, button: 19, guideTitle: 21,
};

/**
 * Font family, size and line height for a type style in a language.
 * Never set fontWeight on custom fonts: the weight is in the family name (Design System 3.1).
 */
export function textStyle(lang: Lang, style: TypeStyle, weight?: Weight): TextStyle {
  const s = scale[style];
  const w = weight ?? s.weight;
  const size = lang === 'ta' && s.display ? tamilDisplay[style] ?? s.size : s.size;
  const out: TextStyle = {
    fontFamily: s.display ? headingFamily(lang, w) : bodyFamily(lang, w),
    fontSize: size,
  };
  if (!s.display && s.lh) out.lineHeight = Math.round(size * s.lh);
  if (style === 'label' && lang === 'en') {
    out.textTransform = 'uppercase';
    out.letterSpacing = size * 0.1;   // 0.1em, Latin only (3.3 rule 2)
  }
  return out;
}
