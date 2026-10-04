// A13 Plot detail / edit (FR-A11, FR-A12): crop, district, area, last diagnosis, the modelled soil card
// (or "Soil data not available"; GET /plots/{id} retries SoilGrids, so a refetch can fill it later), edit
// (name, region, area; crop is fixed) and delete with confirmation. Diagnoses of a deleted plot stay in
// history without the plot link (server: plot_id -> NULL).
import { router, useLocalSearchParams } from 'expo-router';
import { AlertTriangle, Pencil, Trash2 } from 'lucide-react-native';
import { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator, Alert, Image, KeyboardAvoidingView, RefreshControl, ScrollView, StyleSheet, View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import type { Plot } from '@shared/types';
import { api, toApiError, type PlotPatch } from '@/src/api';
import { Button, Chip, EmptyState, Header, Text } from '@/src/components';
import { formatDateTime } from '@/src/format';
import { useI18n } from '@/src/i18n';
import { fixed, formatHa, haToAcres } from '@/src/plots/area';
import { CROP_IMAGE } from '@/src/diagnose/crops';
import { PlotForm, type PlotFormValues } from '@/src/plots/PlotForm';
import { SoilCard } from '@/src/plots/SoilCard';
import { color, line, radius, screenPad } from '@/src/theme';

export default function PlotDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const plotId = Number(id);
  const { t, lang } = useI18n();
  const [plot, setPlot] = useState<Plot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const load = useCallback(async (pull = false) => {
    if (!Number.isFinite(plotId)) { setError(t('error.not_found')); return; }
    if (pull) setRefreshing(true);
    setError(null);
    try {
      setPlot(await api.plot(plotId));
    } catch (e) {
      setError(t(toApiError(e).messageKey));
    } finally {
      setRefreshing(false);
    }
  }, [plotId, t]);

  useEffect(() => { void load(); }, [load]);

  const save = async (v: PlotFormValues) => {
    if (!plot) return;
    const patch: PlotPatch = {};
    if (v.name !== plot.name) patch.name = v.name;
    if (Math.abs(v.area_ha - plot.area_ha) > 1e-6) patch.area_ha = v.area_ha;
    const moved = v.state !== plot.region.state || v.district !== plot.region.district;
    if (moved) { patch.state = v.state; patch.district = v.district; }
    if (v.lat != null && v.lon != null) { patch.lat = v.lat; patch.lon = v.lon; }
    else if (moved && plot.lat != null) {
      // A district picked by hand: the old GPS point no longer describes the plot. PlotPatch types lat/lon
      // as numbers, but the server accepts null for both (clears them).
      Object.assign(patch, { lat: null, lon: null });
    }
    if (Object.keys(patch).length > 0) {
      const updated = await api.updatePlot(plot.id, patch);
      setPlot(updated);
      // A moved plot has its soil cleared by the server; GET /plots/{id} fetches the new snapshot.
      if (updated.soil === null) void load();
    }
    setEditing(false);
  };

  const confirmDelete = () => {
    if (!plot) return;
    Alert.alert(
      t('plots.delete.title'),
      t('plots.delete.body', { name: plot.name }),
      [
        { text: t('common.cancel'), style: 'cancel' },
        {
          text: t('plots.delete.confirm'), style: 'destructive', onPress: async () => {
            setDeleting(true);
            setDeleteError(null);
            try {
              await api.deletePlot(plot.id);
              if (router.canGoBack()) router.back(); else router.replace('/plots');
            } catch (e) {
              setDeleteError(t(toApiError(e).messageKey));
              setDeleting(false);
            }
          },
        },
      ],
      { cancelable: true },
    );
  };

  let body;
  if (!plot) {
    body = error ? (
      <EmptyState icon={AlertTriangle} title={t('plots.error.detail')} text={error}
        action={{ label: t('common.retry'), onPress: () => load(), variant: 'outline' }} />
    ) : <ActivityIndicator color={color.inkMuted} style={styles.spinner} accessibilityLabel={t('common.loading')} />;
  } else if (editing) {
    body = (
      <PlotForm
        editing
        initial={{
          name: plot.name, crop: plot.crop, area_ha: plot.area_ha,
          region: { state: plot.region.state, district: plot.region.district, lat: null, lon: null },
        }}
        submitLabel={t('common.save')}
        busyHint={t('plots.new.soilHint')}
        onSubmit={save}
        onCancel={() => setEditing(false)}
      />
    );
  } else {
    const acres = haToAcres(plot.area_ha);
    body = (
      <>
        <View style={styles.card}>
          <View style={styles.cropRow}>
            <Image source={CROP_IMAGE[plot.crop]} style={styles.thumb} accessibilityIgnoresInvertColors />
            <View style={styles.flex}>
              <Text variant="label" color={color.accentDeep}>{t('plots.crop')}</Text>
              <Text variant="rowTitle">{t(`crop.${plot.crop}`)}</Text>
            </View>
          </View>
          <InfoRow label={t('plots.region')} value={`${plot.region.district}, ${plot.region.state}`} />
          <InfoRow label={t('plots.area')}
            value={`${t('plots.haValue', { ha: formatHa(plot.area_ha) })} (${t('plots.acreValue', { acres: fixed(acres, 1) })})`} />
          <InfoRow label={t('plots.location')}
            value={plot.lat != null ? t('plots.location.gps') : t('plots.location.district')} />
          <View style={[styles.info, styles.divider]}>
            <Text variant="meta" color={color.inkMuted}>{t('plots.last')}</Text>
            {plot.last_diagnosis_at ? (
              <View style={styles.lastRow}>
                {plot.last_status && plot.last_status !== 'ok' ? <Chip kind="status" status={plot.last_status} />
                  : plot.last_band ? <Chip kind="band" band={plot.last_band} /> : null}
                <Text variant="secondary" style={styles.flex}>{formatDateTime(lang, plot.last_diagnosis_at)}</Text>
              </View>
            ) : <Text variant="secondary">{t('plots.noDiagnosis')}</Text>}
          </View>
        </View>

        <SoilCard soil={plot.soil} onRetry={() => load(true)} retrying={refreshing} />

        <Button label={t('plots.edit')} variant="outline" icon={Pencil} onPress={() => setEditing(true)}
          testID="plot-edit" />
        <Button label={t('plots.delete.button')} variant="text" icon={Trash2} onPress={confirmDelete}
          loading={deleting} testID="plot-delete" />
        {deleteError ? <Text variant="meta" color={color.accentDeep}>{deleteError}</Text> : null}
      </>
    );
  }

  return (
    <SafeAreaView style={styles.root} edges={['top', 'bottom']}>
      <KeyboardAvoidingView style={styles.flex} behavior="padding">
      <ScrollView
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        refreshControl={editing ? undefined : (
          <RefreshControl refreshing={refreshing} onRefresh={() => load(true)} colors={[color.accent]}
            progressBackgroundColor={color.surface} />
        )}
        testID="plot-detail"
      >
        <Header
          title={editing ? t('plots.editTitle') : plot?.name}
          onBack={editing ? () => setEditing(false) : undefined}
        />
        {body}
      </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <View style={[styles.info, styles.divider]} accessible accessibilityLabel={`${label}: ${value}`}>
      <Text variant="meta" color={color.inkMuted}>{label}</Text>
      <Text variant="secondary">{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.ground },
  content: { paddingHorizontal: screenPad.h, paddingBottom: 30, gap: 16 },
  spinner: { paddingVertical: 46 },
  card: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 4 },
  cropRow: { flexDirection: 'row', alignItems: 'center', gap: 14, paddingBottom: 10 },
  thumb: { width: 56, height: 56, borderRadius: radius.thumb },
  info: { gap: 2, paddingVertical: 10 },
  divider: { borderTopWidth: 1, borderTopColor: line.insideCard },
  lastRow: { flexDirection: 'row', alignItems: 'center', gap: 10, flexWrap: 'wrap' },
  flex: { flex: 1 },
});
