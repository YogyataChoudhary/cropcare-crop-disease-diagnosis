// Tile (Design System 6): crop and language tiles. `surface` fill, radius 24, min height 72, padding 14,
// optional 64 px thumbnail at left, label `tile`. Selected: 3 px `accent` inset outline.
import type { ReactNode } from 'react';
import { Image, Pressable, StyleSheet, View, type ImageSourcePropType, type StyleProp, type ViewStyle } from 'react-native';
import type { Lang } from '@shared/types';
import { color, radius, target } from '../theme';
import { Text } from './Text';

export interface TileProps {
  label: string;
  /** Second line (`secondary`), for example a plant part note. */
  sublabel?: string;
  thumbnail?: ImageSourcePropType;
  /** Any 64 px leading element instead of a thumbnail (an icon or an SVG). */
  leading?: ReactNode;
  selected?: boolean;
  disabled?: boolean;
  onPress?: () => void;
  /** Render the label in another language's font (language tiles). */
  labelLang?: Lang;
  accessibilityLabel?: string;
  style?: StyleProp<ViewStyle>;
  testID?: string;
}

export function Tile({
  label, sublabel, thumbnail, leading, selected, disabled, onPress, labelLang, accessibilityLabel, style, testID,
}: TileProps) {
  return (
    <Pressable
      testID={testID}
      onPress={disabled ? undefined : onPress}
      accessibilityRole="radio"
      accessibilityLabel={accessibilityLabel ?? (sublabel ? `${label}, ${sublabel}` : label)}
      accessibilityState={{ selected: !!selected, checked: !!selected, disabled: !!disabled }}
      style={({ pressed }) => [
        styles.tile,
        { backgroundColor: pressed && !disabled ? color.surfacePressed : color.surface },
        { borderColor: selected ? color.accent : 'transparent' },
        disabled ? styles.disabled : null,
        style,
      ]}
    >
      {thumbnail ? <Image source={thumbnail} style={styles.thumb} accessibilityIgnoresInvertColors /> : null}
      {!thumbnail && leading ? <View style={styles.thumbBox}>{leading}</View> : null}
      <View style={styles.text}>
        <Text variant="tile" lang={labelLang}>{label}</Text>
        {sublabel ? <Text variant="secondary" color={color.inkMuted}>{sublabel}</Text> : null}
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tile: {
    minHeight: target.tile, borderRadius: radius.tile, padding: 11, borderWidth: 3,   // 14 padding incl. 3 px outline
    flexDirection: 'row', alignItems: 'center', gap: 14,
  },
  thumb: { width: 64, height: 64, borderRadius: radius.thumb },
  thumbBox: { width: 64, height: 64, borderRadius: radius.thumb, alignItems: 'center', justifyContent: 'center' },
  text: { flex: 1, flexShrink: 1 },
  disabled: { opacity: 0.4 },
});
