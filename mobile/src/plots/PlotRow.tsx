// One plot row (FR-A11): crop thumbnail, name, crop · district · area, and the last diagnosis band chip
// (or its status chip when the last result was not named; nothing when the plot has no diagnosis yet).
import { Image, StyleSheet } from 'react-native';
import type { Plot } from '@shared/types';
import { Chip, ListRow } from '../components';
import { useI18n } from '../i18n';
import { radius } from '../theme';
import { formatHa } from './area';
import { CROP_IMAGE } from '../diagnose/crops';

export function PlotRow({ plot, onPress }: { plot: Plot; onPress: () => void }) {
  const { t } = useI18n();
  const meta = [t(`crop.${plot.crop}`), plot.region.district, t('plots.haValue', { ha: formatHa(plot.area_ha) })].join(' · ');
  let trailing = null;
  let last = t('plots.noDiagnosis');
  if (plot.last_status && plot.last_status !== 'ok') {
    trailing = <Chip kind="status" status={plot.last_status} style={styles.chip} />;
    last = t(`status.${plot.last_status}`);
  } else if (plot.last_band) {
    trailing = <Chip kind="band" band={plot.last_band} style={styles.chip} />;
    last = t(`band.${plot.last_band}`);
  } else if (plot.last_status === 'ok') {
    last = '';
  }
  return (
    <ListRow
      title={plot.name}
      meta={meta}
      onPress={onPress}
      leading={<Image source={CROP_IMAGE[plot.crop]} style={styles.thumb} accessibilityIgnoresInvertColors />}
      trailing={trailing ?? 'chevron'}
      accessibilityLabel={[plot.name, meta, last ? t('plots.lastA11y', { last }) : ''].filter(Boolean).join(', ')}
      testID={`plot-row-${plot.id}`}
    />
  );
}

const styles = StyleSheet.create({
  thumb: { width: 56, height: 56, borderRadius: radius.thumb },
  chip: { maxWidth: 112 },
});
