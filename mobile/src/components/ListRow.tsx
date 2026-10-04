// ListRow (Design System 6): `surface`, radius 24, min height 66 (settings rows 72), padding 16;
// leading thumbnail or icon; title `rowTitle`; meta `meta`; trailing chip or chevron.
import { ChevronRight } from 'lucide-react-native';
import type { ReactNode } from 'react';
import { Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { color, icon, radius, target } from '../theme';
import { Text } from './Text';

export interface ListRowProps {
  title: string;
  meta?: string;
  leading?: ReactNode;
  /** A chip or other element; 'chevron' draws chevron-right. */
  trailing?: ReactNode | 'chevron';
  onPress?: () => void;
  selected?: boolean;
  /** 'settings' rows are 72 tall (Design System 4.1). */
  size?: 'list' | 'settings';
  accessibilityLabel?: string;
  accessibilityHint?: string;
  style?: StyleProp<ViewStyle>;
  testID?: string;
}

export function ListRow({
  title, meta, leading, trailing, onPress, selected, size = 'list', accessibilityLabel, accessibilityHint, style, testID,
}: ListRowProps) {
  return (
    <Pressable
      testID={testID}
      onPress={onPress}
      disabled={!onPress}
      accessibilityRole={onPress ? 'button' : undefined}
      accessibilityLabel={accessibilityLabel ?? (meta ? `${title}, ${meta}` : title)}
      accessibilityHint={accessibilityHint}
      accessibilityState={selected !== undefined ? { selected } : undefined}
      style={({ pressed }) => [
        styles.row,
        { minHeight: size === 'settings' ? target.settingsRow : target.listRow },
        { backgroundColor: pressed && onPress ? color.surfacePressed : color.surface },
        { borderColor: selected ? color.accent : 'transparent' },
        style,
      ]}
    >
      {leading ? <View style={styles.leading}>{leading}</View> : null}
      <View style={styles.text}>
        <Text variant="rowTitle">{title}</Text>
        {meta ? <Text variant="meta" color={color.inkMuted}>{meta}</Text> : null}
      </View>
      {trailing === 'chevron' ? (
        <ChevronRight size={icon.size} color={color.inkMuted} strokeWidth={icon.stroke} />
      ) : trailing ? (
        <View>{trailing}</View>
      ) : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: {
    borderRadius: radius.card, padding: 13, borderWidth: 3,       // 16 padding incl. 3 px selection outline
    flexDirection: 'row', alignItems: 'center', gap: 12,
  },
  leading: { alignItems: 'center', justifyContent: 'center' },
  text: { flex: 1, flexShrink: 1, gap: 2 },
});
