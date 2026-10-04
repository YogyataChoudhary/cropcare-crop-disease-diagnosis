// A14 Settings (FR-A80, FR-A61, FR-A06): language (A2; also PATCHes /me), name and default state/district
// (PATCH /me), server address (A1 health check), voice status with install steps when the language has no
// TTS voice (TDD 10.3), app and model version, about/disclaimer, log out.
import { router, useFocusEffect } from 'expo-router';
import { Languages, LogOut, MapPin, Pencil, Server, Volume2 } from 'lucide-react-native';
import { useCallback, useState, type ReactNode } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
import appJson from '@/app.json';
import { api, toApiError } from '@/src/api';
import { useAuth } from '@/src/auth';
import { Banner, Button, Field, Header, ListRow, Screen, Text } from '@/src/components';
import { LANG_NATIVE_NAME, useI18n } from '@/src/i18n';
import { useVoice } from '@/src/diagnose/speech';
import { RegionPicker, type RegionValue } from '@/src/plots/RegionPicker';
import { useServer } from '@/src/server';
import { color, icon, line, radius } from '@/src/theme';

const APP_VERSION = appJson.expo.version;

type Editing = null | 'name' | 'region';

export default function SettingsTab() {
  const { t, lang } = useI18n();
  const { user, logout, updateMe, refresh } = useAuth();
  const { url } = useServer();
  const [editing, setEditing] = useState<Editing>(null);
  const [name, setName] = useState('');
  const [region, setRegion] = useState<RegionValue>({ state: null, district: null, lat: null, lon: null });
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedNote, setSavedNote] = useState<string | null>(null);
  const [model, setModel] = useState<string | null>(null);
  const [modelFailed, setModelFailed] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  // Model version from /health, and the cached profile refreshed, each time the tab is opened.
  useFocusEffect(useCallback(() => {
    let alive = true;
    setModelFailed(false);
    api.health().then((h) => { if (alive) setModel(h.model_version); })
      .catch(() => { if (alive) setModelFailed(true); });
    void refresh();
    return () => { alive = false; };
  }, [url, refresh]));

  // Same voice lookup as the Listen button (FR-A61): undefined while checking, null when none.
  const voiceObj = useVoice(lang);
  const voice = voiceObj === undefined ? undefined : voiceObj !== null;

  const startEdit = (what: Exclude<Editing, null>) => {
    setSaveError(null);
    setSavedNote(null);
    if (what === 'name') setName(user?.display_name ?? '');
    else setRegion({ state: user?.region?.state ?? null, district: user?.region?.district ?? null, lat: null, lon: null });
    setEditing(what);
  };

  const save = async () => {
    setSaveError(null);
    if (editing === 'name') {
      const n = name.trim();
      if (!n) { setSaveError(t('settings.err.required')); return; }
      if (n.length > 60) { setSaveError(t('settings.err.name')); return; }
    }
    if (editing === 'region' && (!region.state || !region.district)) {
      setSaveError(t('settings.err.region'));
      return;
    }
    setSaving(true);
    try {
      if (editing === 'name') await updateMe({ display_name: name.trim() });
      else if (editing === 'region') await updateMe({ state: region.state!, district: region.district! });
      setSavedNote('settings.saved');
      setEditing(null);
    } catch (e) {
      setSaveError(t(toApiError(e).messageKey));
    } finally {
      setSaving(false);
    }
  };

  const confirmLogout = () => {
    Alert.alert(t('settings.logout.title'), t('settings.logout.body'), [
      { text: t('common.cancel'), style: 'cancel' },
      {
        text: t('settings.logout.confirm'), style: 'destructive', onPress: async () => {
          setLoggingOut(true);
          await logout();       // Stack.Protected then shows Login
        },
      },
    ], { cancelable: true });
  };

  const regionText = user?.region ? `${user.region.district}, ${user.region.state}` : t('settings.regionNone');
  const iconProps = { size: icon.size, color: color.ink, strokeWidth: icon.stroke };
  const editor = (body: ReactNode) => (
    <View style={styles.editor}>
      {body}
      {saveError ? <Text variant="meta" color={color.accentDeep} accessibilityLiveRegion="polite">{saveError}</Text> : null}
      <Button label={t('common.save')} onPress={save} loading={saving} testID="settings-save" />
      <Button label={t('common.cancel')} variant="text" onPress={() => setEditing(null)} disabled={saving} />
    </View>
  );

  return (
    <Screen edges={['top']}>
      <Header title={t('tab.settings')} label={user ? `@${user.username}` : undefined} onBack={null} />

      <Text variant="label" color={color.accentDeep} accessibilityRole="header">{t('settings.section.profile')}</Text>
      {editing === 'name' ? editor(
        <Field label={t('settings.name')} value={name} onChangeText={setName} maxLength={60} autoFocus
          testID="settings-name-input" />,
      ) : (
        <ListRow size="settings" title={user?.display_name ?? ''} meta={t('settings.name')}
          leading={<Pencil {...iconProps} />} trailing="chevron" onPress={() => startEdit('name')}
          accessibilityHint={t('settings.editHint')} testID="settings-name" />
      )}
      {editing === 'region' ? editor(
        <RegionPicker value={region} onChange={setRegion} testIDPrefix="settings" />,
      ) : (
        <ListRow size="settings" title={regionText} meta={t('settings.region')}
          leading={<MapPin {...iconProps} />} trailing="chevron" onPress={() => startEdit('region')}
          accessibilityHint={t('settings.editHint')} testID="settings-region" />
      )}
      {savedNote && !editing ? <Banner tone="info" text={t(savedNote)} /> : null}

      <Text variant="label" color={color.accentDeep} accessibilityRole="header">{t('settings.section.app')}</Text>
      <ListRow size="settings" title={LANG_NATIVE_NAME[lang]} meta={t('settings.language')}
        leading={<Languages {...iconProps} />} trailing="chevron" onPress={() => router.push('/language')}
        testID="settings-language" />
      <ListRow size="settings" title={url ?? ''} meta={t('settings.server')}
        leading={<Server {...iconProps} />} trailing="chevron" onPress={() => router.push('/server')}
        testID="settings-server" />
      <View style={styles.voice} accessible
        accessibilityLabel={`${t('settings.voice')}: ${voiceTitle(t, voice, LANG_NATIVE_NAME[lang])}`}>
        <Volume2 {...iconProps} />
        <View style={styles.flex}>
          <Text variant="rowTitle">{voiceTitle(t, voice, LANG_NATIVE_NAME[lang])}</Text>
          <Text variant="meta" color={color.inkMuted}>{t('settings.voice')}</Text>
        </View>
      </View>
      {voice === false ? <Banner tone="notice" text={t('settings.voice.install')} /> : null}

      <Text variant="label" color={color.accentDeep} accessibilityRole="header">{t('settings.section.about')}</Text>
      <View style={styles.about}>
        <AboutRow label={t('settings.appVersion')} value={APP_VERSION} />
        <AboutRow label={t('settings.modelVersion')}
          value={model ?? (modelFailed ? t('settings.modelUnknown') : t('common.loading'))} divider />
        <Text variant="secondary" color={color.inkSecondary} style={styles.disclaimer}>{t('settings.about')}</Text>
      </View>

      <Button label={t('settings.logout')} variant="secondary" icon={LogOut} onPress={confirmLogout}
        loading={loggingOut} testID="settings-logout" />
    </Screen>
  );
}

function voiceTitle(t: (k: string, v?: Record<string, string>) => string, voice: boolean | undefined, langName: string) {
  if (voice === undefined) return t('common.loading');
  return voice ? t('settings.voice.ready', { lang: langName }) : t('settings.voice.missing', { lang: langName });
}

function AboutRow({ label, value, divider }: { label: string; value: string; divider?: boolean }) {
  return (
    <View style={[styles.aboutRow, divider ? styles.divider : null]} accessible accessibilityLabel={`${label}: ${value}`}>
      <Text variant="secondary" color={color.inkSecondary} style={styles.flex}>{label}</Text>
      <Text variant="rowTitle" lang="en">{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  editor: { gap: 12 },
  voice: {
    backgroundColor: color.surface, borderRadius: radius.card, padding: 16, minHeight: 72,
    flexDirection: 'row', alignItems: 'center', gap: 12,
  },
  about: { backgroundColor: color.surface, borderRadius: radius.card, padding: 16 },
  aboutRow: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10 },
  divider: { borderTopWidth: 1, borderTopColor: line.insideCard },
  disclaimer: { paddingTop: 10 },
  flex: { flex: 1 },
});
