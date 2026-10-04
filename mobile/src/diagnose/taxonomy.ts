// GET /taxonomy, cached per language (class names are localised): organs enabled per crop (FR-A21) and the
// class kind (ResultHeader icon) and evidence. The last loaded taxonomy is also readable outside React
// (status.ts classKind).
import { useCallback, useEffect, useState } from 'react';
import type { Lang, Taxonomy, TaxonomyClass } from '@shared/types';
import { api, toApiError, type ApiError } from '../api';
import { useI18n } from '../i18n';

const cache = new Map<Lang, Taxonomy>();
let last: Taxonomy | null = null;

export function cachedTaxonomy(): Taxonomy | null {
  return last;
}

export async function loadTaxonomy(lang: Lang, force = false): Promise<Taxonomy> {
  const hit = cache.get(lang);
  if (hit && !force) return hit;
  const t = await api.taxonomy(lang);
  cache.set(lang, t);
  last = t;
  return t;
}

export function findClass(tax: Taxonomy | null, classId: string | null | undefined): TaxonomyClass | null {
  if (!tax || !classId) return null;
  return tax.classes.find((c) => c.id === classId) ?? null;
}

export function useTaxonomy(): { taxonomy: Taxonomy | null; error: ApiError | null; reload: () => void } {
  const { lang } = useI18n();
  const [taxonomy, setTaxonomy] = useState<Taxonomy | null>(() => cache.get(lang) ?? null);
  const [error, setError] = useState<ApiError | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let alive = true;
    setError(null);
    const hit = cache.get(lang);
    if (hit) setTaxonomy(hit);
    loadTaxonomy(lang, nonce > 0)
      .then((t) => { if (alive) setTaxonomy(t); })
      .catch((e) => { if (alive) setError(toApiError(e)); });
    return () => { alive = false; };
  }, [lang, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { taxonomy, error, reload };
}
