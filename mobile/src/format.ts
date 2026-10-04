// App-side date formatting. Numbers and money use shared/format.ts (en-IN digits in every language).
import type { Lang } from '@shared/types';

const LOCALE: Record<Lang, string> = { en: 'en-IN', kn: 'kn-IN', hi: 'hi-IN', ta: 'ta-IN' };
const cache = new Map<string, Intl.DateTimeFormat>();

function fmt(lang: Lang, opts: Intl.DateTimeFormatOptions, key: string): Intl.DateTimeFormat {
  const k = `${lang}:${key}`;
  let f = cache.get(k);
  if (!f) {
    try {
      // Western digits in all languages (TDD 10.4).
      f = new Intl.DateTimeFormat(LOCALE[lang], { ...opts, numberingSystem: 'latn' });
    } catch {
      f = new Intl.DateTimeFormat('en-IN', opts);
    }
    cache.set(k, f);
  }
  return f;
}

/** "YYYY-MM-DD" (a calendar date) or an ISO timestamp -> Date. Calendar dates are local midnight. */
export function parseDate(s: string): Date {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : new Date(s);
}

/** "31 Mar 2024" in the user's language. */
export function formatDate(lang: Lang, s: string): string {
  const d = parseDate(s);
  if (Number.isNaN(d.getTime())) return s;
  return fmt(lang, { day: 'numeric', month: 'short', year: 'numeric' }, 'date').format(d);
}

/** "Sat 4" for weather columns. */
export function formatDay(lang: Lang, s: string): string {
  const d = parseDate(s);
  if (Number.isNaN(d.getTime())) return s;
  return fmt(lang, { weekday: 'short', day: 'numeric' }, 'day').format(d);
}

/** "4 Oct 2026, 14:05" for history rows. */
export function formatDateTime(lang: Lang, s: string): string {
  const d = parseDate(s);
  if (Number.isNaN(d.getTime())) return s;
  return fmt(lang, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false },
    'datetime').format(d);
}
