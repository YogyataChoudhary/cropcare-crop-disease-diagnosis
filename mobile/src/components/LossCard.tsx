// LossCard (Design System 6, FR-A50 to FR-A52): `surface`, radius 28. Title `sectionTitle` + "illustrative"
// chip. Rows "If untreated" and "If treated now" with `kg · ₹` in figure-small (28, 700); "You could save ₹Z"
// in `sageDark` weight 700; expander "How is this calculated?" listing every input and its source.
// impact = null renders "Loss is not estimated for this condition" (FR-A52).
import { ChevronDown } from 'lucide-react-native';
import { useState } from 'react';
import { Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { formatFraction, formatNumber, formatPercent, formatRupees } from '@shared/format';
import type { Impact } from '@shared/types';
import { formatDate } from '../format';
import { useI18n } from '../i18n';
import { color, icon, line, radius } from '../theme';
import { Chip } from './Chip';
import { Text } from './Text';

export interface LossCardProps {
  impact: Impact | null;
  style?: StyleProp<ViewStyle>;
}

export function LossCard({ impact, style }: LossCardProps) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);

  const title = (
    <View style={styles.titleRow}>
      <Text variant="sectionTitle" style={styles.titleText} accessibilityRole="header">{t('loss.title')}</Text>
      <Chip kind="neutral" label={t('loss.illustrative')} />
    </View>
  );
  if (!impact) {
    return (
      <View style={[styles.card, style]}>
        {title}
        <Text variant="body" color={color.inkSecondary}>{t('loss.notEstimated')}</Text>
      </View>
    );
  }

  const kg = (n: number) => `${formatNumber(n)} kg`;
  const amount = (kgLost: number, rupees: number | null) =>
    rupees != null ? `${kg(kgLost)} · ${formatRupees(rupees)}` : kg(kgLost);
  const unit = impact.per_hectare
    ? t('loss.perHa')
    : t('loss.forPlot', { area: formatNumber(impact.area_ha, 2) });

  return (
    <View style={[styles.card, style]}>
      {title}
      <Text variant="meta" color={color.inkMuted}>{unit}</Text>

      <View style={styles.figureRow}>
        <Text variant="meta" color={color.inkSecondary}>{t('loss.untreated')}</Text>
        <Text variant="figureSmall">{amount(impact.kg_lost_untreated, impact.rupees_untreated)}</Text>
      </View>
      {impact.kg_lost_treated != null ? (
        <View style={styles.figureRow}>
          <Text variant="meta" color={color.inkSecondary}>{t('loss.treated')}</Text>
          <Text variant="figureSmall">{amount(impact.kg_lost_treated, impact.rupees_treated)}</Text>
        </View>
      ) : null}
      {impact.price_per_quintal == null ? (
        <Text variant="meta" color={color.inkMuted}>{t('loss.priceNA')}</Text>
      ) : null}
      {impact.treatment_delta_rupees != null ? (
        <Text variant="rowTitle" weight={700} color={color.sageDark}>
          {t('loss.save', { amount: formatRupees(impact.treatment_delta_rupees) })}
        </Text>
      ) : null}

      <Pressable
        onPress={() => setOpen((o) => !o)}
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        style={styles.expander}
      >
        <Text variant="secondary" color={color.accentDeep} style={[styles.flex, styles.underline]}>{t('loss.how')}</Text>
        <ChevronDown size={icon.size} color={color.accentDeep} strokeWidth={icon.stroke}
          style={open ? styles.flip : undefined} />
      </Pressable>
      {open ? (
        <View style={styles.details}>
          <Detail text={t('loss.baseline', {
            kg: formatNumber(impact.baseline_kg_ha), level: t(`level.${impact.baseline_level}`),
            years: impact.baseline_years, source: impact.baseline_source,
          })} />
          <Detail text={t('loss.lossPct', { pct: formatPercent(impact.loss_pct, 1), source: impact.loss_source })} />
          <Detail text={impact.price_per_quintal != null
            ? t(impact.price_is_seed ? 'loss.priceSeed' : 'loss.price', {
              price: formatRupees(impact.price_per_quintal),
              level: impact.price_level ? t(`level.${impact.price_level}`) : '',
              date: impact.price_date ? formatDate(lang, impact.price_date) : '',
            })
            : t('loss.priceNA')} />
          <Detail text={t('loss.efficacy', { pct: formatFraction(impact.control_efficacy) })} />
          <Detail text={t('loss.assumeTypical')} />
          <Detail text={t('loss.studies')} />
        </View>
      ) : null}
    </View>
  );
}

function Detail({ text }: { text: string }) {
  return <Text variant="meta" color={color.inkSecondary}>{`· ${text}`}</Text>;
}

const styles = StyleSheet.create({
  card: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 10 },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 10, flexWrap: 'wrap' },
  flex: { flex: 1 },
  // keeps its natural width so the chip wraps below it instead of squeezing the title mid-word (Tamil);
  // maxWidth lets a title wider than the whole row wrap between words
  titleText: { flexShrink: 0, maxWidth: '100%' },
  figureRow: { gap: 2 },
  expander: {
    flexDirection: 'row', alignItems: 'center', minHeight: 48, gap: 8,
    borderTopWidth: 1, borderTopColor: line.insideCard, marginTop: 4,
  },
  underline: { textDecorationLine: 'underline' },
  flip: { transform: [{ rotate: '180deg' }] },
  details: { gap: 6 },
});
