import { useApi } from '../lib/useApi'
import { api } from '../api'
import { RANGES, useGlobalFilters } from '../lib/filters'
import type { RangeKey } from '../lib/filters'
import { CROP_LABEL, ORGAN_LABEL } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import type { Crop, Organ } from '@shared/types'
import { PillSelect } from './PillSelect'

/**
 * Global FilterBar (FR-W02, Design System 7): crop, plant part, date range (default last 30 days), state,
 * district, Clear. State lives in the URL (lib/filters.ts). `pageKeys` are page filters also removed by Clear.
 */
export function FilterBar({ pageKeys = [] }: { pageKeys?: readonly string[] }) {
  const { filters, setFilters, clear, searchParams } = useGlobalFilters()
  const { taxonomy } = useTaxonomy()
  const states = useApi('states', (s) => api.states(s))
  const districts = useApi(filters.state ? `districts:${filters.state}` : null, (s) => api.districts(filters.state!, s))

  const organs: Organ[] = ['leaf', 'tuber']
  const organEnabled = (o: Organ) => !taxonomy || Object.values(taxonomy.organs).some((m) => m[o]?.enabled)
  const isSet = ['crop', 'organ', 'range', 'from', 'to', 'state', 'district', ...pageKeys].some((k) => searchParams.has(k))

  return (
    <div className="filterbar" role="search" aria-label="Filters">
      <PillSelect label="Crop" value={filters.crop ?? ''} placeholder="All crops"
        options={(Object.keys(CROP_LABEL) as Crop[]).map((c) => ({ value: c, label: CROP_LABEL[c] }))}
        onChange={(v) => setFilters({ crop: v })} />
      <PillSelect label="Plant part" value={filters.organ ?? ''} placeholder="All plant parts"
        options={organs.map((o) => ({ value: o, label: organEnabled(o) ? ORGAN_LABEL[o] : `${ORGAN_LABEL[o]} (off)` }))}
        onChange={(v) => setFilters({ organ: v })} />
      <PillSelect label="Date range" value={filters.range}
        options={RANGES.map((r) => ({ value: r.key, label: r.label }))}
        onChange={(v) => setFilters({ range: v as RangeKey })} />
      {filters.range === 'custom' && (
        <>
          <label>
            <span className="visually-hidden">From date</span>
            <input className="date-input" type="date" value={filters.from ?? ''} max={filters.to}
              onChange={(e) => setFilters({ from: e.target.value })} />
          </label>
          <label>
            <span className="visually-hidden">To date</span>
            <input className="date-input" type="date" value={filters.to ?? ''} min={filters.from}
              onChange={(e) => setFilters({ to: e.target.value })} />
          </label>
        </>
      )}
      <PillSelect label="State" value={filters.state ?? ''} placeholder="All states"
        options={(states.data ?? (filters.state ? [filters.state] : [])).map((s) => ({ value: s, label: s }))}
        onChange={(v) => setFilters({ state: v })} />
      <PillSelect label="District" value={filters.district ?? ''}
        placeholder={filters.state ? 'All districts' : 'District (pick a state)'} disabled={!filters.state}
        options={(districts.data ?? (filters.district ? [{ district: filters.district }] : []))
          .map((d) => ({ value: d.district, label: d.district }))}
        onChange={(v) => setFilters({ district: v })} />
      <button type="button" className="btn btn-text" onClick={() => clear(pageKeys)} disabled={!isSet}>Clear</button>
    </div>
  )
}
