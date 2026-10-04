// Loads a diagnosis for the result (A8) and advice (A9) screens: the cached POST response when it is in the
// current language, else GET /diagnoses/{id}?lang= (names and advice localised; FR-A71 current KB).
import { useCallback, useEffect, useState } from 'react';
import type { DiagnosisResult, Lang } from '@shared/types';
import { api, toApiError, type ApiError } from '../api';
import { useI18n } from '../i18n';
import { flow } from './flow';

export function useDiagnosis(id: string | undefined) {
  const { lang } = useI18n();
  const [state, setState] = useState<{ data: DiagnosisResult | null; lang: Lang | null; error: ApiError | null }>(() => {
    const c = id ? flow.cachedResult(id) : null;
    return { data: c, lang: c ? c.lang : null, error: null };
  });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    if (!id) return;
    const cached = flow.cachedResult(id);
    if (cached && cached.lang === lang && nonce === 0) {
      setState({ data: cached, lang, error: null });
      return;
    }
    let alive = true;
    setState((s) => ({ ...s, error: null }));
    api.diagnosis(id, lang)
      .then((d) => { if (alive) setState({ data: d, lang, error: null }); })
      .catch((e) => { if (alive) setState((s) => ({ ...s, error: toApiError(e) })); });
    return () => { alive = false; };
  }, [id, lang, nonce]);

  const setData = useCallback((d: DiagnosisResult) => setState((s) => ({ ...s, data: d })), []);
  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { data: state.data, error: state.error, setData, reload };
}
