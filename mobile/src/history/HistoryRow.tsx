// One history row (FR-A70, Design System 6 ListRow + Chip): thumbnail, condition (status ok) or crop and
// plant part (other statuses), a band chip (ok with measured severity) or a status chip (Design System 2.6),
// date and district, plus "Referred" / "Expert reviewed" when set.
import { Image, StyleSheet, View } from 'react-native';
import type { Crop, DiagnosisListItem, Organ } from '@shared/types';
import { imageSource } from '../api';
import { Chip, ListRow } from '../components';
import { formatDateTime } from '../format';
import { useI18n } from '../i18n';
import { color, radius } from '../theme';

const THUMB = 56;

/** "Tomato leaf" in the user's language (word order differs per language, so one key per pair). */
export function cropOrgan(t: (k: string) => string, crop: Crop, organ: Organ): string {
  const key = `history.cropOrgan.${crop}.${organ}`;
  const s = t(key);
  return s === key ? `${t(`crop.${crop}`)} · ${t(`organ.${organ}`)}` : s;
}

export function HistoryRow({ item, onPress }: { item: DiagnosisListItem; onPress: () => void }) {
  const { t, lang } = useI18n();
  const named = item.status === 'ok' && item.top1;
  const where = cropOrgan(t, item.crop, item.organ);
  const title = named ? item.top1!.name : where;
  const place = item.region?.district ?? '';
  const line1 = named ? [where, place].filter(Boolean).join(' · ') : place;
  const flags = [
    item.reviewed ? t('history.reviewed') : item.referred ? t('history.referred') : null,
  ].filter(Boolean);
  const line2 = [formatDateTime(lang, item.created_at), ...flags].join(' · ');
  const meta = line1 ? `${line1}\n${line2}` : line2;

  let trailing = null;
  if (item.status !== 'ok') trailing = <Chip kind="status" status={item.status} style={styles.chip} />;
  else if (item.band) trailing = <Chip kind="band" band={item.band} style={styles.chip} />;

  const chipLabel = item.status !== 'ok' ? t(`status.${item.status}`) : item.band ? t(`band.${item.band}`) : '';
  return (
    <ListRow
      title={title}
      meta={meta}
      onPress={onPress}
      leading={
        <View style={styles.thumbBox}>
          <Image source={imageSource(item.thumb_url)} style={styles.thumb} resizeMode="cover"
            accessibilityIgnoresInvertColors />
        </View>
      }
      trailing={trailing ?? 'chevron'}
      accessibilityLabel={[title, chipLabel, line1, line2].filter(Boolean).join(', ')}
      accessibilityHint={t('history.openHint')}
      testID={`history-row-${item.id}`}
    />
  );
}

const styles = StyleSheet.create({
  thumbBox: { width: THUMB, height: THUMB, borderRadius: radius.thumb, overflow: 'hidden', backgroundColor: color.surfacePressed },
  thumb: { width: THUMB, height: THUMB },
  chip: { maxWidth: 112 },
});
