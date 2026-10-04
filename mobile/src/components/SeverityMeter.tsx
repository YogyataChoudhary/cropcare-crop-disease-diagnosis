// SeverityMeter (Design System 6, FR-A30, FR-A32): 5 equal segments in band fills inside a 2 px
// `accentDeepest` gutter, radius 10; an `ink` triangle above the measured band's segment, placed linearly
// within that segment's range. Below: figure + "% of leaf area affected" and the band chip.
// With no measured severity it shows the "not measured" sentence instead (no band chip).
import { useState } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Polygon } from 'react-native-svg';
import { formatPercent } from '@shared/format';
import { bandFor } from '@shared/severity';
import type { Band, DiagnosisResult } from '@shared/types';
import { useI18n } from '../i18n';
import { band as bandPair, bandOrder, color, plate, radius } from '../theme';
import { Chip } from './Chip';
import { Text } from './Text';

const RANGES: Record<Band, [number, number]> = {
  healthy: [0, 0], mild: [1, 10], moderate: [11, 25], severe: [26, 50], critical: [51, 100],
};

/** Marker position 0-1 along the whole meter. */
export function markerPosition(pct: number): number {
  const b = bandFor(pct);
  const i = bandOrder.indexOf(b);
  const [lo, hi] = RANGES[b];
  const p = Math.min(100, Math.max(0, Math.round(pct)));
  const frac = hi === lo ? 0.5 : Math.min(1, Math.max(0, (p - lo) / (hi - lo)));
  return (i + frac) / bandOrder.length;
}

export interface SeverityMeterProps {
  /** Measured severity, 0-100. Null when not measured. */
  pct: number | null;
  band?: Band | null;
  /** Why severity is missing (DiagnosisResult.severity_note). */
  note?: DiagnosisResult['severity_note'];
  style?: StyleProp<ViewStyle>;
}

const MARK = 14;

export function SeverityMeter({ pct, band, note, style }: SeverityMeterProps) {
  const { t } = useI18n();
  const [width, setWidth] = useState(0);

  if (pct == null) {
    const key = note === 'not_applicable' ? 'severity.notMeasuredTuber' : 'severity.notMeasured';
    return (
      <View style={[styles.wrap, style]}>
        <Text variant="body" color={color.inkSecondary}>{t(key)}</Text>
      </View>
    );
  }

  const b = band ?? bandFor(pct);
  const pos = markerPosition(pct);
  const pctText = formatPercent(pct);
  return (
    <View
      style={[styles.wrap, style]}
      accessible
      accessibilityLabel={t('severity.a11y', { pct: pctText, band: t(`band.${b}`) })}
    >
      <View style={styles.markRow} onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
        {width > 0 ? (
          <Svg width={MARK} height={MARK * 0.8} style={{ left: Math.min(width - MARK, Math.max(0, pos * width - MARK / 2)) }}>
            <Polygon points={`0,0 ${MARK},0 ${MARK / 2},${MARK * 0.8}`} fill={color.ink} />
          </Svg>
        ) : null}
      </View>
      <View style={styles.gutter}>
        {bandOrder.map((x) => (
          <View key={x} style={[styles.segment, { backgroundColor: bandPair[x].fill }]} />
        ))}
      </View>
      <View style={styles.figureRow}>
        <Text variant="figure">{pctText}</Text>
        <Text variant="secondary" color={color.inkSecondary} style={styles.unit}>{t('severity.ofLeaf')}</Text>
      </View>
      <Chip kind="band" band={b} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  markRow: { height: MARK * 0.8 },
  gutter: {
    flexDirection: 'row', backgroundColor: plate.color, padding: plate.width, gap: plate.width,
    borderRadius: radius.strip, height: 28,
  },
  segment: { flex: 1, borderRadius: radius.strip - plate.width },
  figureRow: { flexDirection: 'row', alignItems: 'baseline', flexWrap: 'wrap', columnGap: 8 },
  unit: { flexShrink: 1 },
});
