// Screen scaffold: `ground` background, safe-area top, screen padding 24 horizontal / 20 top (Design System 4),
// scrolls, and keeps fields above the keyboard. Pass `scroll={false}` for screens with their own list.
import type { ReactNode } from 'react';
import { KeyboardAvoidingView, ScrollView, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { SafeAreaView, type Edge } from 'react-native-safe-area-context';
import { color, screenPad } from '../theme';

export interface ScreenProps {
  children: ReactNode;
  /** Fixed area under the scroll content (one primary action per screen). */
  footer?: ReactNode;
  scroll?: boolean;
  edges?: Edge[];
  contentStyle?: StyleProp<ViewStyle>;
}

export function Screen({ children, footer, scroll = true, edges = ['top', 'bottom'], contentStyle }: ScreenProps) {
  return (
    <SafeAreaView style={styles.root} edges={edges}>
      <KeyboardAvoidingView style={styles.flex} behavior="padding">
        {scroll ? (
          <ScrollView
            style={styles.flex}
            contentContainerStyle={[styles.content, contentStyle]}
            keyboardShouldPersistTaps="handled"
          >
            {children}
          </ScrollView>
        ) : (
          <View style={[styles.flex, styles.content, contentStyle]}>{children}</View>
        )}
        {footer ? <View style={styles.footer}>{footer}</View> : null}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.ground },
  flex: { flex: 1 },
  content: { paddingHorizontal: screenPad.h, paddingBottom: 24, gap: 16 },
  footer: { paddingHorizontal: screenPad.h, paddingTop: 10, paddingBottom: 14, gap: 10, backgroundColor: color.ground },
});
