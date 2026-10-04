// Plot form (FR-A10, FR-A12): name (1 to 60), crop (create only: the server does not allow changing it),
// state/district (default from the profile) with optional "Use my location", area in hectares or acres
// (1 acre = 0.4047 ha, sent as hectares, 0.01 to 100 ha). Used by A12 create and A13 edit.
import { AlertTriangle } from 'lucide-react-native';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import type { Crop } from '@shared/types';
import { toApiError } from '../api';
import { Button, Chip, Field, Text, Tile } from '../components';
import { useI18n } from '../i18n';
import { color } from '../theme';
import { areaValid, formatHa, HA_PER_ACRE, parseArea, toHectares, type AreaUnit } from './area';
import { CROP_IMAGE, CROPS } from '../diagnose/crops';
import { RegionPicker, type RegionValue } from './RegionPicker';

export interface PlotFormValues {
  name: string;
  crop: Crop;
  state: string;
  district: string;
  area_ha: number;
  lat: number | null;
  lon: number | null;
}

export interface PlotFormProps {
  initial: { name?: string; crop?: Crop | null; region?: RegionValue; area_ha?: number | null };
  /** Edit mode hides the crop picker (crop cannot change after creation). */
  editing?: boolean;
  submitLabel: string;
  onSubmit: (v: PlotFormValues) => Promise<void>;
  onCancel?: () => void;
  /** Extra hint under the submit button while saving (soil lookup can take up to 10 s). */
  busyHint?: string;
}

type FieldName = 'name' | 'crop' | 'state' | 'district' | 'area';

export function PlotForm({ initial, editing, submitLabel, onSubmit, onCancel, busyHint }: PlotFormProps) {
  const { t } = useI18n();
  const [name, setName] = useState(initial.name ?? '');
  const [crop, setCrop] = useState<Crop | null>(initial.crop ?? null);
  const [region, setRegion] = useState<RegionValue>(initial.region ?? { state: null, district: null, lat: null, lon: null });
  const [unit, setUnit] = useState<AreaUnit>('ha');
  const [areaText, setAreaText] = useState(initial.area_ha != null ? String(initial.area_ha) : '');
  const [errors, setErrors] = useState<Partial<Record<FieldName, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const parsed = parseArea(areaText);
  const ha = parsed != null ? toHectares(parsed, unit) : null;

  const clear = (f: FieldName) => setErrors((e) => (e[f] ? { ...e, [f]: undefined } : e));

  const switchUnit = (u: AreaUnit) => {
    if (u === unit) return;
    // Keep the same land: convert the typed figure to the new unit.
    if (parsed != null) {
      const v = u === 'acre' ? parsed / HA_PER_ACRE : parsed * HA_PER_ACRE;
      setAreaText(String(Math.round(v * 100) / 100));
    }
    setUnit(u);
  };

  const submit = async () => {
    const e: Partial<Record<FieldName, string>> = {};
    const n = name.trim();
    if (!n) e.name = t('plots.err.required');
    else if (n.length > 60) e.name = t('plots.err.name');
    if (!crop) e.crop = t('plots.err.crop');
    if (!region.state) e.state = t('plots.err.required');
    if (!region.district) e.district = t('plots.err.required');
    if (!areaText.trim()) e.area = t('plots.err.required');
    else if (ha == null || !areaValid(ha)) e.area = t('plots.err.area');
    setErrors(e);
    setFormError(null);
    if (Object.keys(e).length) return;
    setBusy(true);
    try {
      await onSubmit({
        name: n, crop: crop!, state: region.state!, district: region.district!, area_ha: ha!,
        lat: region.lat, lon: region.lon,
      });
    } catch (err) {
      const a = toApiError(err);
      if (a.code === 'invalid_input' && a.field === 'name') setErrors({ name: t('plots.err.name') });
      else if (a.code === 'invalid_input' && a.field === 'area_ha') setErrors({ area: t('plots.err.area') });
      else if (a.code === 'invalid_input' && (a.field === 'state' || a.field === 'district')) {
        setErrors({ district: t('error.invalid_input') });
      } else setFormError(t(a.messageKey));
      setBusy(false);
      return;
    }
    setBusy(false);
  };

  const areaHelp = ha != null && unit === 'acre' && areaValid(ha)
    ? t('plots.area.inHa', { ha: formatHa(ha) })
    : t('plots.area.help');

  return (
    <View style={styles.wrap}>
      <Field label={t('plots.name')} value={name} error={errors.name} maxLength={60}
        onChangeText={(v) => { setName(v); clear('name'); }} placeholder={t('plots.namePlaceholder')}
        returnKeyType="next" testID="plot-name" />

      {!editing ? (
        <View style={styles.group} accessibilityRole="radiogroup" accessibilityLabel={t('plots.crop')}>
          <Text variant="meta" color={color.inkMuted}>{t('plots.crop')}</Text>
          {CROPS.map((c) => (
            <Tile key={c} label={t(`crop.${c}`)} thumbnail={CROP_IMAGE[c]} selected={crop === c}
              onPress={() => { setCrop(c); clear('crop'); }} testID={`plot-crop-${c}`} />
          ))}
          {errors.crop ? <ErrorLine text={errors.crop} /> : null}
        </View>
      ) : null}

      <RegionPicker value={region} testIDPrefix="plot"
        onChange={(v) => { setRegion(v); setErrors((x) => ({ ...x, state: undefined, district: undefined })); }}
        errors={{ state: errors.state, district: errors.district }} />

      <View style={styles.group}>
        <View style={styles.units} accessibilityRole="radiogroup" accessibilityLabel={t('plots.area.unit')}>
          <Chip kind="filter" label={t('plots.unit.ha')} selected={unit === 'ha'} onPress={() => switchUnit('ha')}
            testID="plot-unit-ha" />
          <Chip kind="filter" label={t('plots.unit.acre')} selected={unit === 'acre'} onPress={() => switchUnit('acre')}
            testID="plot-unit-acre" />
        </View>
        <Field label={unit === 'ha' ? t('plots.area.ha') : t('plots.area.acre')} value={areaText}
          error={errors.area} help={areaHelp} keyboardType="decimal-pad" latin
          onChangeText={(v) => { setAreaText(v); clear('area'); }} testID="plot-area" />
      </View>

      {formError ? <ErrorLine text={formError} /> : null}
      <Button label={submitLabel} onPress={submit} loading={busy} testID="plot-submit" />
      {busy && busyHint ? <Text variant="meta" color={color.inkMuted} align="center">{busyHint}</Text> : null}
      {onCancel ? <Button label={t('common.cancel')} variant="text" onPress={onCancel} disabled={busy} /> : null}
    </View>
  );
}

function ErrorLine({ text }: { text: string }) {
  return (
    <View style={styles.error} accessibilityLiveRegion="polite">
      <AlertTriangle size={16} color={color.accentDeep} strokeWidth={2.25} />
      <Text variant="meta" color={color.accentDeep} style={styles.flex}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 18 },
  group: { gap: 10 },
  units: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  error: { flexDirection: 'row', gap: 6, alignItems: 'flex-start' },
  flex: { flex: 1 },
});
