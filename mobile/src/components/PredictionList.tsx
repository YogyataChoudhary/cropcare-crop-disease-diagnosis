// PredictionList (Design System 6): top-3 rows with name `rowTitle`, a probability bar
// (height 8, `accent` on `surfacePressed`, pill radius) and the % at right.
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { formatFraction } from '@shared/format';
import type { Prediction } from '@shared/types';
import { color, radius } from '../theme';
import { Text } from './Text';

export interface PredictionListProps {
  items: Prediction[];
  style?: StyleProp<ViewStyle>;
}

export function PredictionList({ items, style }: PredictionListProps) {
  return (
    <View style={[styles.list, style]}>
      {items.slice(0, 3).map((p) => {
        const pct = formatFraction(p.prob);
        return (
          <View key={p.class_id} style={styles.row} accessible accessibilityLabel={`${p.name}, ${pct}`}>
            <View style={styles.head}>
              <Text variant="rowTitle" style={styles.name}>{p.name}</Text>
              <Text variant="rowTitle" color={color.inkSecondary}>{pct}</Text>
            </View>
            <View style={styles.track}>
              <View style={[styles.fill, { width: `${Math.max(0, Math.min(1, p.prob)) * 100}%` }]} />
            </View>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  list: { gap: 14 },
  row: { gap: 6 },
  head: { flexDirection: 'row', alignItems: 'flex-start', gap: 12 },
  name: { flex: 1 },
  track: { height: 8, borderRadius: radius.pill, backgroundColor: color.surfacePressed, overflow: 'hidden' },
  fill: { height: 8, borderRadius: radius.pill, backgroundColor: color.accent },
});
