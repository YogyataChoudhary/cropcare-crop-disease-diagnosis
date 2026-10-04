// SourceLine (Design System 6): book-open 16 + source title `meta` in `inkMuted`, external-link 14;
// "(international guidance)" appended for non-India sources. Tapping opens the URL (FR-A43).
import { BookOpen, ExternalLink } from 'lucide-react-native';
import { Linking, Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import type { SourceRef } from '@shared/types';
import { useI18n } from '../i18n';
import { color } from '../theme';
import { Text } from './Text';

export interface SourceLineProps {
  source: Pick<SourceRef, 'title' | 'url' | 'region'> & Partial<SourceRef>;
  /** Text colour; `onDeep` for the `accentDeepest` advice panel. */
  tone?: 'default' | 'onDeep';
  style?: StyleProp<ViewStyle>;
}

export function SourceLine({ source, tone = 'default', style }: SourceLineProps) {
  const { t } = useI18n();
  const ink = tone === 'onDeep' ? color.accentPaler : color.inkMuted;
  const text = source.region === 'non_india' ? `${source.title} ${t('source.international')}` : source.title;
  const open = source.url ? () => { Linking.openURL(source.url!).catch(() => {}); } : undefined;
  return (
    <Pressable
      onPress={open}
      disabled={!open}
      accessibilityRole={open ? 'link' : 'text'}
      accessibilityLabel={t('source.a11y', { title: text })}
      hitSlop={{ top: 12, bottom: 12 }}
      style={[styles.row, style]}
    >
      <BookOpen size={16} color={ink} strokeWidth={2.25} style={styles.icon} />
      <View style={styles.text}>
        <Text variant="meta" color={ink}>
          {text}
        </Text>
      </View>
      {open ? <ExternalLink size={14} color={ink} strokeWidth={2.25} style={styles.icon} /> : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: 6, minHeight: 24 },
  icon: { marginTop: 3 },
  text: { flex: 1 },
});
