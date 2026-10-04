// FramingGuide (Design System 6, FR-A23, TDD 10.2): full-screen `cameraDark`; illustration 240 px (2 px
// `onDark` line drawing, react-native-svg); title 23/600 `onDark`; 3 tips `secondary` `onDark`; primary
// "Take photo" (fill `ground`, label `ink`, camera icon) and outline "Choose from gallery".
import { Camera, ChevronLeft, Image as ImageIcon } from 'lucide-react-native';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import Svg, { Ellipse, Path, Rect } from 'react-native-svg';
import type { Organ } from '@shared/types';
import { useI18n } from '../i18n';
import { color, icon, line, screenPad } from '../theme';
import { Button } from './Button';
import { Text } from './Text';

export interface FramingGuideProps {
  organ: Organ;
  onTakePhoto: () => void;
  onChooseGallery: () => void;
  onBack?: () => void;
  /** Disables both buttons (camera opening, permission prompt). */
  busy?: boolean;
}

export function LeafIllustration({ size = 240 }: { size?: number }) {
  const s = color.onDark;
  return (
    <Svg width={size} height={size} viewBox="0 0 240 240" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Rect x="16" y="16" width="208" height="208" rx="24" stroke={s} strokeWidth="2" strokeDasharray="10 8" fill="none" />
      <Path d="M120 34 C 178 64, 196 140, 120 206 C 44 140, 62 64, 120 34 Z" stroke={s} strokeWidth="2" fill="none" />
      <Path d="M120 44 L 120 220" stroke={s} strokeWidth="2" />
      <Path d="M120 90 L 92 70 M120 90 L 148 70 M120 126 L 84 104 M120 126 L 156 104 M120 162 L 90 144 M120 162 L 150 144"
        stroke={s} strokeWidth="2" fill="none" />
    </Svg>
  );
}

export function TuberIllustration({ size = 240 }: { size?: number }) {
  const s = color.onDark;
  return (
    <Svg width={size} height={size} viewBox="0 0 240 240" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Path d="M24 196 L 216 196" stroke={s} strokeWidth="2" />
      <Path d="M58 140 C 52 100, 96 74, 138 80 C 184 86, 200 120, 186 150 C 172 180, 120 188, 88 178 C 68 172, 60 160, 58 140 Z"
        stroke={s} strokeWidth="2" fill="none" />
      <Ellipse cx="104" cy="118" rx="5" ry="3" stroke={s} strokeWidth="2" fill="none" />
      <Ellipse cx="146" cy="108" rx="5" ry="3" stroke={s} strokeWidth="2" fill="none" />
      <Ellipse cx="160" cy="146" rx="5" ry="3" stroke={s} strokeWidth="2" fill="none" />
      <Ellipse cx="118" cy="156" rx="5" ry="3" stroke={s} strokeWidth="2" fill="none" />
    </Svg>
  );
}

export function FramingGuide({ organ, onTakePhoto, onChooseGallery, onBack, busy }: FramingGuideProps) {
  const { t } = useI18n();
  return (
    <SafeAreaView style={styles.root} edges={['top', 'bottom']}>
      <ScrollView contentContainerStyle={styles.content}>
        {onBack ? (
          <Pressable onPress={onBack} accessibilityRole="button" accessibilityLabel={t('common.back')} style={styles.back}>
            <ChevronLeft size={icon.size} color={color.onDark} strokeWidth={icon.stroke} />
          </Pressable>
        ) : null}
        <View style={styles.art}>{organ === 'tuber' ? <TuberIllustration /> : <LeafIllustration />}</View>
        <Text variant="guideTitle" color={color.onDark} accessibilityRole="header">{t(`framing.${organ}.title`)}</Text>
        <View style={styles.tips}>
          {[1, 2, 3].map((i) => (
            <View key={i} style={styles.tip}>
              <Text variant="secondary" color={color.onDark}>{'•'}</Text>
              <Text variant="secondary" color={color.onDark} style={styles.flex}>{t(`framing.${organ}.tip${i}`)}</Text>
            </View>
          ))}
        </View>
        <View style={styles.actions}>
          <Button label={t('framing.takePhoto')} icon={Camera} onDark onPress={onTakePhoto} disabled={busy} />
          <Button label={t('framing.gallery')} icon={ImageIcon} variant="outline" onDark onPress={onChooseGallery} disabled={busy} />
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.cameraDark },
  content: { flexGrow: 1, paddingHorizontal: screenPad.h, paddingBottom: 24, gap: 18 },
  back: {
    width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', marginTop: 8,
    borderWidth: 1, borderColor: line.onDark,
  },
  art: { alignItems: 'center', paddingTop: 8 },
  tips: { gap: 8 },
  tip: { flexDirection: 'row', gap: 10 },
  flex: { flex: 1 },
  actions: { gap: 12, marginTop: 'auto', paddingTop: 12 },
});
