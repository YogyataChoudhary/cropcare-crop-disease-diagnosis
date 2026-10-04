// Listen (FR-A60, FR-A61, TDD 10.3): expo-speech in the user's language. The button is shown only when the
// phone has a voice for that language (Android may report the voice list late, so it is read again once).
// The spoken text is built from i18n templates: condition name, severity, the first two cultural steps.
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { Advice, DiagnosisResult, Lang } from '@shared/types';
import { formatPercent } from '@shared/format';
import { LANG_SPEECH_TAG, translate } from '../i18n';

let voicesPromise: Promise<Speech.Voice[]> | null = null;

async function voices(): Promise<Speech.Voice[]> {
  if (!voicesPromise) {
    voicesPromise = (async () => {
      let list = await Speech.getAvailableVoicesAsync().catch(() => [] as Speech.Voice[]);
      if (!list.length) {
        await new Promise((r) => setTimeout(r, 1200));
        list = await Speech.getAvailableVoicesAsync().catch(() => [] as Speech.Voice[]);
      }
      if (!list.length) voicesPromise = null;       // try again next time
      return list;
    })();
  }
  return voicesPromise;
}

const norm = (s: string) => s.toLowerCase().replace(/_/g, '-');

/** Best voice for a language: same language and region (kn-IN) first, then the language; local before network. */
export function pickVoice(list: Speech.Voice[], lang: Lang): Speech.Voice | null {
  const tag = norm(LANG_SPEECH_TAG[lang]);
  const same = list.filter((v) => norm(v.language).split('-')[0] === lang);
  if (!same.length) return null;
  const score = (v: Speech.Voice) =>
    (norm(v.language).startsWith(tag) ? 2 : 0) + (/network/i.test(v.identifier) ? 0 : 1);
  return [...same].sort((a, b) => score(b) - score(a))[0];
}

/** The voice for `lang`, null when there is none, undefined while checking. */
export function useVoice(lang: Lang): Speech.Voice | null | undefined {
  const [voice, setVoice] = useState<Speech.Voice | null | undefined>(undefined);
  useEffect(() => {
    let alive = true;
    setVoice(undefined);
    voices().then((list) => { if (alive) setVoice(pickVoice(list, lang)); });
    return () => { alive = false; };
  }, [lang]);
  return voice;
}

/** Spoken text for a named result: name, severity (or "not measured"), first two cultural steps. */
export function speechText(lang: Lang, r: DiagnosisResult, advice: Advice | null): string {
  const t = (k: string, v?: Record<string, string | number>) => translate(lang, k, v);
  const top = r.top[0];
  const parts: string[] = [];
  const healthy = r.severity?.band === 'healthy';
  parts.push(healthy ? t('result.healthy.title') : top?.name ?? '');
  if (r.severity && !healthy) {
    parts.push(t('speech.severity', { pct: formatPercent(r.severity.pct), band: t(`band.${r.severity.band}`) }));
  }
  const steps = (advice?.cultural ?? []).slice(0, 2).map((s) => s.text);
  if (steps.length === 1) parts.push(t('speech.oneStep', { step1: steps[0] }));
  if (steps.length >= 2) parts.push(t('speech.twoSteps', { step1: steps[0], step2: steps[1] }));
  return parts.filter(Boolean).join(' ');
}

/** Speak / stop toggle. Stops when the screen unmounts. */
export function useSpeaker(lang: Lang, voice: Speech.Voice | null | undefined) {
  const [speaking, setSpeaking] = useState(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; void Speech.stop(); };
  }, []);
  const done = useCallback(() => { if (alive.current) setSpeaking(false); }, []);

  const toggle = useCallback((text: string) => {
    if (speaking) {
      void Speech.stop();
      setSpeaking(false);
      return;
    }
    if (!voice) return;
    setSpeaking(true);
    Speech.speak(text, {
      language: voice.language || LANG_SPEECH_TAG[lang],
      voice: voice.identifier,
      onDone: done, onStopped: done, onError: done,
    });
  }, [speaking, voice, lang, done]);

  return { speaking, toggle };
}
