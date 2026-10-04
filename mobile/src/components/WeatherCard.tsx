// WeatherCard (Design System 6, FR-A55, FR-A56): `surface`, radius 28. Risk chip (low `sagePale`/`sageInk`,
// medium `accentPale`/`accentInk`, high `accentDeep`/`accentPale`), always labelled "risk". 3 day columns:
// date, thermometer max/min, droplets RH, cloud-rain mm; a column that counts toward risk gets a 2 px
// `accentDeep` underline. Sentence from i18n `weather.<rule>.<level>`. weather = null: "not available".
import { CloudRain, Droplets, Thermometer } from 'lucide-react-native';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { formatNumber } from '@shared/format';
import type { WeatherRisk } from '@shared/types';
import { formatDay } from '../format';
import { useI18n } from '../i18n';
import { color, radius } from '../theme';
import { Text } from './Text';

const RISK = {
  low: { fill: color.sagePale, ink: color.sageInk },
  medium: { fill: color.accentPale, ink: color.accentInk },
  high: { fill: color.accentDeep, ink: color.accentPale },
} as const;

export interface WeatherCardProps {
  weather: WeatherRisk | null;
  style?: StyleProp<ViewStyle>;
}

export function WeatherCard({ weather, style }: WeatherCardProps) {
  const { t, lang } = useI18n();
  if (!weather) {
    return (
      <View style={[styles.card, style]}>
        <Text variant="sectionTitle" accessibilityRole="header">{t('weather.title')}</Text>
        <Text variant="body" color={color.inkSecondary}>{t('weather.unavailable')}</Text>
      </View>
    );
  }
  const r = RISK[weather.level];
  return (
    <View style={[styles.card, style]}>
      <View style={styles.titleRow}>
        <Text variant="sectionTitle" style={styles.titleText} accessibilityRole="header">{t('weather.title')}</Text>
        <View style={[styles.chip, { backgroundColor: r.fill }]}>
          <Text variant="label" weight={600} color={r.ink} style={styles.chipText}>{t(`weather.risk.${weather.level}`)}</Text>
        </View>
      </View>
      <Text variant="body">{t(`weather.${weather.rule}.${weather.level}`)}</Text>
      <View style={styles.days}>
        {weather.days.slice(0, 3).map((d) => (
          <View
            key={d.date}
            style={[styles.day, d.counts ? styles.counts : null]}
            accessible
            accessibilityLabel={[
              formatDay(lang, d.date),
              t('weather.a11yTemp', { max: formatNumber(d.t_max), min: formatNumber(d.t_min) }),
              t('weather.a11yRh', { rh: formatNumber(d.rh_mean) }),
              t('weather.a11yRain', { mm: formatNumber(d.precip_mm, 1) }),
              d.counts ? t('weather.counts') : '',
            ].filter(Boolean).join(', ')}
          >
            <Text variant="meta" weight={600}>{formatDay(lang, d.date)}</Text>
            <View style={styles.metric}>
              <Thermometer size={16} color={color.inkMuted} strokeWidth={2.25} />
              <Text variant="meta" color={color.inkSecondary}>{`${formatNumber(d.t_max)}° / ${formatNumber(d.t_min)}°`}</Text>
            </View>
            <View style={styles.metric}>
              <Droplets size={16} color={color.inkMuted} strokeWidth={2.25} />
              <Text variant="meta" color={color.inkSecondary}>{`${formatNumber(d.rh_mean)}%`}</Text>
            </View>
            <View style={styles.metric}>
              <CloudRain size={16} color={color.inkMuted} strokeWidth={2.25} />
              <Text variant="meta" color={color.inkSecondary}>{`${formatNumber(d.precip_mm, 1)} mm`}</Text>
            </View>
          </View>
        ))}
      </View>
      <Text variant="meta" color={color.inkMuted}>{t(`weather.basis.${weather.location_basis}`)}</Text>
      <Text variant="meta" color={color.inkMuted}>{t('weather.footer')}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 12 },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 10, flexWrap: 'wrap' },
  flex: { flex: 1 },
  titleText: { flexGrow: 1, flexShrink: 1 },
  chip: { minHeight: 30, paddingHorizontal: 12, paddingVertical: 3, borderRadius: radius.pill, justifyContent: 'center' },
  chipText: { textTransform: 'none', letterSpacing: 0 },
  days: { flexDirection: 'row', gap: 10 },
  day: { flex: 1, gap: 6, paddingBottom: 8, borderBottomWidth: 2, borderBottomColor: 'transparent' },
  counts: { borderBottomColor: color.accentDeep },
  metric: { flexDirection: 'row', alignItems: 'center', gap: 4, flexWrap: 'wrap' },
});
