// ResultHeader (Design System 6, FR-A30 to FR-A37): full-width block, radius 28, padding 22.
// crop · organ `label`, name `resultName`, confidence chip.
//  - disease with measured severity: band fill + band text
//  - named result without severity (pests, systemic conditions, tuber): `surface` + `ink` + 28 px kind icon
//  - healthy: `sageDark` + `sagePalest`
//  - neutral statuses: 2.6 fill and text with the status icon at 28
// Fades in over 200 ms unless the OS asks for reduced motion (Design System 9).
import { useEffect, useRef } from 'react';
import { Animated, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { formatFraction } from '@shared/format';
import type { Band, Crop, Organ, Status } from '@shared/types';
import { useI18n } from '../i18n';
import { useReducedMotion } from '../motion';
import { KIND_ICON, STATUS_STYLE, type ResultKind } from '../status';
import { band as bandPair, color, radius } from '../theme';
import { Chip } from './Chip';
import { Text } from './Text';

export interface ResultHeaderProps {
  status: Status;
  crop: Crop;
  organ: Organ;
  /** Condition name for `ok` (localised), or the status title for neutral statuses. */
  name: string;
  /** Measured severity band, when severity is measured (null for not measured or tuber). */
  band?: Band | null;
  healthy?: boolean;
  /** Icon for a named result without severity. */
  kind?: ResultKind;
  /** Top-1 probability 0-1; omit to hide the chip (not_plant, bad_quality, error). */
  confidence?: number | null;
  style?: StyleProp<ViewStyle>;
}

export function ResultHeader({
  status, crop, organ, name, band, healthy, kind = 'other', confidence, style,
}: ResultHeaderProps) {
  const { t } = useI18n();
  const reduced = useReducedMotion();
  const opacity = useRef(new Animated.Value(reduced ? 1 : 0)).current;
  useEffect(() => {
    if (reduced) { opacity.setValue(1); return; }
    Animated.timing(opacity, { toValue: 1, duration: 200, useNativeDriver: true }).start();
  }, [reduced, opacity]);

  let fill: string;
  let ink: string;
  let Icon = null as null | (typeof KIND_ICON)[ResultKind];
  if (status !== 'ok') {
    const s = STATUS_STYLE[status];
    fill = s.fill; ink = s.ink; Icon = s.Icon;
  } else if (healthy) {
    fill = color.sageDark; ink = color.sagePalest;
  } else if (band) {
    fill = bandPair[band].fill; ink = bandPair[band].ink;
  } else {
    fill = color.surface; ink = color.ink; Icon = KIND_ICON[kind];
  }

  const where = `${t(`crop.${crop}`)} · ${t(`organ.${organ}`)}`;
  return (
    <Animated.View
      accessible
      accessibilityRole="header"
      accessibilityLabel={[where, name, confidence != null ? t('confidence.sure', { pct: formatFraction(confidence) }) : '']
        .filter(Boolean).join(', ')}
      style={[styles.block, { backgroundColor: fill, opacity }, style]}
    >
      <View style={styles.top}>
        <Text variant="label" color={ink} style={styles.where}>{where}</Text>
        {Icon ? <Icon size={28} color={ink} strokeWidth={2.25} /> : null}
      </View>
      <Text variant="resultName" color={ink}>{name}</Text>
      {confidence != null ? <Chip kind="confidence" prob={confidence} /> : null}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  block: { borderRadius: radius.cardLg, padding: 22, gap: 8 },
  top: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  where: { flex: 1 },
});
