// Expert review block on A11 (FR-A71): "Expert confirmed" or "Expert says: <label>", the reviewer's note,
// reviewer and date. `surface` card, radius 28 (Design System 4); sage tick for confirmed.
import { Check, Pencil } from 'lucide-react-native';
import { StyleSheet, View } from 'react-native';
import type { Review } from '@shared/types';
import { Text } from '../components';
import { formatDate } from '../format';
import { useI18n } from '../i18n';
import { color, radius } from '../theme';

export function ReviewBlock({ review }: { review: Review }) {
  const { t, lang } = useI18n();
  let title: string;
  switch (review.verdict) {
    case 'confirmed': title = t('history.review.confirmed'); break;
    case 'corrected':
      title = t('history.review.says', { label: review.label_name ?? t('history.review.otherCondition') }); break;
    case 'new_condition': title = t('history.review.says', { label: t('history.review.newCondition') }); break;
    case 'unusable': title = t('history.review.says', { label: t('history.review.unusable') }); break;
  }
  const Icon = review.verdict === 'confirmed' ? Check : Pencil;
  const by = t('history.review.by', { name: review.reviewer, date: formatDate(lang, review.created_at) });
  return (
    <View style={styles.card} accessible accessibilityLabel={[title, review.note, by].filter(Boolean).join('. ')}
      testID="history-review">
      <Text variant="label" color={color.accentDeep}>{t('history.review.label')}</Text>
      <View style={styles.row}>
        <View style={[styles.icon, { backgroundColor: review.verdict === 'confirmed' ? color.sageDark : color.ink }]}>
          <Icon size={20} color={color.ground} strokeWidth={2.25} />
        </View>
        <Text variant="rowTitle" style={styles.flex}>{title}</Text>
      </View>
      {review.note ? <Text variant="body" color={color.inkSecondary}>{review.note}</Text> : null}
      <Text variant="meta" color={color.inkMuted}>{by}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 10 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  icon: { width: 34, height: 34, borderRadius: 17, alignItems: 'center', justifyContent: 'center' },
  flex: { flex: 1 },
});
