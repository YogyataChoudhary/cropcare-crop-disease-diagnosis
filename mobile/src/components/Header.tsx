// Header (Design System 6): back button (48 px `surface` circle with chevron-left) + title `screenTitle`.
// Optional small `label` line above the title (for example "Tomato · Leaf") and a trailing element.
import { router } from 'expo-router';
import { ChevronLeft, X } from 'lucide-react-native';
import type { ReactNode } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { useI18n } from '../i18n';
import { color, icon } from '../theme';
import { Text } from './Text';

export interface HeaderProps {
  title?: string;
  label?: string;
  /** Default: router.back(). Pass null to hide the back button. */
  onBack?: (() => void) | null;
  /** 'close' shows an X (sheets and modals). */
  backIcon?: 'back' | 'close';
  trailing?: ReactNode;
}

export function Header({ title, label, onBack, backIcon = 'back', trailing }: HeaderProps) {
  const { t } = useI18n();
  const back = onBack === undefined ? (router.canGoBack() ? () => router.back() : null) : onBack;
  const Icon = backIcon === 'close' ? X : ChevronLeft;
  return (
    <View style={styles.wrap}>
      {back || trailing ? (
      <View style={styles.row}>
        {back ? (
          <Pressable
            onPress={back}
            accessibilityRole="button"
            accessibilityLabel={backIcon === 'close' ? t('common.close') : t('common.back')}
            hitSlop={8}
            style={({ pressed }) => [styles.back, { backgroundColor: pressed ? color.surfacePressed : color.surface }]}
          >
            <Icon size={icon.size} color={color.ink} strokeWidth={icon.stroke} />
          </Pressable>
        ) : null}
        <View style={styles.spacer} />
        {trailing}
      </View>
      ) : null}
      {label ? <Text variant="label" color={color.accentDeep}>{label}</Text> : null}
      {title ? <Text variant="screenTitle" accessibilityRole="header">{title}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6, paddingTop: 20 },
  row: { flexDirection: 'row', alignItems: 'center', minHeight: 48 },
  back: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  spacer: { flex: 1 },
});
