import { useMemo } from 'react'
import { BarChart3 } from 'lucide-react'
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, Rectangle, ReferenceArea, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { BarShapeProps } from 'recharts'
import { formatFraction, formatNumber } from '@shared/format'
import { band as bandTokens, bandOrder, color, plate } from '@shared/tokens'
import type { Band, TrendWeek } from '@shared/types'
import { api } from '../api'
import { BandChip } from '../components/Chip'
import { Swatch, TipBox } from '../components/Charts'
import { axisProps, gridProps, tooltipProps } from '../components/chartTheme'
import { EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PillSelect } from '../components/PillSelect'
import type { OptionGroup } from '../components/PillSelect'
import { useGlobalFilters } from '../lib/filters'
import { BAND_LABEL, CROP_LABEL, cropOrgan } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import { useApi } from '../lib/useApi'

const PAGE_KEYS = ['class_id'] as const
const CHART_H = 280

interface Row {
  week: string                       // week_start, the category key
  label: string                      // "05 Oct"
  empty: boolean                     // no diagnoses at all: drawn as a gap
  total: number
  unknown: number
  unknownPct: number | null
  selected: number | null
  bands: Record<Band, number>
  healthy: number | null; mild: number | null; moderate: number | null; severe: number | null; critical: number | null
}

const shortFmt = new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short' })
function shortDay(day: string): string {
  const [y, m, d] = day.split('-').map(Number)
  return shortFmt.format(new Date(y, m - 1, d))
}
function weekRange(day: string): string {
  const [y, m, d] = day.split('-').map(Number)
  const end = new Date(y, m - 1, d + 6)
  return `Week of ${shortDay(day)} to ${shortFmt.format(end)} ${end.getFullYear()}`
}

/** W4 Trends (FR-W30): weekly stacked bars by band, weekly unknown rate, weekly counts for one condition. */
export default function Trends() {
  const { params, search, searchParams, setFilters } = useGlobalFilters()
  const { data, error, loading, reload } = useApi(`trends?${search}`, (s) => api.trends(params, s))
  const classId = searchParams.get('class_id') ?? ''

  return (
    <>
      <PageHeader title="Trends" subtitle="Weekly, Monday to Sunday" filters pageKeys={PAGE_KEYS} />
      {error != null && <ErrorNotice error={error} onRetry={reload} />}
      {!data && loading && <Loading />}
      {data && <TrendsBody weeks={data} classId={classId} onClass={(id) => setFilters({ class_id: id || undefined })} />}
    </>
  )
}

function TrendsBody({ weeks, classId, onClass }: { weeks: TrendWeek[]; classId: string; onClass: (id: string) => void }) {
  const { byId, classes, name } = useTaxonomy()
  const { filters } = useGlobalFilters()

  const rows: Row[] = useMemo(() => weeks.map((w) => {
    const empty = w.total === 0
    const v = (b: Band) => (empty ? null : w.by_band[b])
    return {
      week: w.week_start, label: shortDay(w.week_start), empty, total: w.total, unknown: w.unknown,
      unknownPct: empty || w.unknown_rate == null ? null : w.unknown_rate * 100,
      selected: empty || !classId ? null : (w.by_class[classId] ?? 0),
      bands: w.by_band,
      healthy: v('healthy'), mild: v('mild'), moderate: v('moderate'), severe: v('severe'), critical: v('critical'),
    }
  }), [weeks, classId])

  const classTotals = useMemo(() => {
    const t: Record<string, number> = {}
    for (const w of weeks) for (const [c, n] of Object.entries(w.by_class)) t[c] = (t[c] ?? 0) + n
    return Object.entries(t).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1] || name(a[0]).localeCompare(name(b[0])))
      .map(([id, n]) => ({ id, n, label: conditionLabel(byId[id]?.name ?? id, byId[id]?.crop) }))
  }, [weeks, byId, name])

  const groups: OptionGroup[] = useMemo(() => {
    const out: OptionGroup[] = []
    for (const c of classes) {
      if (filters.crop && c.crop !== filters.crop) continue
      if (filters.organ && c.organ !== filters.organ) continue
      const g = cropOrgan(c.crop, c.organ)
      let grp = out.find((x) => x.label === g)
      if (!grp) out.push(grp = { label: g, options: [] })
      grp.options.push({ value: c.id, label: c.name })
    }
    return out
  }, [classes, filters.crop, filters.organ])

  if (weeks.length === 0) {
    return <Panel><EmptyState icon={BarChart3} title="No diagnoses" text="Nothing matches these filters. Try a longer date range or clear the filters." /></Panel>
  }
  const emptyWeeks = rows.filter((r) => r.empty)
  const anyData = rows.some((r) => !r.empty)
  const anyBand = rows.some((r) => !r.empty && bandOrder.some((b) => r.bands[b] > 0))
  const selName = classId ? conditionLabel(byId[classId]?.name ?? classId, byId[classId]?.crop) : ''
  const gaps = emptyWeeks.map((r) => (
    <ReferenceArea key={r.week} x1={r.week} x2={r.week} fill={color.surfacePressed} fillOpacity={1} strokeOpacity={0} ifOverflow="hidden" />
  ))

  return (
    <div className="stack">
      {!anyData && (
        <Panel><EmptyState icon={BarChart3} title="No diagnoses" text="No week in this range has any diagnoses. Try a longer date range or clear the filters." /></Panel>
      )}
      <Panel title="Diagnoses by band">
        <div className="chart" role="img" aria-label="Weekly stacked bars of named results by severity band">
          <BarChart responsive style={{ width: '100%', height: CHART_H }} data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid {...gridProps} vertical={false} />
            {gaps}
            <XAxis dataKey="week" tickFormatter={shortDay} {...axisProps} />
            <YAxis {...axisProps} allowDecimals={false} width={40} />
            <Tooltip {...tooltipProps} content={({ active, payload }) => {
              const r = active ? (payload?.[0]?.payload as Row | undefined) : undefined
              if (!r) return null
              return <TipBox title={weekRange(r.week)} rows={r.empty ? ['No diagnoses'] : [
                ...[...bandOrder].reverse().map((b) => `${BAND_LABEL[b]}: ${formatNumber(r.bands[b])}`),
                `All diagnoses: ${formatNumber(r.total)}`,
              ]} />
            }} />
            {bandOrder.map((b) => (
              <Bar key={b} dataKey={b} stackId="bands" name={BAND_LABEL[b]} fill={bandTokens[b].fill}
                stroke={plate.color} strokeWidth={plate.width} isAnimationActive={false} maxBarSize={56} />
            ))}
          </BarChart>
        </div>
        <div className="legend chart-legend">
          {bandOrder.map((b) => <BandChip key={b} band={b} range />)}
          <span className="legend-divider" aria-hidden />
          <Swatch fill={color.surfacePressed} label="No diagnoses that week (gap)" />
        </div>
        <p className="panel-note">
          Named results with a measured severity, by band. A week with no diagnoses is a gap, not a zero.
          {anyData && !anyBand && ' No named result in this range has a measured severity.'}
        </p>
      </Panel>

      <Panel title="Unknown rate">
        <div className="chart" role="img" aria-label="Weekly unknown rate line">
          <LineChart responsive style={{ width: '100%', height: 240 }} data={rows} margin={{ top: 12, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid {...gridProps} vertical={false} />
            {gaps}
            <XAxis dataKey="week" tickFormatter={shortDay} scale="band" {...axisProps} />
            <YAxis {...axisProps} domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tickFormatter={(v: number) => `${v}%`} width={48} />
            <Tooltip {...tooltipProps} cursor={{ stroke: color.inkMuted, strokeWidth: 1 }} content={({ active, payload }) => {
              const r = active ? (payload?.[0]?.payload as Row | undefined) : undefined
              if (!r) return null
              return <TipBox title={weekRange(r.week)} rows={r.empty || r.unknownPct == null ? ['No diagnoses'] : [
                `Unknown rate: ${formatFraction(r.unknownPct / 100)}`,
                `Not known: ${formatNumber(r.unknown)} of ${formatNumber(r.total)} diagnoses`,
              ]} />
            }} />
            <Line dataKey="unknownPct" name="Unknown rate" stroke={color.inkSecondary} strokeWidth={2.5} connectNulls={false}
              dot={{ r: 4, fill: color.inkSecondary, stroke: color.inkSecondary }} activeDot={{ r: 5 }} isAnimationActive={false} />
          </LineChart>
        </div>
        <div className="legend chart-legend">
          <Swatch fill={color.inkSecondary} label="Unknown rate" />
          <Swatch fill={color.surfacePressed} label="No diagnoses that week (gap)" />
        </div>
        <p className="panel-note">Not known ÷ all diagnoses except retake photo and server problem, per week.</p>
      </Panel>

      <Panel title="Conditions" action={
        <PillSelect label="Condition" value={classId} placeholder="Pick a condition" groups={groups} onChange={onClass} />
      }>
        {classTotals.length === 0 ? (
          <EmptyState icon={BarChart3} title="No named results" text="No diagnosis in these filters was named." />
        ) : (
          <>
            <h3 className="sub-title">Named results in the range</h3>
            <div className="chart" role="img" aria-label="Named results per condition in the range">
              <BarChart responsive layout="vertical" data={classTotals} margin={{ top: 0, right: 40, bottom: 0, left: 0 }}
                style={{ width: '100%', height: Math.max(120, classTotals.length * 34 + 30) }}>
                <CartesianGrid {...gridProps} horizontal={false} />
                <XAxis type="number" {...axisProps} allowDecimals={false} />
                <YAxis type="category" dataKey="label" {...axisProps} width={230} interval={0} />
                <Tooltip {...tooltipProps} content={({ active, payload }) => {
                  const r = active ? (payload?.[0]?.payload as { label: string; n: number } | undefined) : undefined
                  return r ? <TipBox title={r.label} rows={[`${formatNumber(r.n)} named results`, 'Click to show its weekly counts']} /> : null
                }} />
                <Bar dataKey="n" name="Named results" isAnimationActive={false} maxBarSize={24} cursor="pointer"
                  label={{ position: 'right', fill: color.inkMuted, fontSize: 13 }}
                  onClick={(d) => { const id = (d as { payload?: { id?: string } }).payload?.id; if (id) onClass(id === classId ? '' : id) }}
                  shape={(p: BarShapeProps) => (
                    <Rectangle {...p} fill={(p.payload as { id: string }).id === classId ? color.accentDeep : color.accent} />
                  )} />
              </BarChart>
            </div>
            <div className="legend chart-legend">
              <Swatch fill={color.accent} label="Condition" />
              <Swatch fill={color.accentDeep} label="Selected condition" />
            </div>
          </>
        )}

        {classId && (
          <>
            <hr className="divider" />
            <h3 className="sub-title">{selName}: weekly named results</h3>
            <div className="chart" role="img" aria-label={`Weekly named results for ${selName}`}>
              <BarChart responsive style={{ width: '100%', height: 240 }} data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid {...gridProps} vertical={false} />
                {gaps}
                <XAxis dataKey="week" tickFormatter={shortDay} {...axisProps} />
                <YAxis {...axisProps} allowDecimals={false} width={40} />
                <Tooltip {...tooltipProps} content={({ active, payload }) => {
                  const r = active ? (payload?.[0]?.payload as Row | undefined) : undefined
                  if (!r) return null
                  return <TipBox title={weekRange(r.week)} rows={r.empty ? ['No diagnoses'] : [`${selName}: ${formatNumber(r.selected ?? 0)}`, `All diagnoses: ${formatNumber(r.total)}`]} />
                }} />
                <Bar dataKey="selected" name={selName} fill={color.accentDeep} isAnimationActive={false} maxBarSize={56} />
              </BarChart>
            </div>
            <p className="panel-note">
              Named results (status named) whose top-1 is this condition. A week with diagnoses but none of this condition is 0; a week with no diagnoses is a gap.
            </p>
          </>
        )}
        {!classId && classTotals.length > 0 && <p className="panel-note">Pick a condition (or click its bar) to see its weekly counts.</p>}
      </Panel>
    </div>
  )
}

function conditionLabel(name: string, crop?: keyof typeof CROP_LABEL): string {
  return crop ? `${name} (${CROP_LABEL[crop].toLowerCase()})` : name
}
