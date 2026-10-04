// EmptyState (Design System 6): centred 48 icon in `inkMuted`, `sectionTitle`, `secondary` text, optional button.
import type { LucideIcon } from 'lucide-react-native';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { color } from '../theme';
import { Button, type ButtonVariant } from './Button';
import { Text } from './Text';

export interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  text?: string;
  action?: { label: string; onPress: () => void; variant?: ButtonVariant; icon?: LucideIcon };
  style?: StyleProp<ViewStyle>;
}

export function EmptyState({ icon: Icon, title, text, action, style }: EmptyStateProps) {
  return (
    <View style={[styles.wrap, style]}>
      <Icon size={48} color={color.inkMuted} strokeWidth={2.25} />
      <Text variant="sectionTitle" align="center" accessibilityRole="header">{title}</Text>
      {text ? <Text variant="secondary" color={color.inkSecondary} align="center">{text}</Text> : null}
      {action ? (
        <Button label={action.label} onPress={action.onPress} variant={action.variant ?? 'primary'}
          icon={action.icon} style={styles.button} />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: 'center', justifyContent: 'center', gap: 10, paddingVertical: 34, paddingHorizontal: 10 },
  button: { marginTop: 10, alignSelf: 'stretch' },
});
