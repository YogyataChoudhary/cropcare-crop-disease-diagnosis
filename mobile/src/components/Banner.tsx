// Banner (Design System 6): info (`sagePale` / `sageDeep`) and notice (`surfacePressed` / `inkSecondary`;
// evidence limited, machine translated). Radius 20, padding 14, icon 20.
import { Info, type LucideIcon } from 'lucide-react-native';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { color } from '../theme';
import { Text } from './Text';

export interface BannerProps {
  tone?: 'info' | 'notice';
  text: string;
  title?: string;
  icon?: LucideIcon;
  style?: StyleProp<ViewStyle>;
}

export function Banner({ tone = 'info', text, title, icon, style }: BannerProps) {
  const fill = tone === 'info' ? color.sagePale : color.surfacePressed;
  const ink = tone === 'info' ? color.sageDeep : color.inkSecondary;
  const Icon = icon ?? Info;
  return (
    <View style={[styles.banner, { backgroundColor: fill }, style]} accessible accessibilityRole="text"
      accessibilityLabel={title ? `${title}. ${text}` : text}>
      <Icon size={20} color={ink} strokeWidth={2.25} />
      <View style={styles.text}>
        {title ? <Text variant="rowTitle" color={ink}>{title}</Text> : null}
        <Text variant="secondary" color={ink}>{text}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: { borderRadius: 20, padding: 14, flexDirection: 'row', alignItems: 'flex-start', gap: 10 },
  text: { flex: 1, gap: 2 },
});
