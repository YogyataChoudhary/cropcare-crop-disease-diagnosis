import { useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { AlertTriangle, BookOpen, CloudRain, Droplets, ExternalLink, SearchX, Thermometer } from 'lucide-react'
import { useLocation, useParams } from 'react-router-dom'
import { formatFraction, formatNumber, formatRupees } from '@shared/format'
import type { Advice, DiagnosisResult, Impact, Lang, SourceRef, WeatherRisk } from '@shared/types'
import { api, ApiFailure } from '../api'
import { BandChip, Chip, SampleChip, StatusChip } from '../components/Chip'
import { Banner, EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { ImageView } from '../components/ImageView'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PredictionList } from '../components/PredictionList'
import { ReviewForm, ReviewSummary } from '../components/ReviewPanel'
import { SeverityMeter } from '../components/SeverityMeter'
import { globalSearch } from '../lib/filters'
import {
  BAND_LABEL, cropOrgan, formatDateTime, formatDay, LANG_LABEL, REASON_LABEL, STATUS_LABEL,
} from '../lib/labels'
import { useApi } from '../lib/useApi'

/** W7 Diagnosis detail (FR-W51). */
export default function DiagnosisDetail() {
  const { id = '' } = useParams()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? `/diagnoses${globalSearch(new URLSearchParams(location.search))}`
  const [lang, setLang] = useState<Lang | undefined>(undefined)       // undefined: as the farmer saw it
  const [saved, setSaved] = useState<DiagnosisResult | null>(null)
  const { data, error, loading, reload } = useApi(`diagnosis:${id}:${lang ?? ''}`, (s) => api.diagnosis(id, lang, s))
  const d = saved && saved.id === id ? saved : data
  const back = { to: from, label: from.startsWith('/review') ? 'Review queue' : from === '/' || from.startsWith('/?') ? 'Overview' : 'Diagnoses' }

  if (error instanceof ApiFailure && error.status === 404) {
    return (
      <>
        <PageHeader title="Diagnosis" back={back} />
        <EmptyState icon={SearchX} title="Diagnosis not found" text={`No diagnosis with ID ${id}.`} />
      </>
    )
  }
  if (!d) {
    return (
      <>
        <PageHeader title="Diagnosis" back={back} />
        {error != null ? <ErrorNotice error={error} onRetry={reload} /> : <Loading />}
      </>
    )
  }

  return (
    <>
      <PageHeader title="Diagnosis" back={back}
        subtitle={<>{cropOrgan(d.crop, d.organ)} · {d.region.district}, {d.region.state} · {formatDateTime(d.created_at)}</>}
        actions={d.seeded ? <SampleChip /> : undefined} />
      {error != null && <ErrorNotice error={error} onRetry={reload} />}
      <div className="detail-grid">
        <div className="stack">
          <ResultHeader d={d} />
          <ImageView key={d.id} alt="Farmer's photo"
            sources={{ photo: d.image_url, lesion: d.severity?.lesion_url ?? null, heatmap: d.cam_url }} />
          <Panel title="Model top 3"><PredictionList top={d.top} /></Panel>
          <Panel title="Scores"><Scores d={d} /></Panel>
        </div>
        <div className="stack">
          <Panel title="Expert review">
            {d.review ? <ReviewSummary review={d.review} /> : (
              <>
                {d.referred && <p className="meta" style={{ marginTop: 0 }}>
                  {d.status === 'unknown' ? 'Referred automatically (not known).' : 'Referred by the farmer.'}</p>}
                <ReviewForm key={d.id} item={d} onSaved={(r) => setSaved(r)} onAlreadyReviewed={() => { setSaved(null); reload() }} />
              </>
            )}
          </Panel>
          <Panel title="Severity"><SeverityBlock d={d} /></Panel>
          <Panel title="Advice as the farmer saw it"
            action={d.lang !== 'en' && d.advice ? (
              <button type="button" className="btn btn-text" disabled={loading}
                onClick={() => { setSaved(null); setLang(lang ? undefined : 'en') }}>
                {lang ? `Show in ${LANG_LABEL[d.lang]}` : 'Show in English'}
              </button>
            ) : undefined}>
            <AdviceBlock d={d} shownLang={lang ?? d.lang} />
          </Panel>
          <Panel title={<>Impact <Chip tone="ground">illustrative</Chip></>}><ImpactBlock impact={d.impact} d={d} /></Panel>
          <Panel title="Weather"><WeatherBlock weather={d.weather} /></Panel>
          <Panel title="Record"><RecordBlock d={d} /></Panel>
        </div>
      </div>
    </>
  )
}

// ---------- header (Design System 6 ResultHeader, portal variant) ----------

function ResultHeader({ d }: { d: DiagnosisResult }) {
  const top1 = d.top[0]
  let style: CSSProperties
  if (d.status === 'ok' && d.severity) {
    style = d.severity.band === 'healthy'
      ? { background: 'var(--sage-dark)', color: 'var(--sage-palest)' }
      : { background: `var(--band-${d.severity.band}-fill)`, color: `var(--band-${d.severity.band}-ink)` }
  } else if (d.status === 'ok') {
    style = { background: 'var(--surface)', color: 'var(--ink)' }
  } else if (d.status === 'uncertain' || d.status === 'unknown') {
    style = { background: 'var(--surface-pressed)', color: 'var(--ink-secondary)' }
  } else {
    style = { background: 'var(--surface)', color: 'var(--ink)' }
  }
  const name = d.status === 'ok' && top1 ? top1.name : STATUS_LABEL[d.status]
  return (
    <div className="result-head" style={style}>
      <span className="label">{cropOrgan(d.crop, d.organ)}</span>
      <span className="result-name" style={{ color: 'inherit' }}>{name}</span>
      <div className="chips">
        {top1 && (d.status === 'ok' || d.status === 'uncertain' || d.status === 'unknown') && (
          <Chip tone="ground">{formatFraction(top1.prob)} sure{d.status !== 'ok' ? `: ${top1.name}` : ''}</Chip>
        )}
        {d.status === 'ok' && d.severity && <BandChip band={d.severity.band} pct={d.severity.pct} />}
        {d.status !== 'ok' && <StatusChip status={d.status} />}
        {d.reason && <span style={{ fontSize: 14 }}>{REASON_LABEL[d.reason] ?? d.reason}</span>}
      </div>
    </div>
  )
}

// ---------- scores ----------

const fix = (n: number | null | undefined, digits = 1) => (n == null ? '—' : n.toFixed(digits))

function Scores({ d }: { d: DiagnosisResult }) {
  const s = d.scores
  // Gate thresholds from /model/report (models/thresholds.json); null when the server has none: text fallback.
  const t = useApi('model-report', (sig) => api.modelReport(sig)).data?.thresholds ?? null
  const vs = (v: ReactNode, th: string | null) => (th == null ? v : <span>{v} <span className="muted">vs threshold {th}</span></span>)
  const oodAbove = s.ood_score != null && s.ood_threshold != null ? s.ood_score > s.ood_threshold : null
  const ood = s.ood_score == null ? '—' : (
    <span>{fix(s.ood_score, 2)} <span className="muted">vs threshold {fix(s.ood_threshold, 2)}</span></span>
  )
  const rows: { k: string; v: ReactNode; note: string }[] = [
    { k: 'Blur', v: s.blur == null ? '—' : vs(fix(s.blur), t ? fix(t.blur_min) : null),
      note: `Variance of the Laplacian; higher is sharper. Below the blur threshold${t ? ` (${fix(t.blur_min)})` : ''} the photo is retaken` },
    { k: 'Brightness', v: fix(s.brightness), note: 'Mean grey level 0 to 255; retake below 40 or above 220' },
    { k: 'Subject area', v: s.foreground_frac == null ? '—' : vs(formatFraction(s.foreground_frac), t ? formatFraction(t.fg_min) : null),
      note: `Leaf (foreground) share of the photo; no subject below ${t ? formatFraction(t.fg_min) : '10%'}` },
    { k: 'Plant probability', v: s.plant_prob == null ? '—' : vs(formatFraction(s.plant_prob), t ? formatFraction(t.plant_min) : null),
      note: `Plant gate; "not a plant" below ${t ? formatFraction(t.plant_min) : '50%'}` },
    { k: 'Unknown (energy) score', v: ood, note: oodAbove == null ? 'Not computed for this result' : oodAbove
      ? 'Above the threshold: not like any known condition (not known)'
      : 'At or below the threshold: like a known condition. Higher means less familiar' },
    { k: 'Top-1 probability', v: d.top[0] ? vs(formatFraction(d.top[0].prob), t ? formatFraction(t.confidence_min) : null) : '—',
      note: `Calibrated on training-style photos; "not sure" below the confidence threshold${t ? ` (${formatFraction(t.confidence_min)})` : ''}` },
  ]
  return (
    <table className="table">
      <tbody>
        {rows.map(({ k, v, note }) => (
          <tr key={k} className="score-row">
            <td><div className="cell-main">{k}</div><div className="cell-sub">{note}</div></td>
            <td className="num cell-main" style={{ whiteSpace: 'nowrap' }}>{v}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

// ---------- severity ----------

function SeverityBlock({ d }: { d: DiagnosisResult }) {
  if (d.severity) {
    return (
      <div className="stack" style={{ gap: 10 }}>
        <div className="chips" style={{ alignItems: 'baseline', gap: 10 }}>
          <span className="figure">{d.severity.pct}%</span>
          <span>of leaf area affected</span>
          <BandChip band={d.severity.band} />
        </div>
        <SeverityMeter pct={d.severity.pct} band={d.severity.band} />
        <p className="meta" style={{ margin: 0 }}>Band {BAND_LABEL[d.severity.band]}. Measured from the lesion mask; the Lesions view shows it.</p>
      </div>
    )
  }
  if (d.severity_note === 'not_measured_for_class') return <p className="meta" style={{ margin: 0 }}>Severity is not measured for this condition.</p>
  if (d.severity_note === 'not_applicable') return <p className="meta" style={{ margin: 0 }}>Severity does not apply to tubers.</p>
  return <p className="meta" style={{ margin: 0 }}>No severity: the result is "{STATUS_LABEL[d.status]}".</p>
}

// ---------- advice ----------

function SourceLine({ source, dark }: { source: SourceRef; dark?: boolean }) {
  return (
    <div className="source" style={dark ? { color: 'var(--accent-paler)' } : undefined}>
      <BookOpen size={14} aria-hidden />
      <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
      <ExternalLink size={12} aria-hidden />
      <span>{source.publisher}{source.list_date ? `, list as on ${formatDay(source.list_date)}` : ''}</span>
      {source.region === 'non_india' && <span>(international guidance)</span>}
    </div>
  )
}

function AdviceBlock({ d, shownLang }: { d: DiagnosisResult; shownLang: Lang }) {
  const a: Advice | null = d.advice
  if (!a) {
    if (d.status === 'ok') return <p className="meta" style={{ margin: 0 }}>No knowledge-base entry was available for this result.</p>
    return <p className="meta" style={{ margin: 0 }}>No advice: the farmer saw "{STATUS_LABEL[d.status]}"{d.status === 'uncertain' ? ' with the top 3 only' : ''}.</p>
  }
  return (
    <div className="stack indic" lang={shownLang} style={{ gap: 14 }}>
      <p className="meta" style={{ margin: 0 }}>
        Shown in {LANG_LABEL[shownLang]}{shownLang === d.lang ? ' (the farmer\'s language)' : ''}, from the current knowledge base.
      </p>
      {a.machine_translated && <Banner>Machine translated: not yet reviewed in {LANG_LABEL[shownLang]}.</Banner>}
      {d.evidence === 'limited' && <Banner>Limited evidence for this condition: the model has few training photos of it.</Banner>}
      <p style={{ margin: 0, color: 'var(--ink)' }}>{a.summary}</p>
      {a.cultural.length > 0 && (
        <ol className="steps">
          {a.cultural.map((c, i) => (
            <li key={i} className="step">
              <span className="step-num">{i + 1}</span>
              <div>{c.text}<SourceLine source={c.source} /></div>
            </li>
          ))}
        </ol>
      )}
      {a.chemical_policy === 'list' && a.chemical.length > 0 && (
        <div className="chem-panel">
          {a.chemical.map((c, i) => (
            <div key={i} className="chem-row">
              <div className="chem-active">{c.active}</div>
              <div className="chem-sub">{c.formulation} · {c.dose}</div>
              <div className="chem-sub">
                {c.phi_days != null ? `Wait before harvest: ${c.phi_days} days` : 'Wait before harvest: not stated'}
                {' · '}CIBRC: {c.cibrc === 'confirmed' ? 'registered for this use' : 'not confirmed'}
              </div>
              {c.cibrc === 'not_confirmed' && (
                <div className="chem-note"><AlertTriangle size={14} aria-hidden />Not confirmed in the CIBRC list for this crop and use.</div>
              )}
              <SourceLine source={c.source} dark />
              {c.cibrc_source && c.cibrc_source.key !== c.source.key && <SourceLine source={c.cibrc_source} dark />}
            </div>
          ))}
        </div>
      )}
      {a.chemical_policy === 'consult' && <Banner>Chemical control: the farmer is told to consult the local agriculture officer.</Banner>}
      {a.chemical_policy === 'none' && <p className="meta" style={{ margin: 0 }}>No chemical control for this condition.</p>}
      {a.storage_loss_text && <p style={{ margin: 0 }}>{a.storage_loss_text}</p>}
    </div>
  )
}

// ---------- impact ----------

function ImpactBlock({ impact, d }: { impact: Impact | null; d: DiagnosisResult }) {
  if (!impact) {
    const why = d.status !== 'ok' ? `the result is "${STATUS_LABEL[d.status]}"`
      : !d.severity ? 'severity is not measured for this condition'
      : d.severity.band === 'healthy' ? 'the leaf is healthy'
      : 'no loss model or yield baseline applies'
    return <p className="meta" style={{ margin: 0 }}>No loss estimate: {why}.</p>
  }
  const kg = (n: number | null) => (n == null ? '—' : `${formatNumber(n)} kg`)
  const rs = (n: number | null) => (n == null ? '' : ` · ${formatRupees(n)}`)
  return (
    <div className="stack" style={{ gap: 12 }}>
      <dl className="dl">
        <dt>If untreated</dt>
        <dd><span className="figure" style={{ fontSize: 26 }}>{kg(impact.kg_lost_untreated)}{rs(impact.rupees_untreated)}</span></dd>
        <dt>If treated now</dt>
        <dd>{impact.kg_lost_treated == null ? <span className="muted">No effective treatment (control efficacy 0)</span>
          : <span className="figure" style={{ fontSize: 26 }}>{kg(impact.kg_lost_treated)}{rs(impact.rupees_treated)}</span>}</dd>
        {impact.treatment_delta_rupees != null && (<>
          <dt>Could save</dt>
          <dd style={{ color: 'var(--sage-dark)', fontWeight: 700 }}>{formatRupees(impact.treatment_delta_rupees)}</dd>
        </>)}
      </dl>
      <hr className="divider" style={{ margin: 0 }} />
      <dl className="dl">
        <dt>Area</dt><dd>{impact.per_hectare ? 'Per hectare (no plot area)' : `${formatNumber(impact.area_ha, 2)} ha plot`}</dd>
        <dt>Yield loss</dt><dd>{formatNumber(impact.loss_pct, 1)}% <span className="cell-sub">{impact.loss_source}</span></dd>
        <dt>Baseline yield</dt>
        <dd>{formatNumber(impact.baseline_kg_ha)} kg/ha <span className="cell-sub">{impact.baseline_level}, {impact.baseline_years}; {impact.baseline_source}</span></dd>
        <dt>Price</dt>
        <dd>{impact.price_per_quintal == null ? 'No price available' : <>
          {formatRupees(impact.price_per_quintal)} per quintal
          <span className="cell-sub">{impact.price_level ?? ''}{impact.price_date ? `, ${formatDay(impact.price_date)}` : ''}{impact.price_is_seed ? ' (seed price, not live)' : ''}</span>
        </>}</dd>
        <dt>Control efficacy</dt><dd>{formatFraction(impact.control_efficacy)}</dd>
      </dl>
    </div>
  )
}

// ---------- weather ----------

const RISK_STYLE: Record<WeatherRisk['level'], CSSProperties> = {
  low: { background: 'var(--sage-pale)', color: 'var(--sage-ink)' },
  medium: { background: 'var(--accent-pale)', color: 'var(--accent-ink)' },
  high: { background: 'var(--accent-deep)', color: 'var(--accent-pale)' },
}
const RULE_LABEL: Record<WeatherRisk['rule'], string> = { late_blight: 'Late blight weather rule', humid_wet: 'Humid and wet weather rule' }
const BASIS_LABEL: Record<WeatherRisk['location_basis'], string> = { gps: 'photo GPS', plot: 'plot location', district: 'district centre' }

function WeatherBlock({ weather }: { weather: WeatherRisk | null }) {
  if (!weather) return <p className="meta" style={{ margin: 0 }}>No weather check for this result (no weather rule, the forecast was unavailable, or seeded sample data).</p>
  return (
    <div className="stack" style={{ gap: 12 }}>
      <div className="chips">
        <span className="chip" style={RISK_STYLE[weather.level]}>{weather.level[0].toUpperCase() + weather.level.slice(1)} risk</span>
        <span>{RULE_LABEL[weather.rule]}</span>
      </div>
      <div className="risk-days">
        {weather.days.map((w) => (
          <div key={w.date} className={`risk-day${w.counts ? ' counts' : ''}`}>
            <div className="cell-main">{formatDay(w.date)}</div>
            <div><Thermometer size={14} aria-hidden /> {fix(w.t_max, 0)}° / {fix(w.t_min, 0)}°C</div>
            <div><Droplets size={14} aria-hidden /> RH {fix(w.rh_mean, 0)}%</div>
            <div><CloudRain size={14} aria-hidden /> {fix(w.precip_mm, 1)} mm</div>
          </div>
        ))}
      </div>
      <p className="meta" style={{ margin: 0 }}>
        Source: {weather.source}, at the {BASIS_LABEL[weather.location_basis]}. Underlined days count toward the risk.
        Weather risk is not a disease forecast.
      </p>
    </div>
  )
}

// ---------- record ----------

function RecordBlock({ d }: { d: DiagnosisResult }) {
  return (
    <dl className="dl">
      <dt>Region</dt><dd>{d.region.district}, {d.region.state}</dd>
      <dt>Location</dt><dd>{d.lat != null && d.lon != null ? `${d.lat.toFixed(4)}, ${d.lon.toFixed(4)} (GPS)` : 'No GPS; district centre used'}</dd>
      <dt>Plot</dt><dd>{d.plot_id != null ? `Plot #${d.plot_id}` : 'No plot'}</dd>
      <dt>Farmer's language</dt><dd>{LANG_LABEL[d.lang]}</dd>
      <dt>Referred</dt><dd>{d.referred ? 'Yes' : 'No'}</dd>
      <dt>Model</dt><dd>{d.model_version} · {formatNumber(d.latency_ms)} ms</dd>
      <dt>Created</dt><dd>{formatDateTime(d.created_at)}</dd>
      <dt>ID</dt><dd style={{ fontFamily: 'ui-monospace, monospace', fontSize: 13, overflowWrap: 'anywhere' }}>{d.id}</dd>
    </dl>
  )
}
