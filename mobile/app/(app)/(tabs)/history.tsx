// A10 History (FR-A70): the farmer's diagnoses, newest first; thumbnail, condition or status, band or
// status chip, date, district; filter chips (min height 48) for crop and status; pull to refresh; pages of
// 20 loaded on scroll; refetched when the tab regains focus (a new diagnosis) or the language changes.
import { router, useFocusEffect } from 'expo-router';
import { AlertTriangle, Camera, Filter, History as HistoryIcon } from 'lucide-react-native';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, FlatList, RefreshControl, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import type { Crop, DiagnosisListItem, Status } from '@shared/types';
import { statusSortKey } from '@shared/severity';
import { AbortedError, toApiError } from '@/src/api';
import { Chip, EmptyState, Header, Text } from '@/src/components';
import { fetchHistoryPage, HISTORY_PAGE_SIZE, type HistoryFilters } from '@/src/history/api';
import { HistoryRow } from '@/src/history/HistoryRow';
import { useI18n } from '@/src/i18n';
import { color, screenPad } from '@/src/theme';

const CROPS: Crop[] = ['tomato', 'potato', 'maize'];
// Status filter chips in the Design System 2.6 order (ok results first, then the neutral groups).
const STATUSES: Status[] = (['ok', 'uncertain', 'unknown', 'not_plant', 'bad_quality', 'error'] as Status[])
  .sort((a, b) => statusSortKey(a, null) - statusSortKey(b, null));

type Load = 'idle' | 'initial' | 'refresh' | 'silent' | 'more';

export default function HistoryTab() {
  const { t, lang } = useI18n();
  const [filters, setFilters] = useState<HistoryFilters>({ crop: null, status: null });
  const [items, setItems] = useState<DiagnosisListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [load, setLoad] = useState<Load>('initial');
  const [error, setError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const ctrl = useRef<AbortController | null>(null);
  const loadingMore = useRef(false);

  const fetchPage = useCallback(async (p: number, mode: Load) => {
    // A page-1 load cancels everything in flight; "more" rides on the current list's controller, so a
    // filter change also drops a pending next page.
    if (mode !== 'more') { ctrl.current?.abort(); ctrl.current = new AbortController(); }
    const c = ctrl.current ?? (ctrl.current = new AbortController());
    if (mode !== 'silent') setLoad(mode);
    setError(null);
    try {
      const res = await fetchHistoryPage(filters, p, lang, c.signal);
      setItems((prev) => (p === 1 ? res.items : [...prev, ...res.items.filter((i) => !prev.some((x) => x.id === i.id))]));
      setTotal(res.total);
      setPage(p);
      setLoaded(true);
    } catch (e) {
      if (e instanceof AbortedError) return;
      setError(t(toApiError(e).messageKey));
    } finally {
      if (ctrl.current === c) setLoad('idle');
      if (mode === 'more') loadingMore.current = false;
    }
  }, [filters, lang, t]);

  // First load and every filter or language change.
  useEffect(() => {
    void fetchPage(1, 'initial');
    return () => ctrl.current?.abort();
  }, [fetchPage]);

  // Coming back to the tab (for example after a new diagnosis): refresh page 1 quietly.
  const first = useRef(true);
  useFocusEffect(useCallback(() => {
    if (first.current) { first.current = false; return; }
    void fetchPage(1, 'silent');
  }, [fetchPage]));

  const onEnd = () => {
    if (loadingMore.current || load !== 'idle' || error || items.length >= total) return;
    loadingMore.current = true;
    void fetchPage(page + 1, 'more');
  };

  const filtered = filters.crop !== null || filters.status !== null;
  const setCrop = (crop: Crop | null) => setFilters((f) => ({ ...f, crop }));
  const setStatus = (status: Status | null) => setFilters((f) => ({ ...f, status }));

  const header = (
    <View style={styles.head}>
      <Header title={t('tab.history')} onBack={null} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}
        style={styles.bleed} accessibilityLabel={t('history.filter.crop')}>
        <Chip kind="filter" label={t('history.filter.allCrops')} selected={filters.crop === null}
          onPress={() => setCrop(null)} testID="history-crop-all" />
        {CROPS.map((c) => (
          <Chip key={c} kind="filter" label={t(`crop.${c}`)} selected={filters.crop === c}
            onPress={() => setCrop(filters.crop === c ? null : c)} testID={`history-crop-${c}`} />
        ))}
      </ScrollView>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}
        style={styles.bleed} accessibilityLabel={t('history.filter.status')}>
        <Chip kind="filter" label={t('history.filter.allResults')} selected={filters.status === null}
          onPress={() => setStatus(null)} testID="history-status-all" />
        {STATUSES.map((s) => (
          <Chip key={s} kind="filter" label={t(`history.filter.status.${s}`)} selected={filters.status === s}
            onPress={() => setStatus(filters.status === s ? null : s)} testID={`history-status-${s}`} />
        ))}
      </ScrollView>
      {loaded && total > 0 ? (
        <Text variant="meta" color={color.inkMuted} accessibilityLiveRegion="polite">
          {t(total === 1 ? 'history.count.one' : 'history.count', { n: total })}
        </Text>
      ) : null}
    </View>
  );

  let empty = null;
  if (load === 'initial' && !loaded) {
    empty = <ActivityIndicator color={color.inkMuted} style={styles.spinner} accessibilityLabel={t('common.loading')} />;
  } else if (error && items.length === 0) {
    empty = <EmptyState icon={AlertTriangle} title={t('history.error.title')} text={error}
      action={{ label: t('common.retry'), onPress: () => fetchPage(1, 'initial'), variant: 'outline' }} />;
  } else if (filtered) {
    empty = <EmptyState icon={Filter} title={t('history.emptyFiltered.title')} text={t('history.emptyFiltered.body')}
      action={{ label: t('history.clearFilters'), onPress: () => setFilters({ crop: null, status: null }), variant: 'outline' }} />;
  } else {
    empty = <EmptyState icon={HistoryIcon} title={t('history.empty.title')} text={t('history.empty.body')}
      action={{ label: t('history.empty.action'), icon: Camera, onPress: () => router.navigate('/diagnose') }} />;
  }

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      <FlatList
        data={items}
        keyExtractor={(i) => i.id}
        renderItem={({ item }) => (
          <HistoryRow item={item}
            onPress={() => router.push({ pathname: '/history/[id]', params: { id: item.id } })} />
        )}
        ListHeaderComponent={header}
        ListEmptyComponent={empty}
        ListFooterComponent={
          load === 'more' ? <ActivityIndicator color={color.inkMuted} style={styles.more} />
          : error && items.length > 0 ? (
            <EmptyState icon={AlertTriangle} title={error}
              action={{ label: t('common.retry'), onPress: () => fetchPage(page + 1, 'more'), variant: 'outline' }} />
          ) : null
        }
        ItemSeparatorComponent={Separator}
        contentContainerStyle={styles.list}
        onEndReached={onEnd}
        onEndReachedThreshold={0.5}
        initialNumToRender={HISTORY_PAGE_SIZE}
        refreshControl={
          <RefreshControl refreshing={load === 'refresh'} onRefresh={() => fetchPage(1, 'refresh')}
            colors={[color.accent]} progressBackgroundColor={color.surface} />
        }
        testID="history-list"
      />
    </SafeAreaView>
  );
}

function Separator() {
  return <View style={styles.sep} />;
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.ground },
  list: { paddingHorizontal: screenPad.h, paddingBottom: 24, flexGrow: 1 },
  head: { gap: 12, paddingBottom: 16 },
  bleed: { marginHorizontal: -screenPad.h },
  chips: { gap: 8, paddingHorizontal: screenPad.h },
  sep: { height: 10 },
  spinner: { paddingVertical: 46 },
  more: { paddingVertical: 20 },
});
