// Button (Design System 6): primary, secondary, outline, text; pressed, disabled, loading.
// Pill, min height 60, label `button` style, wraps to 2 lines (no fixed height, 3.3 rule 3).
import type { LucideIcon } from 'lucide-react-native';
import { ActivityIndicator, Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { color, icon, line, radius, target } from '../theme';
import { Text } from './Text';

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'text';

export interface ButtonProps {
  label: string;
  onPress?: () => void;
  variant?: ButtonVariant;
  icon?: LucideIcon;
  disabled?: boolean;
  loading?: boolean;
  /** On `cameraDark` (FramingGuide): primary = ground fill + ink label; outline = lineOnDark + onDark label. */
  onDark?: boolean;
  accessibilityHint?: string;
  style?: StyleProp<ViewStyle>;
  testID?: string;
}

function palette(variant: ButtonVariant, onDark: boolean, pressed: boolean) {
  switch (variant) {
    case 'primary':
      return onDark
        ? { bg: pressed ? color.surface : color.ground, fg: color.ink, border: undefined }
        : { bg: pressed ? color.accentHover : color.accent, fg: color.ground, border: undefined };
    case 'secondary':
      return { bg: pressed ? color.inkHover : color.ink, fg: color.ground, border: undefined };
    case 'outline':
      return onDark
        ? { bg: pressed ? line.onDark : 'transparent', fg: color.onDark, border: line.onDark }
        : { bg: pressed ? color.surface : 'transparent', fg: color.ink, border: line.control };
    case 'text':
      return { bg: 'transparent', fg: onDark ? color.accent : color.accentDeep, border: undefined };
  }
}

export function Button({
  label, onPress, variant = 'primary', icon: Icon, disabled, loading, onDark = false, accessibilityHint, style, testID,
}: ButtonProps) {
  const inactive = disabled || loading;
  return (
    <Pressable
      testID={testID}
      onPress={inactive ? undefined : onPress}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: !!inactive, busy: !!loading }}
      style={({ pressed }) => {
        const p = palette(variant, onDark, pressed && !inactive);
        return [
          styles.base,
          variant === 'text' ? styles.text : styles.filled,
          { backgroundColor: p.bg },
          p.border ? { borderWidth: 1.5, borderColor: p.border } : null,
          disabled ? styles.disabled : null,
          style,
        ];
      }}
    >
      {({ pressed }) => {
        const p = palette(variant, onDark, pressed && !inactive);
        return (
          <View style={styles.row}>
            {loading ? (
              <ActivityIndicator color={p.fg} />
            ) : Icon ? (
              <Icon size={icon.size} color={p.fg} strokeWidth={icon.stroke} />
            ) : null}
            <Text
              variant="button"
              color={p.fg}
              align="center"
              numberOfLines={2}
              style={[styles.label, variant === 'text' ? styles.underline : null]}
            >
              {label}
            </Text>
          </View>
        );
      }}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { borderRadius: radius.pill, justifyContent: 'center', alignItems: 'center' },
  filled: { minHeight: target.button, paddingHorizontal: 24, paddingVertical: 8 },
  text: { minHeight: 48, paddingHorizontal: 12, paddingVertical: 6 },
  disabled: { opacity: 0.4 },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10 },
  label: { flexShrink: 1 },
  underline: { textDecorationLine: 'underline' },
});
