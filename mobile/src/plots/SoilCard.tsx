// Modelled soil card on A13 (FR-A11, TDD 9.5): pH, organic carbon, nitrogen, clay, sand, labelled
// "Modelled soil estimate, ISRIC SoilGrids"; informational only. A null snapshot (SoilGrids failed or
// was slow at plot creation) shows "Soil data not available" with a retry: the server refetches soil on
// GET /plots/{id} (decisions 2026-10-04).
import { Sprout } from 'lucide-react-native';
import { StyleSheet, View } from 'react-native';
import type { SoilSnapshot } from '@shared/types';
import { Button, Text } from '../components';
import { useI18n } from '../i18n';
import { color, line, radius } from '../theme';
import { fixed } from './area';

export function SoilCard({ soil, onRetry, retrying }: {
  soil: SoilSnapshot | null; onRetry?: () => void; retrying?: boolean;
}) {
  const { t } = useI18n();
  const rows: [string, string][] = soil ? [
    [t('plots.soil.ph'), fixed(soil.ph, 1)],
    [t('plots.soil.soc'), `${fixed(soil.soc_g_kg, 1)} g/kg`],
    [t('plots.soil.n'), `${fixed(soil.n_g_kg, 2)} g/kg`],
    [t('plots.soil.clay'), `${fixed(soil.clay_pct, 0)}%`],
    [t('plots.soil.sand'), `${fixed(soil.sand_pct, 0)}%`],
  ] : [];
  return (
    <View style={styles.card} testID="plot-soil">
      <View style={styles.title}>
        <Sprout size={24} color={color.sageDark} strokeWidth={2.25} />
        <Text variant="sectionTitle" accessibilityRole="header" style={styles.flex}>{t('plots.soil.title')}</Text>
      </View>
      {soil ? (
        <>
          <View>
            {rows.map(([k, v], i) => (
              <View key={k} style={[styles.row, i > 0 ? styles.divider : null]} accessible accessibilityLabel={`${k}: ${v}`}>
                <Text variant="secondary" color={color.inkSecondary} style={styles.flex}>{k}</Text>
                <Text variant="rowTitle">{v}</Text>
              </View>
            ))}
          </View>
          <Text variant="meta" color={color.inkMuted}>{t('plots.soil.source')}</Text>
          <Text variant="meta" color={color.inkMuted}>{t('plots.soil.note')}</Text>
        </>
      ) : (
        <>
          <Text variant="body" color={color.inkSecondary}>{t('plots.soil.na')}</Text>
          {onRetry ? <Button label={t('plots.soil.retry')} variant="text" onPress={onRetry} loading={retrying} /> : null}
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 10 },
  title: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10 },
  divider: { borderTopWidth: 1, borderTopColor: line.insideCard },
  flex: { flex: 1 },
});
