// Select (Design System 6): looks like Field with chevron-down; opens a full-height bottom sheet with a
// search Field and a list of ListRows (FR-A05: states and districts searchable by typing).
import { AlertTriangle, ChevronDown, Search } from 'lucide-react-native';
import { useMemo, useState } from 'react';
import { ActivityIndicator, FlatList, Modal, Pressable, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useI18n } from '../i18n';
import { color, icon, line, radius, screenPad } from '../theme';
import { Field } from './Field';
import { Header } from './Header';
import { ListRow } from './ListRow';
import { Text } from './Text';

export interface SelectOption<V extends string | number = string> { value: V; label: string; meta?: string }

export interface SelectProps<V extends string | number = string> {
  label: string;
  value: V | null;
  options: SelectOption<V>[];
  onChange: (value: V) => void;
  placeholder?: string;
  /** Sheet title (defaults to the label). */
  title?: string;
  disabled?: boolean;
  loading?: boolean;
  error?: string | null;
  help?: string;
  /** Show the search field (default when there are more than 7 options). */
  searchable?: boolean;
  testID?: string;
}

export function Select<V extends string | number = string>({
  label, value, options, onChange, placeholder, title, disabled, loading, error, help, searchable, testID,
}: SelectProps<V>) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const selected = options.find((o) => o.value === value) ?? null;
  const showSearch = searchable ?? options.length > 7;
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? options.filter((o) => `${o.label} ${o.meta ?? ''}`.toLowerCase().includes(q)) : options;
  }, [options, query]);
  const inactive = disabled || loading;

  const close = () => { setOpen(false); setQuery(''); };

  return (
    <View style={styles.wrap}>
      <Text variant="meta" color={color.inkMuted}>{label}</Text>
      <Pressable
        testID={testID}
        onPress={inactive ? undefined : () => setOpen(true)}
        accessibilityRole="button"
        accessibilityLabel={`${label}: ${selected?.label ?? placeholder ?? t('select.placeholder')}`}
        accessibilityHint={error ?? help}
        accessibilityState={{ disabled: !!inactive, expanded: open }}
        style={({ pressed }) => [
          styles.control,
          { backgroundColor: pressed ? color.surfacePressed : color.surface },
          disabled ? styles.disabled : null,
        ]}
      >
        <Text
          variant="body"
          color={selected ? color.ink : color.inkMuted}
          style={[styles.value, { lineHeight: undefined }]}
        >
          {selected?.label ?? placeholder ?? t('select.placeholder')}
        </Text>
        {loading ? (
          <ActivityIndicator color={color.inkMuted} />
        ) : (
          <ChevronDown size={icon.size} color={color.ink} strokeWidth={icon.stroke} />
        )}
      </Pressable>
      {error ? (
        <View style={styles.msg} accessibilityLiveRegion="polite">
          <AlertTriangle size={16} color={color.accentDeep} strokeWidth={2.25} />
          <Text variant="meta" color={color.accentDeep} style={styles.msgText}>{error}</Text>
        </View>
      ) : help ? (
        <Text variant="meta" color={color.inkMuted}>{help}</Text>
      ) : null}

      <Modal visible={open} animationType="slide" onRequestClose={close} statusBarTranslucent>
        <SafeAreaView style={styles.sheet} edges={['top', 'bottom']}>
          <View style={styles.sheetHead}>
            <Header title={title ?? label} onBack={close} backIcon="close" />
            {showSearch ? (
              <View>
                <Field
                  label={t('select.search')}
                  value={query}
                  onChangeText={setQuery}
                  autoCorrect={false}
                  autoCapitalize="none"
                  returnKeyType="search"
                  placeholder={t('select.searchPlaceholder')}
                />
                <View pointerEvents="none" style={styles.searchIcon}>
                  <Search size={20} color={color.inkMuted} strokeWidth={icon.stroke} />
                </View>
              </View>
            ) : null}
          </View>
          <FlatList
            data={filtered}
            keyExtractor={(o) => String(o.value)}
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={styles.list}
            ItemSeparatorComponent={Separator}
            ListEmptyComponent={
              <Text variant="secondary" color={color.inkMuted} align="center" style={styles.empty}>
                {t('select.empty')}
              </Text>
            }
            renderItem={({ item }) => (
              <ListRow
                title={item.label}
                meta={item.meta}
                selected={item.value === value}
                onPress={() => { onChange(item.value); close(); }}
              />
            )}
          />
        </SafeAreaView>
      </Modal>
    </View>
  );
}

function Separator() {
  return <View style={styles.sep} />;
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  control: {
    minHeight: 56, borderRadius: radius.pill, paddingHorizontal: 18, paddingVertical: 10,
    borderWidth: 1.5, borderColor: line.control, flexDirection: 'row', alignItems: 'center', gap: 10,
  },
  value: { flex: 1 },
  disabled: { opacity: 0.4 },
  msg: { flexDirection: 'row', alignItems: 'flex-start', gap: 6, paddingTop: 2 },
  msgText: { flex: 1 },
  sheet: { flex: 1, backgroundColor: color.ground },
  sheetHead: { paddingHorizontal: screenPad.h, gap: 14, paddingBottom: 14 },
  searchIcon: { position: 'absolute', right: 20, bottom: 18 },
  list: { paddingHorizontal: screenPad.h, paddingBottom: 30 },
  sep: { height: 8 },
  empty: { paddingTop: 30 },
});
