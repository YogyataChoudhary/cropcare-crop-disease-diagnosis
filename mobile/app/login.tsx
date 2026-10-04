// A3 Login (FR-A04): token saved in SecureStore; later launches open on Diagnose until logout or expiry;
// an expired token returns here with "Please log in again".
import { router } from 'expo-router';
import { AlertTriangle, Languages, Server } from 'lucide-react-native';
import { useRef, useState } from 'react';
import { StyleSheet, TextInput, View } from 'react-native';
import { toApiError } from '@/src/api';
import { useAuth } from '@/src/auth';
import { Banner, Button, Field, Header, Screen, Text } from '@/src/components';
import { LANG_NATIVE_NAME, useI18n } from '@/src/i18n';
import { useServer } from '@/src/server';
import { color } from '@/src/theme';

export default function LoginScreen() {
  const { t, lang } = useI18n();
  const { login, expired } = useAuth();
  const { url } = useServer();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const passwordRef = useRef<TextInput>(null);

  const canSubmit = username.trim().length > 0 && password.length > 0 && !busy;
  const submit = async () => {
    if (!canSubmit) return;
    setBusy(true);
    setError(null);
    try {
      await login(username, password);
      // The (app) group becomes available and the router leaves this screen (Stack.Protected).
    } catch (e) {
      const err = toApiError(e);
      setError(err.code === 'unauthorised' ? t('login.wrong') : t(err.messageKey));
      setBusy(false);
    }
  };

  return (
    <Screen
      footer={
        <>
          <Button label={t('login.submit')} onPress={submit} disabled={!canSubmit} loading={busy} testID="login-submit" />
          <Button label={t('login.noAccount')} variant="text" onPress={() => router.push('/register')} testID="login-register" />
        </>
      }
    >
      <Header title={t('login.title')} onBack={null} />
      {expired ? <Banner tone="notice" icon={AlertTriangle} text={t('login.expired')} /> : null}
      <Field
        label={t('login.username')}
        value={username}
        onChangeText={setUsername}
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="username"
        textContentType="username"
        returnKeyType="next"
        onSubmitEditing={() => passwordRef.current?.focus()}
        submitBehavior="submit"
        latin testID="login-username"
      />
      <Field
        ref={passwordRef}
        label={t('login.password')}
        value={password}
        onChangeText={setPassword}
        secureTextEntry
        autoCapitalize="none"
        autoComplete="current-password"
        textContentType="password"
        returnKeyType="go"
        onSubmitEditing={submit}
        latin testID="login-password"
      />
      {error ? (
        <View style={styles.error} accessibilityLiveRegion="polite">
          <AlertTriangle size={20} color={color.accentDeep} strokeWidth={2.25} />
          <Text variant="secondary" color={color.accentDeep} style={styles.flex}>{error}</Text>
        </View>
      ) : null}
      <View style={styles.links}>
        <Button label={`${t('login.changeLanguage')} · ${LANG_NATIVE_NAME[lang]}`} variant="outline" icon={Languages}
          onPress={() => router.push('/language')} />
        <Button label={t('login.changeServer')} variant="outline" icon={Server} onPress={() => router.push('/server')} />
        <Text variant="meta" color={color.inkMuted} align="center">{t('login.server', { url: url ?? '' })}</Text>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  error: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  flex: { flex: 1 },
  links: { gap: 10, marginTop: 14 },
});
