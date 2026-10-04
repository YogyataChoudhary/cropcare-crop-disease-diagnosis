// State and district selects with "Use my location" (FR-A05, FR-A10), shared by the plot form (A12, A13)
// and the default region in Settings (A14). Lists come from /regions/states and /regions?state=; GPS goes
// through /regions/nearest, which 404s beyond 250 km of any district (decisions 2026-10-04).
import { MapPin } from 'lucide-react-native';
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import type { Region } from '@shared/types';
import { api, toApiError } from '../api';
import { Banner, Button, Select } from '../components';
import { useI18n } from '../i18n';
import { getPosition, inIndia } from '../location';

export interface RegionValue {
  state: string | null;
  district: string | null;
  /** Coordinates from "Use my location"; cleared when the district is changed by hand. */
  lat: number | null;
  lon: number | null;
}

export interface RegionPickerProps {
  value: RegionValue;
  onChange: (v: RegionValue) => void;
  errors?: { state?: string | null; district?: string | null };
  /** Offer "Use my location" (default true). */
  locate?: boolean;
  testIDPrefix?: string;
}

export function RegionPicker({ value, onChange, errors, locate = true, testIDPrefix = 'region' }: RegionPickerProps) {
  const { t } = useI18n();
  const [states, setStates] = useState<string[]>([]);
  const [statesError, setStatesError] = useState(false);
  const [districts, setDistricts] = useState<Region[]>([]);
  const [loadingDistricts, setLoadingDistricts] = useState(false);
  const [locating, setLocating] = useState(false);
  const [msg, setMsg] = useState<{ tone: 'info' | 'notice'; text: string } | null>(null);

  const loadStates = async () => {
    setStatesError(false);
    try { setStates(await api.states()); } catch { setStatesError(true); }
  };
  useEffect(() => { void loadStates(); }, []);

  // Districts follow the chosen state (also on first render with a default region).
  useEffect(() => {
    if (!value.state) { setDistricts([]); return; }
    let alive = true;
    setLoadingDistricts(true);
    api.districts(value.state)
      .then((list) => { if (alive) setDistricts(list); })
      .catch(() => { if (alive) setDistricts([]); })
      .finally(() => { if (alive) setLoadingDistricts(false); });
    return () => { alive = false; };
  }, [value.state]);

  const useMyLocation = async () => {
    setLocating(true);
    setMsg(null);
    try {
      const pos = await getPosition();
      if (pos.kind === 'denied') { setMsg({ tone: 'notice', text: t('plots.location.denied') }); return; }
      if (pos.kind !== 'ok' || !inIndia(pos.lat, pos.lon)) {
        setMsg({ tone: 'notice', text: t('plots.location.failed') });
        return;
      }
      const r = await api.nearest(pos.lat, pos.lon);
      onChange({ state: r.state, district: r.district, lat: pos.lat, lon: pos.lon });
      setMsg({ tone: 'info', text: t('plots.location.found', { district: r.district, state: r.state }) });
    } catch (e) {
      const code = toApiError(e).code;
      setMsg({ tone: 'notice', text: t(code === 'not_found' ? 'plots.location.none' : 'plots.location.failed') });
    } finally {
      setLocating(false);
    }
  };

  return (
    <View style={styles.wrap}>
      {locate ? (
        <Button label={t('plots.useLocation')} variant="outline" icon={MapPin} loading={locating}
          onPress={useMyLocation} testID={`${testIDPrefix}-location`} />
      ) : null}
      {msg ? <Banner tone={msg.tone} text={msg.text} icon={msg.tone === 'info' ? MapPin : undefined} /> : null}
      <Select
        label={t('plots.state')}
        title={t('plots.chooseState')}
        value={value.state}
        options={states.map((s) => ({ value: s, label: s }))}
        onChange={(s) => {
          if (s === value.state) return;
          onChange({ state: s, district: null, lat: null, lon: null });
        }}
        placeholder={t('plots.chooseState')}
        loading={!statesError && states.length === 0}
        error={errors?.state ?? (statesError ? t('plots.listsFailed') : null)}
        searchable
        testID={`${testIDPrefix}-state`}
      />
      {statesError ? <Button label={t('common.retry')} variant="text" onPress={loadStates} /> : null}
      <Select
        label={t('plots.district')}
        title={t('plots.chooseDistrict')}
        value={value.district}
        options={districts.map((r) => ({ value: r.district, label: r.district }))}
        onChange={(d) => {
          if (d === value.district) return;
          onChange({ ...value, district: d, lat: null, lon: null });
        }}
        placeholder={value.state ? t('plots.chooseDistrict') : t('plots.stateFirst')}
        disabled={!value.state}
        loading={loadingDistricts}
        error={errors?.district ?? null}
        searchable
        testID={`${testIDPrefix}-district`}
      />
    </View>
  );
}

const styles = StyleSheet.create({ wrap: { gap: 16 } });
