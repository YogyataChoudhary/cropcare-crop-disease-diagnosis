// Chip (Design System 6): neutral, band, status, confidence, filter. Pill, height 30, padding 12, 13 px text.
// Band chips use the fixed band pair; status chips use 2.6; confidence: `ground` fill, `ink` text ("87% sure").
// Filter chips (history filters): min height 48, `surface` fill, selected `ink` fill with `ground` text.
import type { LucideIcon } from 'lucide-react-native';
import { Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { formatFraction } from '@shared/format';
import type { Band, Status } from '@shared/types';
import { useI18n } from '../i18n';
import { STATUS_STYLE } from '../status';
import { band as bandPair, color, neutral, radius } from '../theme';
import { Text } from './Text';

type ChipBase = { style?: StyleProp<ViewStyle>; testID?: string };
export type ChipProps = ChipBase & (
  | { kind: 'neutral'; label: string; icon?: LucideIcon }
  /** Label defaults to the band name ("Moderate"). */
  | { kind: 'band'; band: Band; label?: string }
  /** Label defaults to the status label ("Not sure"). `ok` is not a status chip. */
  | { kind: 'status'; status: Exclude<Status, 'ok'>; label?: string }
  /** prob on a 0-1 scale. */
  | { kind: 'confidence'; prob: number }
  | { kind: 'filter'; label: string; selected: boolean; onPress: () => void }
);

export function Chip(props: ChipProps) {
  const { t } = useI18n();
  if (props.kind === 'filter') {
    const { selected, onPress, label } = props;
    return (
      <Pressable
        testID={props.testID}
        onPress={onPress}
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityState={{ selected }}
        style={({ pressed }) => [
          styles.chip, styles.filter,
          { backgroundColor: selected ? color.ink : pressed ? color.surfacePressed : color.surface },
          props.style,
        ]}
      >
        <Text variant="label" weight={600} color={selected ? color.ground : color.ink} style={styles.text}>{label}</Text>
      </Pressable>
    );
  }

  let fill: string = color.surface;
  let ink: string = color.ink;
  let label = '';
  let Icon: LucideIcon | undefined;
  switch (props.kind) {
    case 'neutral':
      // Neutral pair (Design System 2.6 fill) so the chip stays visible on `surface` cards.
      fill = neutral.fill; ink = neutral.ink; label = props.label; Icon = props.icon; break;
    case 'band':
      fill = bandPair[props.band].fill; ink = bandPair[props.band].ink;
      label = props.label ?? t(`band.${props.band}`);
      break;
    case 'status': {
      const s = STATUS_STYLE[props.status];
      fill = s.fill; ink = s.ink; Icon = s.Icon; label = props.label ?? t(s.labelKey);
      break;
    }
    case 'confidence':
      fill = color.ground; ink = color.ink;
      label = t('confidence.sure', { pct: formatFraction(props.prob) });
      break;
  }
  return (
    <View
      testID={props.testID}
      accessible
      accessibilityLabel={label}
      style={[styles.chip, { backgroundColor: fill }, props.style]}
    >
      {Icon ? <Icon size={14} color={ink} strokeWidth={2.25} /> : null}
      <Text variant="label" weight={600} color={ink} style={styles.text}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  chip: {
    minHeight: 30, paddingHorizontal: 12, paddingVertical: 3, borderRadius: radius.pill,
    flexDirection: 'row', alignItems: 'center', alignSelf: 'flex-start', gap: 6,
  },
  filter: { minHeight: 48, paddingHorizontal: 16 },
  // 13 px chip text without the Latin `label` caps (chips read as words, not section labels).
  // no fixed lineHeight: the label style's 13 x 1.4 clipped the second line of bold Devanagari chips (Hindi)
  text: { textTransform: 'none', letterSpacing: 0, flexShrink: 1, lineHeight: undefined },
});
