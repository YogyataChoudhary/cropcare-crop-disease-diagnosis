// Taxonomy (GET /taxonomy?lang=en), loaded once after sign-in by components/TaxonomyProvider.tsx.
import { createContext, useContext } from 'react'
import type { Crop, Organ, Taxonomy, TaxonomyClass } from '@shared/types'

export interface TaxonomyState {
  taxonomy: Taxonomy | null
  classes: TaxonomyClass[]
  byId: Record<string, TaxonomyClass>
  /** English class name, or the id when the taxonomy is not loaded yet. */
  name: (classId: string | null | undefined) => string
  /** Classes of one head (crop_organ), e.g. for "Correct to class" (Data Model 9.4). */
  headClasses: (crop: Crop, organ: Organ) => TaxonomyClass[]
}

const empty: TaxonomyState = {
  taxonomy: null, classes: [], byId: {},
  name: (id) => id ?? '',
  headClasses: () => [],
}

export const TaxonomyContext = createContext<TaxonomyState>(empty)

export function useTaxonomy(): TaxonomyState {
  return useContext(TaxonomyContext)
}

export function buildTaxonomyState(t: Taxonomy | null): TaxonomyState {
  if (!t) return empty
  const byId: Record<string, TaxonomyClass> = {}
  for (const c of t.classes) byId[c.id] = c
  return {
    taxonomy: t,
    classes: t.classes,
    byId,
    name: (id) => (id ? byId[id]?.name ?? id : ''),
    headClasses: (crop, organ) => t.classes.filter((c) => c.crop === crop && c.organ === organ),
  }
}
