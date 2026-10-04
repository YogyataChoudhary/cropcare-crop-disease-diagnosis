// Analysing (Design System 6, FR-A26): photo radius 28 at 70% screen width; pulsing ring 34 px
// (4 px `accent`, transparent top, 1.1 s ease-in-out opacity 0.3 to 1); text `screenTitle`
// "Checking your photo". Reduced motion: a static icon instead of the ring. Children render below
// (for example the "This is taking too long" Retry / Cancel block).
import { Hourglass } from 'lucide-react-native';
import { useEffect, useRef, type ReactNode } from 'react';
import { Animated, Easing, Image, StyleSheet, useWindowDimensions, View } from 'react-native';
import { useI18n } from '../i18n';
import { useReducedMotion } from '../motion';
import { color, icon, radius } from '../theme';
import { Text } from './Text';

export interface AnalysingProps {
  /** Local URI of the photo being uploaded. */
  photoUri: string;
  title?: string;
  /** Hide the ring (for example once the request timed out). */
  busy?: boolean;
  children?: ReactNode;
}

export function Ring() {
  const reduced = useReducedMotion();
  const opacity = useRef(new Animated.Value(0.3)).current;
  useEffect(() => {
    if (reduced) return;
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(opacity, { toValue: 1, duration: 550, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
      Animated.timing(opacity, { toValue: 0.3, duration: 550, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
    ]));
    loop.start();
    return () => loop.stop();
  }, [reduced, opacity]);
  if (reduced) return <Hourglass size={icon.size + 10} color={color.accent} strokeWidth={icon.stroke} />;
  return <Animated.View style={[styles.ring, { opacity }]} />;
}

export function Analysing({ photoUri, title, busy = true, children }: AnalysingProps) {
  const { t } = useI18n();
  const { width } = useWindowDimensions();
  const side = Math.round(width * 0.7);
  return (
    <View style={styles.root} accessibilityLiveRegion="polite">
      <Image source={{ uri: photoUri }} style={{ width: side, height: side, borderRadius: radius.cardLg }}
        accessibilityIgnoresInvertColors />
      {busy ? <Ring /> : null}
      <Text variant="screenTitle" align="center" accessibilityRole="header">{title ?? t('analysing.title')}</Text>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 22, paddingHorizontal: 24 },
  ring: {
    width: 34, height: 34, borderRadius: 17, borderWidth: 4, borderColor: color.accent, borderTopColor: 'transparent',
  },
});
