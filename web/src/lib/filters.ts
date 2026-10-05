// Global filters in the URL query (FR-W02): crop, plant part, date range (default last 30 days), state,
// district. They persist across pages because Shell nav links carry the global part of the query
// (globalSearch), and survive a reload because they live only in the URL.
//
// URL keys: crop, organ, range (7d | 30d | 90d | 1y | all | custom; absent = 30d), from, to (YYYY-MM-DD,
// only with range=custom), state, district. Page-specific keys (status, class_id, page, sort, ...) are
// not global and are dropped when moving between pages.
//
// Usage in a page:
//   const { filters, params, search } = useGlobalFilters()
//   const { data } = useApi(`map?${search}`, (s) => api.map(params, s))
import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { Crop, Organ } from '@shared/types'
import type { StatsParams } from '../api'

export const GLOBAL_KEYS = ['crop', 'organ', 'range', 'from', 'to', 'state', 'district'] as const
export type GlobalKey = (typeof GLOBAL_KEYS)[number]

export type RangeKey = '7d' | '30d' | '90d' | '1y' | 'all' | 'custom'
export const RANGES: { key: RangeKey; label: string; days?: number }[] = [
  { key: '7d', label: 'Last 7 days', days: 7 },
  { key: '30d', label: 'Last 30 days', days: 30 },
  { key: '90d', label: 'Last 90 days', days: 90 },
  { key: '1y', label: 'Last 12 months', days: 365 },
  { key: 'all', label: 'All time' },
  { key: 'custom', label: 'Custom dates' },
]
export const DEFAULT_RANGE: RangeKey = '30d'

export interface GlobalFilters {
  crop?: Crop
  organ?: Organ
  range: RangeKey
  from?: string
  to?: string
  state?: string
  district?: string
}

const CROPS: readonly string[] = ['tomato', 'potato', 'maize']
const ORGANS: readonly string[] = ['leaf', 'tuber']
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/

/** Local calendar date as YYYY-MM-DD (the API takes local dates, inclusive). */
export function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function readGlobal(sp: URLSearchParams): GlobalFilters {
  const crop = sp.get('crop') ?? ''
  const organ = sp.get('organ') ?? ''
  const range = (sp.get('range') ?? DEFAULT_RANGE) as RangeKey
  const from = sp.get('from') ?? ''
  const to = sp.get('to') ?? ''
  return {
    crop: CROPS.includes(crop) ? (crop as Crop) : undefined,
    organ: ORGANS.includes(organ) ? (organ as Organ) : undefined,
    range: RANGES.some((r) => r.key === range) ? range : DEFAULT_RANGE,
    from: DAY_RE.test(from) ? from : undefined,
    to: DAY_RE.test(to) ? to : undefined,
    state: sp.get('state') || undefined,
    district: sp.get('district') || undefined,
  }
}

/** Inclusive from/to dates for a filter set; `today` is injectable for tests. */
export function dateRange(f: GlobalFilters, today: Date = new Date()): { from?: string; to?: string } {
  if (f.range === 'all') return {}
  if (f.range === 'custom') return { from: f.from, to: f.to }
  const days = RANGES.find((r) => r.key === f.range)?.days ?? 30
  const start = new Date(today)
  start.setDate(start.getDate() - (days - 1))
  return { from: isoDay(start), to: isoDay(today) }
}

/** Query parameters for /stats/* and /diagnoses (Data Model 9.1). */
export function statsParams(f: GlobalFilters, today?: Date): StatsParams {
  return { crop: f.crop, organ: f.organ, state: f.state, district: f.district, ...dateRange(f, today) }
}

/** The global part of a query string, with leading "?" (or ""). Used by nav links. */
export function globalSearch(sp: URLSearchParams): string {
  const out = new URLSearchParams()
  for (const k of GLOBAL_KEYS) {
    const v = sp.get(k)
    if (v) out.set(k, v)
  }
  const s = out.toString()
  return s ? `?${s}` : ''
}

/**
 * Link to the Diagnoses table keeping the global filters, with extra filters (e.g. a map click:
 * diagnosesLink(searchParams, { state, district })). Extra keys override; '' removes a key.
 */
export function diagnosesLink(sp: URLSearchParams, extra: Record<string, string | undefined> = {}): string {
  const out = new URLSearchParams(globalSearch(sp))
  for (const [k, v] of Object.entries(extra)) {
    if (v) out.set(k, v)
    else out.delete(k)
  }
  const s = out.toString()
  return `/diagnoses${s ? `?${s}` : ''}`
}

export function useGlobalFilters() {
  const [sp, setSp] = useSearchParams()
  const filters = useMemo(() => readGlobal(sp), [sp])
  // Recomputed per render so "last 30 days" moves with the clock; `search` is the stable fetch key.
  const params = statsParams(filters)
  const search = useMemo(() => {
    const p = statsParams(filters)
    return new URLSearchParams(Object.entries(p).filter(([, v]) => v) as [string, string][]).toString()
  }, [filters])

  /** Sets global (or page) keys; '' or undefined removes. Changing state clears district; any change resets page. */
  const setFilters = useCallback((patch: Partial<Record<string, string | undefined>>) => {
    setSp((prev) => {
      const next = new URLSearchParams(prev)
      for (const [k, v] of Object.entries(patch)) {
        if (v) next.set(k, v)
        else next.delete(k)
      }
      if ('state' in patch && !('district' in patch)) next.delete('district')
      if ('range' in patch && patch.range !== 'custom') {
        next.delete('from')
        next.delete('to')
      }
      if (next.get('range') === DEFAULT_RANGE) next.delete('range')
      if (!('page' in patch)) next.delete('page')
      return next
    }, { replace: true })
  }, [setSp])

  /** Clears the global filters (date range back to the default) and the page-specific keys given. */
  const clear = useCallback((pageKeys: readonly string[] = []) => {
    setSp((prev) => {
      const next = new URLSearchParams(prev)
      for (const k of [...GLOBAL_KEYS, ...pageKeys, 'page']) next.delete(k)
      return next
    }, { replace: true })
  }, [setSp])

  return { filters, params, search, searchParams: sp, setFilters, clear }
}
