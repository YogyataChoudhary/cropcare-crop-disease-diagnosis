// A7 Analysing (FR-A26, FR-A27; TDD 10.2 step 5): uploads the kept photo with POST /diagnoses and shows the
// photo with "Checking your photo". After 30 s without a response: "This is taking too long" with Retry and
// Cancel. A network failure shows "Could not reach the server" with Retry; the photo stays in the flow until
// the user starts a new diagnosis. Leaving the screen (Cancel, back) aborts the request.
import { Redirect, router } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { AbortedError, toApiError, type ApiError } from '@/src/api';
import { Analysing, Button, Text } from '@/src/components';
import { flow, useFlow } from '@/src/diagnose/flow';
import { uploadDiagnosis } from '@/src/diagnose/upload';
import { useI18n } from '@/src/i18n';
import { color } from '@/src/theme';

type Phase = { kind: 'sending' } | { kind: 'failed'; error: ApiError };

export default function AnalysingScreen() {
  const { t, lang } = useI18n();
  const f = useFlow();
  const [phase, setPhase] = useState<Phase>({ kind: 'sending' });
  const [attempt, setAttempt] = useState(0);
  const ctrl = useRef<AbortController | null>(null);

  useEffect(() => {
    const { photo, crop, organ, plotId, lat, lon } = flow.get();
    if (!photo || !crop || !organ) return;
    const c = new AbortController();
    ctrl.current = c;
    setPhase({ kind: 'sending' });
    uploadDiagnosis({ base64: photo.base64, crop, organ, lang, plotId, lat, lon }, c.signal)
      .then((res) => {
        if (c.signal.aborted) return;
        flow.set({ result: res });
        router.replace({ pathname: '/result/[id]', params: { id: res.id } });
      })
      .catch((e) => {
        if (e instanceof AbortedError || c.signal.aborted) return;
        setPhase({ kind: 'failed', error: toApiError(e) });
      });
    return () => c.abort();
    // lang is read once per attempt: a language change does not restart an upload in flight
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt]);

  if (!f.photo || !f.crop || !f.organ) return <Redirect href="/diagnose" />;

  const cancel = () => {
    ctrl.current?.abort();
    router.replace('/diagnose/capture');
  };
  const retry = () => setAttempt((n) => n + 1);

  let title: string | undefined;
  let body: string | null = null;
  let canRetry = true;
  if (phase.kind === 'failed') {
    const e = phase.error;
    if (e.code === 'timeout') {
      title = t('analysing.slowTitle'); body = t('analysing.slowBody');
    } else if (e.code === 'network') {
      title = t('analysing.networkTitle'); body = t('analysing.networkBody');
    } else {
      title = t('analysing.failTitle'); body = t(e.messageKey);
      canRetry = e.retryable;
    }
  }

  return (
    <SafeAreaView style={styles.root} edges={['top', 'bottom']}>
      <ScrollView contentContainerStyle={styles.scroll}>
      <Analysing photoUri={f.photo.uri} title={title} busy={phase.kind === 'sending'}>
        {phase.kind === 'failed' ? (
          <View style={styles.block} accessibilityLiveRegion="assertive">
            {body ? <Text variant="body" color={color.inkSecondary} align="center">{body}</Text> : null}
            {canRetry ? (
              <Button label={t('common.retry')} onPress={retry} testID="analysing-retry" />
            ) : (
              <Button label={t('analysing.retake')} onPress={cancel} testID="analysing-retake" />
            )}
            <Button label={t('common.cancel')} variant="outline" onPress={cancel} testID="analysing-cancel" />
          </View>
        ) : (
          <Button label={t('common.cancel')} variant="text" onPress={cancel} testID="analysing-cancel" />
        )}
      </Analysing>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.ground },
  scroll: { flexGrow: 1, paddingVertical: 20 },
  block: { alignSelf: 'stretch', gap: 12 },
});
