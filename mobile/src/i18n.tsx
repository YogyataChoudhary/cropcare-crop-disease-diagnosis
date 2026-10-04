// i18n (TDD 10.4, Data Model 10): a small t(key, vars) over JSON, English fallback per key,
// runtime language switch, font family per script (Design System 3.1). No i18next.
import { getLocales } from 'expo-localization';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { TextStyle } from 'react-native';
import type { Lang } from '@shared/types';
import { bodyFamily, headingFamily, textStyle, type TypeStyle, type Weight } from './theme';
import { AREAS, raw, type Area, type Dict } from './i18n/resources';
import { getStored, KEYS, setStored } from './storage';

export const LANGS: readonly Lang[] = ['en', 'kn', 'hi', 'ta'];

/** Each language's name in its own script (A2 tiles). Not translated. */
export const LANG_NATIVE_NAME: Record<Lang, string> = { en: 'English', kn: 'ಕನ್ನಡ', hi: 'हिन्दी', ta: 'தமிழ்' };
/** BCP 47 tags for TTS voices (TDD 10.3). */
export const LANG_SPEECH_TAG: Record<Lang, string> = { en: 'en-IN', kn: 'kn-IN', hi: 'hi-IN', ta: 'ta-IN' };

export type Vars = Record<string, string | number>;

function flatten(lang: Lang): Dict {
  const out: Dict = {};
  for (const area of AREAS) {
    for (const [k, v] of Object.entries(raw[lang][area])) {
      if (!k.startsWith('_') && typeof v === 'string') out[k] = v;
    }
  }
  return out;
}

const DICTS: Record<Lang, Dict> = { en: flatten('en'), kn: flatten('kn'), hi: flatten('hi'), ta: flatten('ta') };

/** Translation status of one area file (`_status`): 'source' (en), 'machine_draft' or 'reviewed'. */
export function areaStatus(lang: Lang, area: Area): string | null {
  const s = raw[lang][area]._status;
  return typeof s === 'string' ? s : null;
}

/** Plain lookup outside React (English fallback per key, then the key itself). */
export function translate(lang: Lang, key: string, vars?: Vars): string {
  const s = DICTS[lang][key] ?? DICTS.en[key] ?? key;
  if (!vars) return s;
  return s.replace(/\{(\w+)\}/g, (m, name: string) => (name in vars ? String(vars[name]) : m));
}

function deviceLang(): Lang {
  try {
    const code = getLocales()[0]?.languageCode ?? 'en';
    return (LANGS as readonly string[]).includes(code) ? (code as Lang) : 'en';
  } catch {
    return 'en';
  }
}

export interface I18n {
  ready: boolean;
  lang: Lang;
  /** True once the user has picked a language on A2 (or Settings). */
  chosen: boolean;
  setLang: (lang: Lang) => Promise<void>;
  t: (key: string, vars?: Vars) => string;
  /** Font family for display text (headings, buttons, figures). */
  heading: (weight?: Weight) => string;
  /** Font family for body text. */
  body: (weight?: Weight) => string;
  /** Full text style (family, size, line height, Latin-only caps) for a Design System 3.2 style. */
  type: (style: TypeStyle, weight?: Weight) => TextStyle;
}

const I18nContext = createContext<I18n | null>(null);

export function LangProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [lang, setLangState] = useState<Lang>(deviceLang);
  const [chosen, setChosen] = useState(false);

  useEffect(() => {
    let alive = true;
    getStored(KEYS.lang).then((v) => {
      if (!alive) return;
      if (v && (LANGS as readonly string[]).includes(v)) {
        setLangState(v as Lang);
        setChosen(true);
      }
      setReady(true);
    });
    return () => { alive = false; };
  }, []);

  const setLang = useCallback(async (next: Lang) => {
    setLangState(next);
    setChosen(true);
    await setStored(KEYS.lang, next);
  }, []);

  const value = useMemo<I18n>(() => ({
    ready, lang, chosen, setLang,
    t: (key, vars) => translate(lang, key, vars),
    heading: (w = 600) => headingFamily(lang, w),
    body: (w = 400) => bodyFamily(lang, w),
    type: (style, w) => textStyle(lang, style, w),
  }), [ready, lang, chosen, setLang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const v = useContext(I18nContext);
  if (!v) throw new Error('useI18n outside LangProvider');
  return v;
}
