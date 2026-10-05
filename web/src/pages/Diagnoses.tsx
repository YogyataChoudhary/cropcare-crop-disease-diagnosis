import { Table as TableIcon } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import { formatFraction } from '@shared/format'
import type { DiagnosisListItem, Status } from '@shared/types'
import { api } from '../api'
import type { DiagnosesParams } from '../api'
import { BandChip, Chip, SampleChip, StatusChip } from '../components/Chip'
import { EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { AuthImage } from '../components/ImageView'
import { PageHeader } from '../components/PageHeader'
import { Pagination } from '../components/Pagination'
import { Panel } from '../components/Panel'
import { PillSelect } from '../components/PillSelect'
import { Table } from '../components/Table'
import type { Column } from '../components/Table'
import { useGlobalFilters } from '../lib/filters'
import { cropOrgan, formatDateTime, STATUS_LABEL } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import { useApi } from '../lib/useApi'

const PAGE_SIZE = 25                                                  // FR-W50
const PAGE_KEYS = ['status', 'class_id', 'referred', 'reviewed', 'sort'] as const
const SORTS = ['created_desc', 'created_asc', 'severity_desc'] as const
type Sort = (typeof SORTS)[number]
const STATUSES = Object.keys(STATUS_LABEL) as Status[]

/** W6 Diagnoses (FR-W50): paged table with global + table filters, sortable by date and severity. */
export default function Diagnoses() {
  const { params, search, searchParams: sp, setFilters } = useGlobalFilters()
  const { classes } = useTaxonomy()
  const navigate = useNavigate()
  const location = useLocation()

  const sortRaw = sp.get('sort') ?? 'created_desc'
  const sort: Sort = (SORTS as readonly string[]).includes(sortRaw) ? (sortRaw as Sort) : 'created_desc'
  const page = Math.max(1, Number(sp.get('page')) || 1)
  const q: DiagnosesParams = {
    ...params, status: sp.get('status') || undefined, class_id: sp.get('class_id') || undefined,
    referred: sp.get('referred') || undefined, reviewed: sp.get('reviewed') || undefined,
    sort, page, page_size: PAGE_SIZE,
  }
  const key = `diagnoses?${search}&${PAGE_KEYS.map((k) => `${k}=${sp.get(k) ?? ''}`).join('&')}&page=${page}`
  const { data, error, loading, reload } = useApi(key, (s) => api.diagnoses(q, s))

  // Condition filter: classes of the selected crop/plant part, grouped by head.
  const crop = params.crop
  const organ = params.organ
  const heads = new Map<string, { label: string; value: string }[]>()
  for (const c of classes) {
    if ((crop && c.crop !== crop) || (organ && c.organ !== organ)) continue
    const h = cropOrgan(c.crop, c.organ)
    if (!heads.has(h)) heads.set(h, [])
    heads.get(h)!.push({ value: c.id, label: c.name })
  }

  const open = (row: DiagnosisListItem) =>
    navigate(`/diagnoses/${row.id}`, { state: { from: `${location.pathname}${location.search}` } })

  const columns: Column<DiagnosisListItem>[] = [
    { key: 'thumb', header: <span className="visually-hidden">Photo</span>, width: 56,
      render: (r) => <AuthImage path={r.thumb_url} alt="" className="thumb" /> },
    { key: 'date', header: 'Date',
      sort: { active: sort !== 'severity_desc', dir: sort === 'created_asc' ? 'asc' : 'desc', label: 'Sort by date',
        onToggle: () => setFilters({ sort: sort === 'created_desc' ? 'created_asc' : '' }) },
      render: (r) => <span style={{ whiteSpace: 'nowrap' }}>{formatDateTime(r.created_at)}</span> },
    { key: 'farmer', header: 'Farmer',
      render: (r) => <span className="chips"><span className="cell-main indic">{r.farmer}</span>{r.seeded && <SampleChip />}</span> },
    { key: 'district', header: 'District',
      render: (r) => <><div className="cell-main">{r.region.district}</div><div className="cell-sub">{r.region.state}</div></> },
    { key: 'crop', header: 'Crop / part', render: (r) => cropOrgan(r.crop, r.organ) },
    { key: 'status', header: 'Status', render: (r) => <StatusChip status={r.status} /> },
    { key: 'condition', header: 'Condition',
      render: (r) => !r.top1 ? <span className="muted">—</span>
        : r.status === 'ok' ? <span className="cell-main">{r.top1.name}</span>
        : <span className="muted" title="Model's top-1; not shown to the farmer as a diagnosis">Guess: {r.top1.name}</span> },
    { key: 'confidence', header: 'Confidence', align: 'right',
      render: (r) => r.top1 ? formatFraction(r.top1.prob) : <span className="muted">—</span> },
    { key: 'severity', header: 'Severity', align: 'right',
      sort: { active: sort === 'severity_desc', dir: 'desc', label: 'Sort by severity, highest first',
        onToggle: () => setFilters({ sort: sort === 'severity_desc' ? '' : 'severity_desc' }) },
      render: (r) => r.severity_pct != null ? `${r.severity_pct}%` : <span className="muted">—</span> },
    { key: 'band', header: 'Band', render: (r) => r.band ? <BandChip band={r.band} /> : <span className="muted">—</span> },
    { key: 'referred', header: 'Referred', render: (r) => r.referred ? <Chip tone="neutral">Referred</Chip> : <span className="muted">No</span> },
    { key: 'reviewed', header: 'Reviewed', render: (r) => r.reviewed ? <Chip tone="sage">Reviewed</Chip> : <span className="muted">No</span> },
  ]

  const yesNo = [{ value: 'true', label: 'Yes' }, { value: 'false', label: 'No' }]
  const tableFilters = (
    <div className="filterbar" style={{ justifyContent: 'flex-start' }} aria-label="Table filters">
      <PillSelect label="Status" value={sp.get('status') ?? ''} placeholder="All statuses"
        options={STATUSES.map((s) => ({ value: s, label: STATUS_LABEL[s] }))} onChange={(v) => setFilters({ status: v })} />
      <PillSelect label="Condition" value={sp.get('class_id') ?? ''} placeholder="All conditions"
        groups={[...heads].map(([label, options]) => ({ label, options }))} onChange={(v) => setFilters({ class_id: v })} />
      <PillSelect label="Referred" value={sp.get('referred') ?? ''} placeholder="Referred: any"
        options={yesNo.map((o) => ({ ...o, label: `Referred: ${o.label.toLowerCase()}` }))} onChange={(v) => setFilters({ referred: v })} />
      <PillSelect label="Reviewed" value={sp.get('reviewed') ?? ''} placeholder="Reviewed: any"
        options={yesNo.map((o) => ({ ...o, label: `Reviewed: ${o.label.toLowerCase()}` }))} onChange={(v) => setFilters({ reviewed: v })} />
    </div>
  )

  return (
    <>
      <PageHeader title="Diagnoses" filters pageKeys={PAGE_KEYS} />
      <Panel>
        <div style={{ marginBottom: 12 }}>{tableFilters}</div>
        {error != null && <ErrorNotice error={error} onRetry={reload} />}
        {!data && loading && <Loading />}
        {data && data.items.length === 0 && (
          <EmptyState icon={TableIcon} title="No diagnoses" text="Nothing matches these filters. Try a longer date range or clear the filters." />
        )}
        {data && data.items.length > 0 && (
          <div style={{ opacity: loading ? 0.6 : 1 }}>
            <Table caption="Diagnoses" columns={columns} rows={data.items} rowKey={(r) => r.id} onRowClick={open} />
            <Pagination page={data.page} pageSize={data.page_size} total={data.total}
              onPage={(p) => setFilters({ page: p > 1 ? String(p) : '' })} />
          </div>
        )}
      </Panel>
      <p className="meta" style={{ marginTop: 12 }}>
        Confidence is the model's calibrated top-1 probability (calibrated on training-style photos). Severity is the %
        of leaf area affected; it is not measured for some conditions.
      </p>
    </>
  )
}
