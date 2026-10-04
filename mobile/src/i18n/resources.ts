// Static loader for every i18n area file. Do not edit per feature: add keys to i18n/<lang>/<area>.json instead.
// Every area file of every language is imported statically (Metro needs static requires).
// Area owners (phase 5): common, auth = foundation; diagnose, result = diagnose/result screens;
// history, plots, settings = history/plots/settings screens. Keys must be unique across areas
// (scripts/i18n_parity.mjs fails on duplicates). Keys starting with '_' are metadata, not strings.
import type { Lang } from '@shared/types';

import en_common from './en/common.json';
import en_auth from './en/auth.json';
import en_diagnose from './en/diagnose.json';
import en_result from './en/result.json';
import en_history from './en/history.json';
import en_plots from './en/plots.json';
import en_settings from './en/settings.json';
import kn_common from './kn/common.json';
import kn_auth from './kn/auth.json';
import kn_diagnose from './kn/diagnose.json';
import kn_result from './kn/result.json';
import kn_history from './kn/history.json';
import kn_plots from './kn/plots.json';
import kn_settings from './kn/settings.json';
import hi_common from './hi/common.json';
import hi_auth from './hi/auth.json';
import hi_diagnose from './hi/diagnose.json';
import hi_result from './hi/result.json';
import hi_history from './hi/history.json';
import hi_plots from './hi/plots.json';
import hi_settings from './hi/settings.json';
import ta_common from './ta/common.json';
import ta_auth from './ta/auth.json';
import ta_diagnose from './ta/diagnose.json';
import ta_result from './ta/result.json';
import ta_history from './ta/history.json';
import ta_plots from './ta/plots.json';
import ta_settings from './ta/settings.json';

export const AREAS = ['common', 'auth', 'diagnose', 'result', 'history', 'plots', 'settings'] as const;
export type Area = (typeof AREAS)[number];
export type Dict = Record<string, string>;

export const raw: Record<Lang, Record<Area, Record<string, unknown>>> = {
  en: { common: en_common, auth: en_auth, diagnose: en_diagnose, result: en_result, history: en_history, plots: en_plots, settings: en_settings },
  kn: { common: kn_common, auth: kn_auth, diagnose: kn_diagnose, result: kn_result, history: kn_history, plots: kn_plots, settings: kn_settings },
  hi: { common: hi_common, auth: hi_auth, diagnose: hi_diagnose, result: hi_result, history: hi_history, plots: hi_plots, settings: hi_settings },
  ta: { common: ta_common, auth: ta_auth, diagnose: ta_diagnose, result: ta_result, history: ta_history, plots: ta_plots, settings: ta_settings },
};
