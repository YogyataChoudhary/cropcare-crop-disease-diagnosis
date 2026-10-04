// A1 Server address (FR-A01, FR-A06): GET /health on the entered address; "Connected, model <version>"
// on success; Continue stays disabled until the current address has passed the check.
// Also opened from Settings (router.push('/server')): Continue then goes back.
import { router } from 'expo-router';
import { AlertTriangle, Wifi } from 'lucide-react-native';
import { useEffect, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { api, isValidServerUrl, normaliseServerUrl } from '@/src/api';
import { Banner, Button, Field, Header, Screen, Text } from '@/src/components';
import { useI18n } from '@/src/i18n';
import { DEFAULT_SERVER_URL, useServer } from '@/src/server';
import { color } from '@/src/theme';

type Check =
  | { kind: 'idle' }
  | { kind: 'checking' }
  | { kind: 'ok'; url: string; version: string }
  | { kind: 'fail' }
  | { kind: 'invalid' };

export default function ServerScreen() {
  const { t } = useI18n();
  const server = useServer();
  const [input, setInput] = useState(server.url ?? DEFAULT_SERVER_URL);
  const [check, setCheck] = useState<Check>({ kind: 'idle' });
  const seq = useRef(0);

  const run = async (value: string) => {
    if (!isValidServerUrl(value)) { setCheck({ kind: 'invalid' }); return; }
    const url = normaliseServerUrl(value);
    const id = ++seq.current;
    setCheck({ kind: 'checking' });
    try {
      const h = await api.health(url);
      if (id === seq.current) setCheck({ kind: 'ok', url, version: h.model_version });
    } catch {
      if (id === seq.current) setCheck({ kind: 'fail' });
    }
  };

  // Check the pre-filled address once on open.
  useEffect(() => {
    if (input) void run(input);
  }, []);

  const ok = check.kind === 'ok' && check.url === normaliseServerUrl(input);
  const onContinue = async () => {
    if (check.kind !== 'ok') return;
    await server.save(check.url);
    if (router.canGoBack()) router.back();
    else router.replace('/');
  };

  return (
    <Screen
      footer={
        <Button label={t('common.continue')} onPress={onContinue} disabled={!ok}
          accessibilityHint={ok ? undefined : t('server.checkFirst')} testID="server-continue" />
      }
    >
      <Header title={t('server.title')} onBack={router.canGoBack() ? undefined : null} />
      <Text variant="body" color={color.inkSecondary}>{t('server.intro')}</Text>
      <Field
        label={t('server.label')}
        value={input}
        onChangeText={(v) => { setInput(v); seq.current++; setCheck({ kind: 'idle' }); }}
        placeholder={t('server.placeholder')}
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="url"
        returnKeyType="go"
        onSubmitEditing={() => run(input)}
        error={check.kind === 'invalid' ? t('server.invalid') : null}
        latin testID="server-input"
      />
      <Button label={t('server.check')} variant="outline" icon={Wifi} loading={check.kind === 'checking'}
        onPress={() => run(input)} testID="server-check" />
      {check.kind === 'ok' && ok ? (
        <Banner tone="info" icon={Wifi} text={t('server.connected', { version: check.version })} />
      ) : null}
      {check.kind === 'fail' ? (
        <View style={styles.fail} accessibilityLiveRegion="polite">
          <AlertTriangle size={20} color={color.accentDeep} strokeWidth={2.25} />
          <Text variant="secondary" color={color.accentDeep} style={styles.flex}>{t('server.fail')}</Text>
        </View>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  fail: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  flex: { flex: 1 },
});
