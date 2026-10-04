// Field (Design System 6): label `meta` in `inkMuted` above; input on `surface`, pill radius, height 56,
// padding 18, text `body`; focused border 2 px `accent`; error text `meta` in `accentDeep` with alert-triangle 16.
import { AlertTriangle } from 'lucide-react-native';
import { forwardRef, useState } from 'react';
import { StyleSheet, TextInput, View, type StyleProp, type TextInputProps, type ViewStyle } from 'react-native';
import { useI18n } from '../i18n';
import { color, line, radius, textStyle } from '../theme';
import { Text } from './Text';

export interface FieldProps extends Omit<TextInputProps, 'style'> {
  label: string;
  error?: string | null;
  /** Help line under the input when there is no error. */
  help?: string;
  /** Input is Latin-only (URL, username, password): use the Latin font in every language. */
  latin?: boolean;
  style?: StyleProp<ViewStyle>;
}

export const Field = forwardRef<TextInput, FieldProps>(function Field(
  { label, error, help, latin, style, onFocus, onBlur, editable = true, ...input }, ref,
) {
  const { lang } = useI18n();
  const [focused, setFocused] = useState(false);
  return (
    <View style={[styles.wrap, style]}>
      <Text variant="meta" color={color.inkMuted}>{label}</Text>
      <TextInput
        ref={ref}
        {...input}
        editable={editable}
        accessibilityLabel={label}
        accessibilityHint={error ?? help}
        placeholderTextColor={color.inkMuted}
        selectionColor={color.accent}
        cursorColor={color.accent}
        onFocus={(e) => { setFocused(true); onFocus?.(e); }}
        onBlur={(e) => { setFocused(false); onBlur?.(e); }}
        style={[
          styles.input,
          textStyle(latin ? 'en' : lang, 'body'),
          { color: color.ink, lineHeight: undefined },
          focused ? styles.focused : null,
          !editable ? styles.disabled : null,
        ]}
      />
      {error ? (
        <View style={styles.msg} accessibilityLiveRegion="polite">
          <AlertTriangle size={16} color={color.accentDeep} strokeWidth={2.25} />
          <Text variant="meta" color={color.accentDeep} style={styles.msgText}>{error}</Text>
        </View>
      ) : help ? (
        <Text variant="meta" color={color.inkMuted}>{help}</Text>
      ) : null}
    </View>
  );
});

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  input: {
    minHeight: 56, borderRadius: radius.pill, paddingHorizontal: 18, paddingVertical: 10,
    backgroundColor: color.surface, borderWidth: 1.5, borderColor: line.control,
  },
  focused: { borderWidth: 2, borderColor: color.accent, paddingHorizontal: 17.5 },
  disabled: { opacity: 0.4 },
  msg: { flexDirection: 'row', alignItems: 'flex-start', gap: 6, paddingTop: 2 },
  msgText: { flex: 1 },
});
