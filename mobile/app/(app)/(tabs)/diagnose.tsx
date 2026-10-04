// A5 Diagnose (FR-A20 to FR-A22): crop tiles with photos, plant part from /taxonomy (Leaf for all crops;
// Tuber for potato only, disabled while /taxonomy reports it off), optional plot of the chosen crop.
// "No plot": the server uses the GPS district, else the profile district. Never sends a state or district.
import { router, useFocusEffect } from 'expo-router';
import { AlertTriangle, Leaf, Sprout } from 'lucide-react-native';
import { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { formatNumber } from '@shared/format';
import type { Crop, Organ, Plot } from '@shared/types';
import { api } from '@/src/api';
import { useAuth } from '@/src/auth';
import { Button, Header, Screen, Select, Text, Tile } from '@/src/components';
import { CROP_IMAGE, CROPS } from '@/src/diagnose/crops';
import { flow, useFlow } from '@/src/diagnose/flow';
import { useTaxonomy } from '@/src/diagnose/taxonomy';
import { useI18n } from '@/src/i18n';
import { color, icon } from '@/src/theme';

const ORGANS: readonly Organ[] = ['leaf', 'tuber'];
const NO_PLOT = 0;

export default function DiagnoseTab() {
  const { t } = useI18n();
  const { user } = useAuth();
  const f = useFlow();
  const { taxonomy, error: taxError, reload } = useTaxonomy();
  const [plots, setPlots] = useState<Plot[] | null>(null);
  const [plotsFailed, setPlotsFailed] = useState(false);

  // Plots can change on the Plots tab: reload when this tab gains focus.
  useFocusEffect(useCallback(() => {
    let alive = true;
    api.plots()
      .then((p) => {
        if (!alive) return;
        setPlots(p);
        setPlotsFailed(false);
        const sel = flow.get().plotId;
        if (sel != null && !p.some((x) => x.id === sel)) flow.choose({ plotId: null });
      })
      .catch(() => { if (alive) setPlotsFailed(true); });
    return () => { alive = false; };
  }, []));

  /** Organs offered for a crop: those /taxonomy lists, with their enabled flag. */
  const organsFor = (crop: Crop): { organ: Organ; enabled: boolean }[] => {
    const o = taxonomy?.organs[crop] ?? {};
    return ORGANS.filter((k) => o[k] !== undefined).map((k) => ({ organ: k, enabled: !!o[k]?.enabled }));
  };

  const chooseCrop = (crop: Crop) => {
    if (crop === f.crop) return;
    const enabled = organsFor(crop).filter((o) => o.enabled);
    const keep = enabled.some((o) => o.organ === f.organ) ? f.organ : null;
    flow.choose({ crop, organ: keep ?? (enabled.length === 1 ? enabled[0].organ : null), plotId: null });
  };

  const organs = f.crop ? organsFor(f.crop) : [];
  const cropPlots = (plots ?? []).filter((p) => p.crop === f.crop);
  const ready = !!f.crop && !!f.organ && organs.some((o) => o.organ === f.organ && o.enabled);

  const plotOptions = [
    { value: NO_PLOT, label: t('diagnose.noPlot') },
    ...cropPlots.map((p) => ({
      value: p.id, label: p.name,
      meta: t('diagnose.plotMeta', { district: p.region.district, area: formatNumber(p.area_ha, 2) }),
    })),
  ];
  const district = user?.region?.district;

  return (
    <Screen
      edges={['top']}
      footer={
        <Button label={t('common.continue')} disabled={!ready} testID="diagnose-continue"
          accessibilityHint={ready ? undefined : t('diagnose.chooseFirst')}
          onPress={() => router.push('/diagnose/capture')} />
      }
    >
      <Header title={t('diagnose.title')} onBack={null} />
      <Text variant="body" color={color.inkSecondary}>{t('diagnose.intro')}</Text>

      <Text variant="sectionTitle" accessibilityRole="header">{t('diagnose.crop')}</Text>
      <View accessibilityRole="radiogroup" style={styles.group}>
        {CROPS.map((c) => (
          <Tile key={c} label={t(`crop.${c}`)} thumbnail={CROP_IMAGE[c]} selected={f.crop === c}
            onPress={() => chooseCrop(c)} testID={`crop-${c}`} />
        ))}
      </View>

      {f.crop ? (
        <>
          <Text variant="sectionTitle" accessibilityRole="header">{t('diagnose.part')}</Text>
          {taxError && !taxonomy ? (
            <View style={styles.fail}>
              <View style={styles.failRow}>
                <AlertTriangle size={20} color={color.accentDeep} strokeWidth={icon.stroke} />
                <Text variant="secondary" color={color.accentDeep} style={styles.flex}>{t('diagnose.partsFailed')}</Text>
              </View>
              <Button label={t('common.retry')} variant="outline" onPress={reload} />
            </View>
          ) : (
            <View accessibilityRole="radiogroup" style={styles.group}>
              {organs.map(({ organ, enabled }) => {
                const Icon = organ === 'leaf' ? Leaf : Sprout;
                return (
                  <Tile key={organ} label={t(`organ.${organ}`)}
                    sublabel={enabled ? undefined : t('diagnose.partOff')}
                    leading={<Icon size={40} color={enabled ? color.sageDark : color.inkMuted} strokeWidth={icon.stroke} />}
                    selected={f.organ === organ} disabled={!enabled}
                    onPress={() => { if (f.organ !== organ) flow.choose({ organ }); }} testID={`organ-${organ}`} />
                );
              })}
            </View>
          )}

          <Select<number>
            label={t('diagnose.plot')}
            title={t('diagnose.choosePlot')}
            value={f.plotId ?? NO_PLOT}
            options={plotOptions}
            onChange={(v) => flow.choose({ plotId: v === NO_PLOT ? null : v })}
            loading={plots === null && !plotsFailed}
            help={f.plotId != null
              ? t('diagnose.plotHelp')
              : district ? t('diagnose.noPlotHelp', { district }) : t('diagnose.noPlotHelpGps')}
            error={plotsFailed ? t('diagnose.plotsFailed') : null}
            testID="diagnose-plot"
          />
        </>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  group: { gap: 12 },
  fail: { gap: 10 },
  failRow: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  flex: { flex: 1 },
});
