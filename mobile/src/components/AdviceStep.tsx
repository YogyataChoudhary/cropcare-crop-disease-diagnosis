// AdviceStep (Design System 6, FR-A40, FR-A43): `surface` card, radius 24, padding 18; 34 px `accent`
// circle with the number in `ground` weight 700; text `body`; source line below.
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { formatNumber } from '@shared/format';
import type { SourceRef } from '@shared/types';
import { useI18n } from '../i18n';
import { color, radius } from '../theme';
import { SourceLine } from './SourceLine';
import { Text } from './Text';

export interface AdviceStepProps {
  n: number;
  text: string;
  source?: SourceRef | null;
  style?: StyleProp<ViewStyle>;
}

export function AdviceStep({ n, text, source, style }: AdviceStepProps) {
  const { t } = useI18n();
  return (
    <View style={[styles.card, style]}>
      <View style={styles.row} accessible accessibilityLabel={`${t('advice.step', { n })}. ${text}`}>
        <View style={styles.circle}>
          <Text variant="button" color={color.ground} style={styles.num}>{formatNumber(n)}</Text>
        </View>
        <Text variant="body" style={styles.text}>{text}</Text>
      </View>
      {source ? <SourceLine source={source} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: color.surface, borderRadius: radius.card, padding: 18, gap: 10 },
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: 14 },
  circle: {
    width: 34, height: 34, borderRadius: 17, backgroundColor: color.accent, alignItems: 'center', justifyContent: 'center',
  },
  num: { fontSize: 18 },
  text: { flex: 1 },
});
