// Text in the current language's font for a Design System 3.2 style. Never sets fontWeight
// (the weight is part of the family name) and never fixes a height (3.3).
import { Text as RNText, type TextProps, type TextStyle, type StyleProp } from 'react-native';
import type { Lang } from '@shared/types';
import { useI18n } from '../i18n';
import { color, textStyle, type TypeStyle, type Weight } from '../theme';

export interface AppTextProps extends TextProps {
  variant?: TypeStyle;
  weight?: Weight;
  color?: string;
  /** Render in another language's font (language tiles show each name in its own script). */
  lang?: Lang;
  align?: TextStyle['textAlign'];
  style?: StyleProp<TextStyle>;
}

export function Text({ variant = 'body', weight, color: c, lang, align, style, ...rest }: AppTextProps) {
  const i18n = useI18n();
  const base = textStyle(lang ?? i18n.lang, variant, weight);
  return (
    <RNText
      maxFontSizeMultiplier={1.4}
      {...rest}
      style={[base, { color: c ?? color.ink }, align ? { textAlign: align } : null, style]}
    />
  );
}
