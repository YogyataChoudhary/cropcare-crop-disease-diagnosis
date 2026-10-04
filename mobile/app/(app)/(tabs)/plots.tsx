// A12 Plots (FR-A11): name, crop, district, area and the last diagnosis band per plot; "Add plot" opens
// the create form. Refetched on focus (after create, edit, delete or a new diagnosis) and on pull.
import { router, useFocusEffect } from 'expo-router';
import { AlertTriangle, LayoutGrid, Plus } from 'lucide-react-native';
import { useCallback, useState } from 'react';
import { ActivityIndicator, FlatList, RefreshControl, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import type { Plot } from '@shared/types';
import { api, toApiError } from '@/src/api';
import { Button, EmptyState, Header } from '@/src/components';
import { useI18n } from '@/src/i18n';
import { PlotRow } from '@/src/plots/PlotRow';
import { color, screenPad } from '@/src/theme';

export default function PlotsTab() {
  const { t } = useI18n();
  const [plots, setPlots] = useState<Plot[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (pull = false) => {
    if (pull) setRefreshing(true);
    setError(null);
    try {
      setPlots(await api.plots());
    } catch (e) {
      setError(t(toApiError(e).messageKey));
    } finally {
      setRefreshing(false);
    }
  }, [t]);

  useFocusEffect(useCallback(() => { void load(); }, [load]));

  const add = () => router.push('/plot/new');
  const hasPlots = !!plots && plots.length > 0;

  let empty = null;
  if (plots === null && !error) {
    empty = <ActivityIndicator color={color.inkMuted} style={styles.spinner} accessibilityLabel={t('common.loading')} />;
  } else if (error && !hasPlots) {
    empty = <EmptyState icon={AlertTriangle} title={t('plots.error.title')} text={error}
      action={{ label: t('common.retry'), onPress: () => load(), variant: 'outline' }} />;
  } else {
    empty = <EmptyState icon={LayoutGrid} title={t('plots.empty.title')} text={t('plots.empty.body')}
      action={{ label: t('plots.add'), icon: Plus, onPress: add }} />;
  }

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      <FlatList
        data={plots ?? []}
        keyExtractor={(p) => String(p.id)}
        renderItem={({ item }) => (
          <PlotRow plot={item} onPress={() => router.push({ pathname: '/plot/[id]', params: { id: String(item.id) } })} />
        )}
        ListHeaderComponent={<View style={styles.head}><Header title={t('tab.plots')} onBack={null} /></View>}
        ListEmptyComponent={empty}
        ItemSeparatorComponent={Separator}
        contentContainerStyle={styles.list}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={() => load(true)} colors={[color.accent]}
            progressBackgroundColor={color.surface} />
        }
        testID="plots-list"
      />
      {hasPlots ? (
        <View style={styles.footer}>
          <Button label={t('plots.add')} icon={Plus} onPress={add} testID="plots-add" />
        </View>
      ) : null}
    </SafeAreaView>
  );
}

function Separator() {
  return <View style={styles.sep} />;
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.ground },
  list: { paddingHorizontal: screenPad.h, paddingBottom: 24, flexGrow: 1 },
  head: { paddingBottom: 16 },
  sep: { height: 10 },
  spinner: { paddingVertical: 46 },
  footer: { paddingHorizontal: screenPad.h, paddingTop: 10, paddingBottom: 14, backgroundColor: color.ground },
});
