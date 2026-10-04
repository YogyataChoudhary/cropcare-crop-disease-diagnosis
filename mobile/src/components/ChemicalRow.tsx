// ChemicalRow (Design System 6, FR-A41): rows inside the advice panel (`accentDeepest`, radius 28).
// Active ingredient `rowTitle` in `ground`; formulation and dose `secondary` in `accentPaler`;
// "Wait before harvest: 10 days" `meta`; CIBRC status with the list date; `not_confirmed` rows add a note
// in `accentPale` with alert-triangle. ChemicalPanel is the panel that holds the rows.
import { AlertTriangle, Check } from 'lucide-react-native';
import type { ReactNode } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { formatNumber } from '@shared/format';
import type { ChemicalLine } from '@shared/types';
import { formatDate } from '../format';
import { useI18n } from '../i18n';
import { color, line, radius } from '../theme';
import { SourceLine } from './SourceLine';
import { Text } from './Text';

export function ChemicalPanel({ title, children, style }: { title?: string; children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[styles.panel, style]}>
      {title ? <Text variant="sectionTitle" color={color.ground} accessibilityRole="header">{title}</Text> : null}
      {children}
    </View>
  );
}

export interface ChemicalRowProps {
  item: ChemicalLine;
  /** Draw a divider above (every row after the first). */
  divider?: boolean;
}

export function ChemicalRow({ item, divider }: ChemicalRowProps) {
  const { t, lang } = useI18n();
  const listDate = item.cibrc_source?.list_date;
  return (
    <View style={[styles.row, divider ? styles.divider : null]}>
      <Text variant="rowTitle" color={color.ground}>{item.active}</Text>
      <Text variant="secondary" color={color.accentPaler}>{`${item.formulation} · ${item.dose}`}</Text>
      <Text variant="meta" color={color.ground}>
        {item.phi_days != null
          ? t('chemical.phi', { days: formatNumber(item.phi_days) })
          : t('chemical.phiUnknown')}
      </Text>
      {item.cibrc === 'confirmed' ? (
        <View style={styles.status}>
          <Check size={16} color={color.accentPaler} strokeWidth={2.25} />
          <Text variant="meta" color={color.accentPaler} style={styles.flex}>
            {listDate ? t('chemical.cibrcDated', { date: formatDate(lang, listDate) }) : t('chemical.cibrc')}
          </Text>
        </View>
      ) : (
        <View style={styles.status}>
          <AlertTriangle size={16} color={color.accentPale} strokeWidth={2.25} />
          <Text variant="meta" color={color.accentPale} style={styles.flex}>{t('chemical.notConfirmed')}</Text>
        </View>
      )}
      <SourceLine source={item.source} tone="onDeep" />
      {item.cibrc_source && item.cibrc_source.key !== item.source.key ? (
        <SourceLine source={item.cibrc_source} tone="onDeep" />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  panel: { backgroundColor: color.accentDeepest, borderRadius: radius.cardLg, padding: 22, gap: 4 },
  row: { gap: 4, paddingVertical: 12 },
  divider: { borderTopWidth: 1, borderTopColor: line.onDark },
  status: { flexDirection: 'row', alignItems: 'flex-start', gap: 6 },
  flex: { flex: 1 },
});
