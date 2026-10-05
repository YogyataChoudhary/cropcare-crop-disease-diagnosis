import { useMemo } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api'
import { buildTaxonomyState, TaxonomyContext } from '../lib/taxonomy'
import { useApi } from '../lib/useApi'

/** Loads /taxonomy?lang=en once per session; pages read it with useTaxonomy(). */
export function TaxonomyProvider({ children }: { children: ReactNode }) {
  const { data } = useApi('taxonomy', (s) => api.taxonomy(s))
  const value = useMemo(() => buildTaxonomyState(data ?? null), [data])
  return <TaxonomyContext.Provider value={value}>{children}</TaxonomyContext.Provider>
}
