import { useCallback, useMemo, useState } from 'react'
import { MapPinOff } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { formatFraction, formatNumber } from '@shared/format'
import { bandOrder } from '@shared/tokens'
import type { MapPoint } from '@shared/types'
import { api } from '../api'
import { BandChip, Chip } from '../components/Chip'
import { Segmented, Swatch } from '../components/Charts'
import { circleFill, UNKNOWN_STEPS } from '../components/chartTheme'
import type { MapColouring } from '../components/chartTheme'
import DistrictMap from '../components/DistrictMap'
import { Banner, EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { Table } from '../components/Table'
import type { Column } from '../components/Table'
import { diagnosesLink, useGlobalFilters } from '../lib/filters'
import { cropOrgan } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import { useApi } from '../lib/useApi'

const PAGE_KEYS = ['colour'] as const

/** W3 Map (FR-W20): one circle per district, fill by worst band or unknown rate; click opens Diagnoses. */
export default function MapPage() {
  const { params, search, searchParams, setFilters } = useGlobalFilters()
  const { data, error, loading, reload } = useApi(`map?${search}`, (s) => api.map(params, s))
  const colouring: MapColouring = searchParams.get('colour') === 'unknown' ? 'unknown' : 'band'
  const [tileError, setTileError] = useState(false)
  const onTileError = useCallback(() => setTileError(true), [])
  const navigate = useNavigate()
  const { byId } = useTaxonomy()
  const conditionName = useCallback((id: string) => {
    const c = byId[id]
    return c ? `${c.name} (${cropOrgan(c.crop, c.organ)})` : id
  }, [byId])
  const open = useCallback((p: MapPoint) => navigate(diagnosesLink(searchParams, { state: p.region.state, district: p.region.district })),
    [navigate, searchParams])

  const points = useMemo(() => (data ?? []).filter((p) => p.region && Number.isFinite(p.region.lat) && Number.isFinite(p.region.lon)), [data])
  const total = points.reduce((n, p) => n + p.count, 0)

  return (
    <>
      <PageHeader title="Map" subtitle="Diagnoses by district, at each district's centre" filters pageKeys={PAGE_KEYS} />
      {error != null && <ErrorNotice error={error} onRetry={reload} />}
      {!data && loading && <Loading />}
      {data && (
        <div className="stack">
          <Panel title="Districts"
            action={<Segmented label="Colour circles by" value={colouring}
              options={[{ value: 'band', label: 'Worst band' }, { value: 'unknown', label: 'Unknown rate' }]}
              onChange={(v) => setFilters({ colour: v === 'unknown' ? 'unknown' : undefined })} />}>
            {tileError && (
              <div style={{ marginBottom: 12 }}>
                <Banner>Map tiles could not load (no internet?). Circles are drawn on a plain background.</Banner>
              </div>
            )}
            <div className="map-frame">
              <DistrictMap points={points} colouring={colouring} conditionName={conditionName} onSelect={open} onTileError={onTileError} />
              {points.length === 0 && (
                <div className="map-empty"><EmptyState icon={MapPinOff} title="No diagnoses"
                  text="Nothing matches these filters. Try a longer date range or clear the filters." /></div>
              )}
            </div>
            <MapLegend colouring={colouring} />
            <p className="panel-note">
              {formatNumber(points.length)} district{points.length === 1 ? '' : 's'}, {formatNumber(total)} diagnoses.
              Circle size grows with the number of diagnoses (radius 6 + 4 × √count px, at most 30).{' '}
              {colouring === 'band'
                ? 'Fill is the worst severity band among named results with a measured severity.'
                : 'Fill is the unknown rate: not known ÷ all diagnoses except retake and server problem.'}
              {' '}Hover a circle for details; click it to open those diagnoses.
            </p>
          </Panel>
          {points.length > 0 && (
            <Panel title="By district">
              <DistrictTable points={points} colouring={colouring} conditionName={conditionName} onOpen={open} />
            </Panel>
          )}
        </div>
      )}
    </>
  )
}

function MapLegend({ colouring }: { colouring: MapColouring }) {
  if (colouring === 'unknown') {
    return (
      <div className="legend map-legend" aria-label="Legend: unknown rate">
        <span className="legend-title">Unknown rate</span>
        {UNKNOWN_STEPS.map((s) => <Swatch key={s.label} fill={s.fill} label={s.label} plate />)}
      </div>
    )
  }
  return (
    <div className="legend map-legend" aria-label="Legend: worst band">
      <span className="legend-title">Worst band</span>
      {bandOrder.map((b) => <BandChip key={b} band={b} range />)}
      <span className="legend-divider" aria-hidden />
      <Chip tone="neutral">No measured severity</Chip>
    </div>
  )
}

function DistrictTable({ points, colouring, conditionName, onOpen }: {
  points: MapPoint[]; colouring: MapColouring; conditionName: (id: string) => string; onOpen: (p: MapPoint) => void
}) {
  const columns: Column<MapPoint>[] = [
    { key: 'swatch', header: <span className="visually-hidden">Colour</span>, width: 36,
      render: (p) => <span className="swatch-box swatch-round" style={{ background: circleFill(p, colouring) }} aria-hidden /> },
    { key: 'district', header: 'District', render: (p) => <><div className="cell-main">{p.region.district}</div><div className="cell-sub">{p.region.state}</div></> },
    { key: 'count', header: 'Diagnoses', align: 'right', render: (p) => <span className="cell-main">{formatNumber(p.count)}</span> },
    { key: 'dominant', header: 'Dominant condition', render: (p) => p.dominant_class_id ? conditionName(p.dominant_class_id) : <span className="muted">None named</span> },
    { key: 'band', header: 'Worst band', render: (p) => p.worst_band ? <BandChip band={p.worst_band} /> : <Chip tone="neutral">No measured severity</Chip> },
    { key: 'unknown', header: 'Unknown rate', align: 'right', render: (p) => formatFraction(p.unknown_rate) },
  ]
  return <Table columns={columns} rows={points} rowKey={(p) => String(p.region.id)} onRowClick={onOpen}
    caption="Diagnoses by district; a row opens the Diagnoses table for that district" />
}
