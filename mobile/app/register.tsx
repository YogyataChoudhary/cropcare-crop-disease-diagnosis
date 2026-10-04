// A4 Register (FR-A03, FR-A05): name, username, password (min 6), confirm, state, district (searchable
// lists from /regions/states and /regions?state=), "Use my location" via /regions/nearest. Username taken
// shows "This username is taken". On success the user is logged in.
import { router } from 'expo-router';
import { AlertTriangle, MapPin } from 'lucide-react-native';
import { useEffect, useRef, useState } from 'react';
import { StyleSheet, TextInput, View } from 'react-native';
import type { Region } from '@shared/types';
import { api, toApiError } from '@/src/api';
import { useAuth } from '@/src/auth';
import { Banner, Button, Field, Header, Screen, Select, Text } from '@/src/components';
import { useI18n } from '@/src/i18n';
import { getPosition, inIndia } from '@/src/location';
import { color } from '@/src/theme';

const USERNAME_RE = /^[a-z0-9_]{3,32}$/;
type FieldName = 'name' | 'username' | 'password' | 'confirm' | 'state' | 'district';
type Errors = Partial<Record<FieldName, string>>;

export default function RegisterScreen() {
  const { t } = useI18n();
  const { register } = useAuth();

  const [name, setName] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [state, setState] = useState<string | null>(null);
  const [district, setDistrict] = useState<string | null>(null);

  const [states, setStates] = useState<string[]>([]);
  const [statesError, setStatesError] = useState(false);
  const [districts, setDistricts] = useState<Region[]>([]);
  const [loadingDistricts, setLoadingDistricts] = useState(false);

  const [locating, setLocating] = useState(false);
  const [locationMsg, setLocationMsg] = useState<{ tone: 'info' | 'notice'; text: string } | null>(null);
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const usernameRef = useRef<TextInput>(null);
  const passwordRef = useRef<TextInput>(null);
  const confirmRef = useRef<TextInput>(null);

  const loadStates = async () => {
    setStatesError(false);
    try { setStates(await api.states()); } catch { setStatesError(true); }
  };
  useEffect(() => { void loadStates(); }, []);

  const loadDistricts = async (s: string): Promise<Region[]> => {
    setLoadingDistricts(true);
    try {
      const list = await api.districts(s);
      setDistricts(list);
      return list;
    } catch {
      setDistricts([]);
      return [];
    } finally {
      setLoadingDistricts(false);
    }
  };

  const chooseState = (s: string) => {
    if (s === state) return;
    setState(s);
    setDistrict(null);
    setErrors((e) => ({ ...e, state: undefined, district: undefined }));
    void loadDistricts(s);
  };

  const useMyLocation = async () => {
    setLocating(true);
    setLocationMsg(null);
    try {
      const pos = await getPosition();
      if (pos.kind === 'denied') { setLocationMsg({ tone: 'notice', text: t('register.locationDenied') }); return; }
      // /regions/nearest has no distance cap, so a fix outside India would pick a border district.
      if (pos.kind !== 'ok' || !inIndia(pos.lat, pos.lon)) {
        setLocationMsg({ tone: 'notice', text: t('register.locationFailed') });
        return;
      }
      const r = await api.nearest(pos.lat, pos.lon);
      setState(r.state);
      await loadDistricts(r.state);
      setDistrict(r.district);
      setErrors((e) => ({ ...e, state: undefined, district: undefined }));
      setLocationMsg({ tone: 'info', text: t('register.locationFound', { district: r.district, state: r.state }) });
    } catch {
      setLocationMsg({ tone: 'notice', text: t('register.locationFailed') });
    } finally {
      setLocating(false);
    }
  };

  const validate = (): Errors => {
    const e: Errors = {};
    const n = name.trim();
    if (!n) e.name = t('register.err.required');
    else if (n.length > 60) e.name = t('register.err.name');
    const u = username.trim().toLowerCase();
    if (!u) e.username = t('register.err.required');
    else if (!USERNAME_RE.test(u)) e.username = t('register.err.username');
    if (!password) e.password = t('register.err.required');
    else if (password.length < 6) e.password = t('register.err.password');
    if (!confirm) e.confirm = t('register.err.required');
    else if (confirm !== password) e.confirm = t('register.err.mismatch');
    if (!state) e.state = t('register.err.required');
    if (!district) e.district = t('register.err.required');
    return e;
  };

  const submit = async () => {
    const e = validate();
    setErrors(e);
    setFormError(null);
    if (Object.keys(e).length) return;
    setBusy(true);
    try {
      await register({ display_name: name.trim(), username, password, state: state!, district: district! });
      // Signed in: Stack.Protected moves the user into the app.
    } catch (err) {
      const a = toApiError(err);
      if (a.code === 'username_taken') setErrors({ username: t('register.err.taken') });
      else if (a.code === 'invalid_input' && a.field) {
        const map: Record<string, FieldName> = {
          display_name: 'name', username: 'username', password: 'password', state: 'state', district: 'district',
        };
        const f = map[a.field];
        if (f) setErrors({ [f]: t('error.invalid_input') });
        else setFormError(t(a.messageKey));
      } else setFormError(t(a.messageKey));
      setBusy(false);
    }
  };

  const clear = (f: FieldName) => setErrors((e) => (e[f] ? { ...e, [f]: undefined } : e));

  return (
    <Screen
      footer={
        <>
          <Button label={t('register.submit')} onPress={submit} loading={busy} testID="register-submit" />
          <Button label={t('register.haveAccount')} variant="text"
            onPress={() => (router.canGoBack() ? router.back() : router.replace('/login'))} />
        </>
      }
    >
      <Header title={t('register.title')} />
      <Field label={t('register.name')} value={name} error={errors.name}
        onChangeText={(v) => { setName(v); clear('name'); }}
        autoComplete="name" textContentType="name" maxLength={60} returnKeyType="next"
        onSubmitEditing={() => usernameRef.current?.focus()} submitBehavior="submit" testID="register-name" />
      <Field ref={usernameRef} label={t('register.username')} value={username} error={errors.username}
        help={t('register.usernameHelp')}
        onChangeText={(v) => { setUsername(v); clear('username'); }}
        autoCapitalize="none" autoCorrect={false} autoComplete="username-new" maxLength={32} returnKeyType="next"
        onSubmitEditing={() => passwordRef.current?.focus()} submitBehavior="submit" latin testID="register-username" />
      <Field ref={passwordRef} label={t('register.password')} value={password} error={errors.password}
        help={t('register.passwordHelp')}
        onChangeText={(v) => { setPassword(v); clear('password'); }}
        secureTextEntry autoCapitalize="none" autoComplete="new-password" textContentType="newPassword"
        returnKeyType="next" onSubmitEditing={() => confirmRef.current?.focus()} submitBehavior="submit"
        latin testID="register-password" />
      <Field ref={confirmRef} label={t('register.confirm')} value={confirm} error={errors.confirm}
        onChangeText={(v) => { setConfirm(v); clear('confirm'); }}
        secureTextEntry autoCapitalize="none" autoComplete="new-password" textContentType="newPassword"
        returnKeyType="done" latin testID="register-confirm" />

      <Button label={t('register.useLocation')} variant="outline" icon={MapPin} loading={locating}
        onPress={useMyLocation} testID="register-location" />
      {locationMsg ? <Banner tone={locationMsg.tone} text={locationMsg.text}
        icon={locationMsg.tone === 'info' ? MapPin : undefined} /> : null}

      <Select
        label={t('register.state')}
        title={t('register.chooseState')}
        value={state}
        options={states.map((s) => ({ value: s, label: s }))}
        onChange={chooseState}
        placeholder={t('register.chooseState')}
        loading={!statesError && states.length === 0}
        error={errors.state ?? (statesError ? t('register.listsFailed') : null)}
        searchable
        testID="register-state"
      />
      {statesError ? <Button label={t('common.retry')} variant="text" onPress={loadStates} /> : null}
      <Select
        label={t('register.district')}
        title={t('register.chooseDistrict')}
        value={district}
        options={districts.map((r) => ({ value: r.district, label: r.district }))}
        onChange={(d) => { setDistrict(d); clear('district'); }}
        placeholder={state ? t('register.chooseDistrict') : t('register.stateFirst')}
        disabled={!state}
        loading={loadingDistricts}
        error={errors.district}
        searchable
        testID="register-district"
      />

      {formError ? (
        <View style={styles.error} accessibilityLiveRegion="polite">
          <AlertTriangle size={20} color={color.accentDeep} strokeWidth={2.25} />
          <Text variant="secondary" color={color.accentDeep} style={styles.flex}>{formError}</Text>
        </View>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  error: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  flex: { flex: 1 },
});
