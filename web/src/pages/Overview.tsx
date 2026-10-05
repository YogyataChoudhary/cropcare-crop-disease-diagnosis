import { BarChart3, Inbox } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { formatFraction, formatNumber } from '@shared/format'
import { bandOrder } from '@shared/tokens'
import type { OverviewStats } from '@shared/types'
import { api } from '../api'
import { AuthImage } from '../components/ImageView'
import { BandChip, SampleChip, ResultChip } from '../components/Chip'
import { EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { KpiTile, Panel } from '../components/Panel'
import { diagnosesLink, globalSearch, useGlobalFilters } from '../lib/filters'
import { CROP_LABEL, cropOrgan, formatDate } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import { useApi } from '../lib/useApi'

/** W2 Overview (FR-W10): KPI tiles, diagnoses by band, top 5 conditions, latest 8 diagnoses. */
export default function Overview() {
  const { params, search, searchParams } = useGlobalFilters()
  const { data, error, loading, reload } = useApi(`overview?${search}`, (s) => api.overview(params, s))

  return (
    <>
      <PageHeader title="Overview" filters />
      {error != null && <ErrorNotice error={error} onRetry={reload} />}
      {!data && loading && <Loading />}
      {data && <OverviewBody data={data} sp={searchParams} />}
    </>
  )
}

function OverviewBody({ data, sp }: { data: OverviewStats; sp: URLSearchParams }) {
  const { byId } = useTaxonomy()
  const location = useLocation()
  const bandTotal = bandOrder.reduce((n, b) => n + data.by_band[b], 0)
  const maxBand = Math.max(1, ...bandOrder.map((b) => data.by_band[b]))
  const reviewed = data.expert_agreement

  return (
    <div className="stack">
      <div className="grid grid-kpi">
        <KpiTile label="Total diagnoses" value={formatNumber(data.total)} note="In the selected filters" />
        <KpiTile label="Unknown rate" value={formatFraction(data.unknown_rate)}
          note="Not known ÷ all except retake and server problem" />
        <KpiTile label="Pending reviews" value={formatNumber(data.pending_reviews)}
          note="Referred, unknown or not sure, not yet reviewed" to={`/review${globalSearch(sp)}`} />
        <KpiTile label="Expert agreement" value={reviewed == null ? '—' : formatFraction(reviewed)}
          note={reviewed == null ? 'No confirmed or corrected reviews yet' : 'Confirmed ÷ (confirmed + corrected)'} />
      </div>

      {data.total === 0 ? (
        <Panel>
          <EmptyState icon={Inbox} title="No diagnoses" text="Nothing matches these filters. Try a longer date range or clear the filters." />
        </Panel>
      ) : (
        <div className="grid grid-2">
          <Panel title="Diagnoses by band">
            {bandTotal === 0 ? (
              <EmptyState icon={BarChart3} title="No measured severity"
                text="No named result with a measured severity in these filters." />
            ) : (
              <div className="band-rows">
                {[...bandOrder].reverse().map((b) => (
                  <div className="band-row" key={b}>
                    <BandChip band={b} range />
                    <div className="band-track" aria-hidden>
                      {data.by_band[b] > 0 && (
                        <div className="band-bar" style={{ width: `${(data.by_band[b] / maxBand) * 100}%`, background: `var(--band-${b}-fill)` }} />
                      )}
                    </div>
                    <span className="num cell-main">{formatNumber(data.by_band[b])}</span>
                  </div>
                ))}
              </div>
            )}
            <p className="panel-note">
              Named results with a measured severity (% of leaf area affected). Not counted: {formatNumber(data.by_status.ok - bandTotal)} named
              without severity, {formatNumber(data.total - data.by_status.ok)} not sure, not known, not a plant, retake or server problem.
            </p>
          </Panel>

          <Panel title="Top conditions">
            {data.top_classes.length === 0 ? (
              <EmptyState icon={BarChart3} title="No named results" text="No diagnosis in these filters was named." />
            ) : (
              <ol className="steps" aria-label="Top 5 conditions">
                {data.top_classes.map((c, i) => {
                  const cls = byId[c.class_id]
                  return (
                    <li key={c.class_id}>
                      <Link to={diagnosesLink(sp, { class_id: c.class_id, status: 'ok' })} className="step"
                        style={{ textDecoration: 'none', alignItems: 'center', gridTemplateColumns: '34px 1fr auto' }}>
                        <span className="step-num">{i + 1}</span>
                        <span>
                          <span className="cell-main">{c.name}</span>
                          <span className="cell-sub" style={{ display: 'block' }}>
                            {cls ? cropOrgan(cls.crop, cls.organ) : c.class_id}
                          </span>
                        </span>
                        <span className="figure" style={{ fontSize: 26 }}>{formatNumber(c.count)}</span>
                      </Link>
                    </li>
                  )
                })}
              </ol>
            )}
            <p className="panel-note">Most frequent named results (status named) in these filters.</p>
          </Panel>
        </div>
      )}

      {data.latest.length > 0 && (
        <Panel title="Latest diagnoses" action={<Link className="btn btn-text" to={diagnosesLink(sp)}>All diagnoses</Link>}>
          <div className="thumb-grid">
            {data.latest.map((d) => (
              <Link key={d.id} className="thumb-card" to={`/diagnoses/${d.id}`} state={{ from: `${location.pathname}${location.search}` }}>
                <AuthImage path={d.thumb_url} alt={`${CROP_LABEL[d.crop]} ${d.organ} photo`} />
                <ResultChip status={d.status} band={d.band} pct={d.severity_pct} />
                <span className="cell-main" style={{ fontSize: 14 }}>
                  {d.status === 'ok' && d.top1 ? d.top1.name : CROP_LABEL[d.crop]}
                </span>
                <span className="cell-sub">{d.region.district} · {formatDate(d.created_at)}</span>
                {d.seeded && <span><SampleChip /></span>}
              </Link>
            ))}
          </div>
        </Panel>
      )}
    </div>
  )
}
