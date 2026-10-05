import type { ReactNode } from 'react'
import { AlertTriangle, Check, FileQuestion, Minus, X } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { formatFraction, formatNumber } from '@shared/format'
import type { Evidence, ModelReport, Thresholds } from '@shared/types'
import { api } from '../api'
import { Segmented, Swatch } from '../components/Charts'
import { CONFUSION_STEPS } from '../components/chartTheme'
import { Chip } from '../components/Chip'
import { Banner, EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { ConfusionMatrix, F1Bars, ReliabilityChart } from '../components/ModelCharts'
import type { CalBin, F1Row } from '../components/ModelCharts'
import { PageHeader } from '../components/PageHeader'
import { KpiTile, Panel } from '../components/Panel'
import { formatDate, formatDateTime, formatDay, STATUS_LABEL } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import { useApi } from '../lib/useApi'

// ---------- eval_report.json (Data Model 8), read defensively: every block may be missing ----------

type Num = number | null | undefined
type PerHead = Record<string, number>
interface PerClassId { class_id: string; precision: number; recall: number; f1: number; support: number; evidence?: Evidence }
interface FieldPerClass { n: number; top1: number; predicted_as?: Record<string, number> }
interface Coverage { n?: number; ok_share?: number; accuracy_among_ok?: number; status?: Record<string, number> }
interface HeadReport {
  classes?: string[]
  id_test?: { n?: number; accuracy?: number; macro_f1?: number; per_class?: PerClassId[]; confusion?: number[][] }
  calibration?: { T?: number; ece_before?: number; ece_after?: number; bins?: CalBin[] }
  field_dev?: { source?: string; n?: number; top1?: number; top3?: number } | null
  field_test?: {
    source?: string; n?: number; top1?: number; top3?: number; top1_ci?: [number, number]; top3_ci?: [number, number]
    ece?: number; per_class?: Record<string, FieldPerClass> | (FieldPerClass & { class_id: string })[]; coverage?: Coverage
  } | null
  loso?: { class_id: string; held_out_source: string; n: number; recall: number }[]
  ood_threshold?: number
}
type TargetStatus = 'pass' | 'fail' | 'fail_accepted' | 'not_measured'
interface EvalReport {
  model_version?: string
  created?: string
  targets?: Record<string, number | number[]>
  results?: Record<string, number | number[] | PerHead | null>
  status?: Record<string, TargetStatus>
  heads?: Record<string, HeadReport>
  field_test?: { source?: string; n?: number; E4_top1?: number; E4_ci95?: [number, number]; E5_top3?: number; E5_ci95?: [number, number]; coverage?: Coverage }
  ood?: {
    method?: string; plant_gate_auroc?: number; unknown_auroc_folds?: number[]; unknown_auroc_mean?: number
    val_auroc_mean?: PerHead; wrong_organ_flag_rate?: number; baselines?: PerHead; sample_unknown_flag_rate?: number
  }
  severity?: {
    lesion_iou?: number; lesion_min?: number; mae_pp?: number; band_within_1?: number; n_images?: number; n_annotated?: number
    mean_signed_err_pp?: number; protocol?: string; note?: string; per_disease?: Record<string, { n: number; iou: number }>
  }
  quality?: { blur_min?: number; blurred_rejected?: number; sharp_rejected?: number; motion15_rejected?: number; rule?: string }
  latency?: { p50_s?: number; p95_s?: number; n?: number; measured?: string }
  probes?: {
    shortcut_border_acc?: PerHead; chance?: PerHead
    compositing_field_dev_top1?: { on?: number; off?: number }
    backbone_field_dev_top1?: { vit_s?: number; vit_b?: number }
    backbone_latency_ms?: { vit_s?: number; vit_b?: number }
    unknown_detection_auroc?: { val?: PerHead; test?: PerHead } | PerHead
    decisions?: Record<string, string>
  }
  data?: { tuber_enabled?: boolean; per_class_unique?: Record<string, number>; dropped_classes?: unknown[]; c_same?: number }
}

// ---------- labels (TDD 12.1) ----------

const TARGETS: { id: string; metric: string; set: string; gate: boolean }[] = [
  { id: 'E1', metric: 'Top-1 accuracy, each leaf head', set: 'In-distribution test', gate: true },
  { id: 'E2', metric: 'Macro F1, each leaf head', set: 'In-distribution test', gate: true },
  { id: 'E3', metric: 'Tuber head macro F1 (else tuber mode off)', set: 'In-distribution test', gate: false },
  { id: 'E4', metric: 'Top-1 accuracy on every image, gates bypassed, pooled', set: 'PlantDoc field test, 13 classes', gate: true },
  { id: 'E5', metric: 'Top-3 accuracy on every image, pooled', set: 'PlantDoc field test', gate: false },
  { id: 'E6', metric: 'Expected calibration error (15 bins), after temperature scaling', set: 'In-distribution test', gate: true },
  { id: 'E7', metric: 'Plant gate AUROC', set: 'COCO 1,000 vs plant 1,000', gate: true },
  { id: 'E8', metric: 'Unknown detection AUROC, mean of 3 folds', set: 'Held-out classes', gate: false },
  { id: 'E9', metric: 'Lesion IoU (lesion class)', set: 'PlantSeg test, 12 classes', gate: false },
  { id: 'E10', metric: 'Severity mean absolute error', set: 'Annotated test images', gate: false },
  { id: 'E11', metric: 'Severity band within ±1', set: 'Annotated test images', gate: false },
  { id: 'E12', metric: 'Blur gate: blurred rejected / sharp rejected', set: 'Held-out field images', gate: false },
  { id: 'E13', metric: 'Server latency p95', set: '50 requests', gate: true },
]
const HEAD_LABEL: Record<string, string> = {
  tomato_leaf: 'Tomato leaf', potato_leaf: 'Potato leaf', maize_leaf: 'Maize leaf', potato_tuber: 'Potato tuber',
}
const headLabel = (h: string) => HEAD_LABEL[h] ?? h
const FOLDS = [
  'tomato target spot, potato viral, maize grasshopper',
  'tomato leaf mold, potato bacterial, maize gray leaf spot',
  'tomato mosaic virus, potato insect pest, maize fall armyworm',
]
const METHOD_LABEL: Record<string, string> = { energy: 'Energy score', msp: 'Max softmax probability', knn: 'kNN distance' }

const pct = (f: Num, d = 1) => (f == null ? '—' : formatFraction(f, d))
const dec = (f: Num, d = 3) => (f == null ? '—' : f.toFixed(d))
const ci = (c?: [number, number]) => (c ? `95% CI ${formatFraction(c[0], 1)} to ${formatFraction(c[1], 1)}` : '')
const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)

/** Wilson 95% interval for a proportion (used only where the report has no bootstrap interval). */
function wilson(p: number, n: number): [number, number] {
  const z = 1.96
  const d = 1 + (z * z) / n
  const c = (p + (z * z) / (2 * n)) / d
  const h = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d
  return [Math.max(0, c - h), Math.min(1, c + h)]
}

function formatTarget(id: string, t: number | number[] | undefined): string {
  if (t == null) return '—'
  if (Array.isArray(t)) return id === 'E12' ? `≥ ${pct(t[0], 0)} / ≤ ${pct(t[1], 0)}` : t.join(', ')
  switch (id) {
    case 'E1': case 'E4': case 'E5': case 'E11': return `≥ ${pct(t, 0)}`
    case 'E6': return `≤ ${t}`
    case 'E10': return `≤ ${t} pp`
    case 'E13': return `≤ ${t} s`
    default: return `≥ ${t}`
  }
}

function formatOne(id: string, v: number): string {
  switch (id) {
    case 'E1': case 'E4': case 'E5': case 'E11': return pct(v)
    case 'E10': return `${formatNumber(v, 1)} pp`
    case 'E13': return `${v.toFixed(3)} s`
    default: return dec(v)
  }
}

function formatResult(id: string, v: unknown): ReactNode {
  if (v == null) return <span className="muted">—</span>
  if (isNum(v)) return formatOne(id, v)
  if (Array.isArray(v)) return id === 'E12' ? `${pct(v[0])} / ${pct(v[1])}` : v.join(', ')
  if (typeof v === 'object') {
    return (
      <span className="result-heads">
        {Object.entries(v as PerHead).map(([h, x]) => (
          <span key={h}><span className="muted">{headLabel(h)}</span> {isNum(x) ? formatOne(id, x) : '—'}</span>
        ))}
      </span>
    )
  }
  return String(v)
}

function StatusBadge({ status }: { status: TargetStatus | undefined }) {
  switch (status) {
    case 'pass': return <Chip tone="sage" icon={<Check size={14} aria-hidden />}>Pass</Chip>
    case 'fail': return <Chip tone="ink" icon={<X size={14} aria-hidden />}>Fail</Chip>
    case 'fail_accepted': return <Chip tone="neutral" icon={<AlertTriangle size={14} aria-hidden />}>FAIL (accepted after fallback)</Chip>
    default: return <Chip tone="surface" icon={<Minus size={14} aria-hidden />}>Not measured</Chip>
  }
}

// ---------- page ----------

/** W8 Model report (FR-W60): eval_report.json as the evaluation wrote it, plus live expert agreement. */
export default function Model() {
  const { data, error, loading, reload } = useApi('model-report', (s) => api.modelReport(s))
  return (
    <>
      <PageHeader title="Model report" subtitle={data?.eval ? <>Model {(data.eval as EvalReport).model_version ?? '—'} · evaluated {formatDateTime((data.eval as EvalReport).created)}</> : undefined} />
      {error != null && <ErrorNotice error={error} onRetry={reload} />}
      {!data && loading && <Loading />}
      {data && !data.eval && (
        <Panel><EmptyState icon={FileQuestion} title="No evaluation report"
          text="The server has no models/eval_report.json. Run make eval, then reload." /></Panel>
      )}
      {data?.eval != null && <ModelBody report={data} ev={data.eval as EvalReport} />}
    </>
  )
}

function ModelBody({ report, ev }: { report: ModelReport; ev: EvalReport }) {
  const status = ev.status ?? {}
  const counts = { pass: 0, fail: 0, fail_accepted: 0, not_measured: 0 }
  for (const t of TARGETS) counts[status[t.id] ?? 'not_measured']++
  const fallbacks = { ...(ev as { accepted_fallbacks?: ModelReport['accepted_fallbacks'] }).accepted_fallbacks, ...report.accepted_fallbacks }
  const heads = ev.heads ?? {}
  const fieldEce = Object.entries(heads).filter(([, h]) => isNum(h.field_test?.ece))
    .map(([k, h]) => `${headLabel(k).split(' ')[0].toLowerCase()} ${dec(h.field_test!.ece, 2)}`)

  return (
    <div className="stack">
      <div className="grid grid-kpi">
        <KpiTile label="Model version" value={ev.model_version ?? '—'} note={`Evaluated ${formatDate(ev.created)}`} />
        <KpiTile label="Targets met" value={`${counts.pass} of ${TARGETS.length}`}
          note={`${counts.fail_accepted} accepted after fallback · ${counts.fail} failed · ${counts.not_measured} not measured`} />
        <KpiTile label="Field top-1 (PlantDoc)" value={pct(ev.field_test?.E4_top1 ?? (ev.results?.E4 as Num))}
          note={ci(ev.field_test?.E4_ci95) || 'E4, pooled over all field photos'} />
        <KpiTile label="Live expert agreement" value={report.expert_agreement == null ? '—' : formatFraction(report.expert_agreement)}
          note={report.reviews ? `Confirmed ÷ (confirmed + corrected), ${formatNumber(report.reviews)} reviews in total` : 'No reviews yet'} />
      </div>

      <Banner tone="info">
        Confidence is calibrated on training-style photos: “87% sure” means the model is right about 87% of the time on photos
        like its training set. On field photos it is far less accurate than its confidence
        {fieldEce.length > 0 && <> (field calibration error {fieldEce.join(', ')}; in-distribution it is under 0.05)</>}.
        Treat confidence as a ranking, not a probability, on farmers' photos.
      </Banner>

      <Panel title="Targets E1 to E13">
        <div className="table-wrap">
          <table className="table targets">
            <thead>
              <tr><th>#</th><th>Metric</th><th>Set</th><th className="num">Target</th><th>Value</th><th>Status</th></tr>
            </thead>
            <tbody>
              {TARGETS.map((t) => {
                const fb = fallbacks?.[t.id]
                const st = status[t.id]
                return (
                  <tr key={t.id} className="score-row">
                    <td className="cell-main">{t.id}</td>
                    <td><div className="cell-main">{t.metric}</div>{t.gate && <div className="cell-sub">Exit-code gate</div>}</td>
                    <td className="cell-sub">{t.set}</td>
                    <td className="num" style={{ whiteSpace: 'nowrap' }}>{formatTarget(t.id, ev.targets?.[t.id])}</td>
                    <td className="cell-main">{formatResult(t.id, ev.results?.[t.id])}</td>
                    <td>
                      <StatusBadge status={st} />
                      {st === 'fail_accepted' && fb && (
                        <div className="fallback-note">
                          <strong>Action taken:</strong> {fb.action}
                          <span className="cell-sub">Measured {formatOne(t.id, fb.measured)} · accepted {fb.date ? formatDay(fb.date) : ''}</span>
                        </div>
                      )}
                      {st === 'fail_accepted' && !fb && <div className="cell-sub">No action recorded in accepted_fallbacks.json</div>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <p className="panel-note">
          “FAIL (accepted after fallback)”: the target was missed, its pre-decided fallback (Implementation Plan, doc 06) was carried out,
          and the measured value was accepted. The evaluation exits with an error only for a failed exit-code gate that is not accepted.
        </p>
      </Panel>

      <FieldPanel ev={ev} />
      <HeadsPanel ev={ev} />
      <UnknownPanel ev={ev} thresholds={report.thresholds} />
      <ProbesPanel ev={ev} fallbacks={fallbacks} />
      <div className="grid grid-2">
        <SeverityPanel ev={ev} />
        <div className="stack">
          <GatesPanel ev={ev} thresholds={report.thresholds} />
          <LatencyPanel ev={ev} />
        </div>
      </div>
      <DataPanel ev={ev} />
    </div>
  )
}

// ---------- field (PlantDoc) ----------

function FieldPanel({ ev }: { ev: EvalReport }) {
  const ft = ev.field_test
  const heads = Object.entries(ev.heads ?? {})
  return (
    <Panel title="Field results (PlantDoc)">
      <Banner>
        PlantDoc is the field test set: it is scored once per final model and never used to choose anything.
        Choices between options use Tomato-Village only. 6 of the 13 PlantDoc classes have no field photos in training
        (tomato bacterial spot, early blight, leaf mold, yellow leaf curl and mosaic virus; maize gray leaf spot).
      </Banner>
      <div className="grid grid-kpi" style={{ marginTop: 16 }}>
        <Stat label="Top-1 (E4)" value={pct(ft?.E4_top1)} note={`${ci(ft?.E4_ci95)} · target 60%`} />
        <Stat label="Top-3 (E5)" value={pct(ft?.E5_top3)} note={`${ci(ft?.E5_ci95)} · target 80%`} />
        <Stat label="Photos" value={ft?.n != null ? formatNumber(ft.n) : '—'} note="Every image, gates bypassed, pooled over heads" />
        <Stat label="Named by the full pipeline" value={pct(ft?.coverage?.ok_share)} note="Field coverage: status named" />
      </div>
      {ft?.coverage?.status && (
        <>
          <h3 className="sub-title">Full-pipeline status on PlantDoc photos</h3>
          <StatusBars status={ft.coverage.status} />
          <p className="panel-note">How often the gates hold back a field photo. Most “Retake photo” results are “no leaf found” (the foreground gate).</p>
        </>
      )}
      <h3 className="sub-title">By head</h3>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr><th>Head</th><th className="num">Photos</th><th className="num">Top-1</th><th className="num">Top-3</th>
              <th className="num">Field ECE</th><th className="num">Named</th><th className="num">Top-1 among named</th><th className="num">Tomato-Village top-1 / top-3</th></tr>
          </thead>
          <tbody>
            {heads.map(([k, h]) => {
              const f = h.field_test
              const n = f?.n ?? 0
              const c1 = f?.top1_ci ?? (f && isNum(f.top1) && n > 0 ? wilson(f.top1, n) : undefined)
              return (
                <tr key={k}>
                  <td className="cell-main">{headLabel(k)}</td>
                  {f ? (
                    <>
                      <td className="num">{formatNumber(n)}</td>
                      <td className="num"><div className="cell-main">{pct(f.top1)}</div>{c1 && <div className="cell-sub" style={{ whiteSpace: 'nowrap' }}>{pct(c1[0])} to {pct(c1[1])}{f.top1_ci ? '' : '*'}</div>}</td>
                      <td className="num">{pct(f.top3)}</td>
                      <td className="num">{dec(f.ece, 2)}</td>
                      <td className="num">{pct(f.coverage?.ok_share)}</td>
                      <td className="num">{pct(f.coverage?.accuracy_among_ok)}</td>
                    </>
                  ) : <td colSpan={6} className="muted">No PlantDoc classes for this head</td>}
                  <td className="num">{h.field_dev ? <>{pct(h.field_dev.top1)} / {pct(h.field_dev.top3)}<div className="cell-sub">{formatNumber(h.field_dev.n ?? 0)} photos</div></> : <span className="muted">—</span>}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="panel-note">
        * Wilson 95% interval computed here from n and top-1 (the report has bootstrap intervals only for the pooled E4 and E5).
        Tomato-Village is the field development set (tomato only) used for every choice between options.
      </p>
    </Panel>
  )
}

const STATUS_ORDER = ['ok', 'uncertain', 'unknown', 'not_plant', 'bad_quality', 'error'] as const

function StatusBars({ status }: { status: Record<string, number> }) {
  return (
    <div className="hbars">
      {STATUS_ORDER.filter((s) => s in status).map((s) => (
        <div key={s} className="hbar-row">
          <span>{STATUS_LABEL[s]}</span>
          <div className="hbar-track" aria-hidden><div className={`hbar ${s === 'ok' ? 'hbar-ok' : ''}`} style={{ width: `${(status[s] ?? 0) * 100}%` }} /></div>
          <span className="num cell-main">{pct(status[s])}</span>
        </div>
      ))}
    </div>
  )
}

function Stat({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="stat">
      <div className="kpi-label">{label}</div>
      <div className="stat-figure">{value}</div>
      {note && <div className="kpi-note">{note}</div>}
    </div>
  )
}

// ---------- per head ----------

function HeadsPanel({ ev }: { ev: EvalReport }) {
  const [sp, setSp] = useSearchParams()
  const { name } = useTaxonomy()
  const keys = Object.keys(ev.heads ?? {})
  if (keys.length === 0) return null
  const head = keys.includes(sp.get('head') ?? '') ? sp.get('head')! : keys[0]
  const h = (ev.heads ?? {})[head]
  const tuber = head.endsWith('_tuber')
  const target = (tuber ? ev.targets?.E3 : ev.targets?.E2) as number | undefined
  const classes = h.classes ?? h.id_test?.per_class?.map((c) => c.class_id) ?? []
  const f1rows: F1Row[] = (h.id_test?.per_class ?? []).map((c) => ({ ...c, name: name(c.class_id) }))
  const fieldPer: (FieldPerClass & { class_id: string })[] = Array.isArray(h.field_test?.per_class)
    ? h.field_test.per_class
    : Object.entries(h.field_test?.per_class ?? {}).map(([class_id, v]) => ({ class_id, ...v }))

  return (
    <Panel title="Per head" action={
      <Segmented label="Head" value={head} onChange={(v) => setSp((p) => { const n = new URLSearchParams(p); n.set('head', v); return n }, { replace: true })}
        options={keys.map((k) => ({ value: k, label: headLabel(k) + (k.endsWith('_tuber') && ev.data?.tuber_enabled === false ? ' (off)' : '') }))} />
    }>
      {tuber && ev.data?.tuber_enabled === false && (
        <div style={{ marginBottom: 14 }}><Banner>Tuber mode is off in the app: the head is evaluated but not used.</Banner></div>
      )}
      <div className="grid grid-kpi">
        <Stat label="Test accuracy" value={pct(h.id_test?.accuracy)} note={`${formatNumber(h.id_test?.n ?? 0)} in-distribution test photos`} />
        <Stat label="Macro F1" value={dec(h.id_test?.macro_f1)} note={`Target ${target ?? '—'}${tuber ? ' (E3)' : ' (E2)'}`} />
        <Stat label="Calibration error" value={dec(h.calibration?.ece_after)} note={`Before temperature scaling ${dec(h.calibration?.ece_before)} · T ${dec(h.calibration?.T, 2)}`} />
        <Stat label="Unknown threshold" value={dec(h.ood_threshold, 2)} note="Energy score above this: not known" />
      </div>

      <div className="grid grid-2" style={{ marginTop: 22 }}>
        <div>
          <h3 className="sub-title">F1 per class</h3>
          <F1Bars rows={f1rows} target={target ?? 0.88} />
        </div>
        <div>
          <h3 className="sub-title">Reliability (in-distribution test, after scaling)</h3>
          <ReliabilityChart bins={h.calibration?.bins ?? []} />
        </div>
      </div>

      {h.id_test?.confusion && (
        <>
          <h3 className="sub-title">Confusion matrix (in-distribution test)</h3>
          <ConfusionMatrix names={classes.map((c) => name(c))} matrix={h.id_test.confusion} />
          <div className="legend chart-legend">
            <span className="legend-title">Share of the row's largest cell</span>
            {['0', 'up to 25%', '25 to 50%', '50 to 75%', 'over 75%'].map((l, i) => <Swatch key={l} fill={CONFUSION_STEPS[i]} label={l} plate={i === 0} />)}
          </div>
        </>
      )}

      {fieldPer.length > 0 && (
        <>
          <h3 className="sub-title">PlantDoc per class</h3>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Class</th><th className="num">Photos</th><th className="num">Top-1</th><th>Most often predicted as</th></tr></thead>
              <tbody>
                {fieldPer.map((c) => {
                  const ci1 = c.n > 0 ? wilson(c.top1, c.n) : null
                  return (
                    <tr key={c.class_id}>
                      <td className="cell-main">{name(c.class_id)}</td>
                      <td className="num">{formatNumber(c.n)}</td>
                      <td className="num"><div className="cell-main">{pct(c.top1)}</div>{ci1 && c.n >= 30 && <div className="cell-sub" style={{ whiteSpace: 'nowrap' }}>{pct(ci1[0])} to {pct(ci1[1])}*</div>}</td>
                      <td className="cell-sub">
                        {Object.entries(c.predicted_as ?? {}).map(([p, n]) => `${name(p)} ${formatNumber(n)}`).join(' · ') || '—'}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <p className="panel-note">* Wilson 95% interval, shown where n ≥ 30.</p>
        </>
      )}

      {(h.loso?.length ?? 0) > 0 && (
        <>
          <h3 className="sub-title">Leave one source out</h3>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Class</th><th>Held-out source</th><th className="num">Photos</th><th className="num">Recall</th></tr></thead>
              <tbody>
                {h.loso!.map((r) => (
                  <tr key={`${r.class_id}:${r.held_out_source}`}>
                    <td className="cell-main">{name(r.class_id)}</td><td>{r.held_out_source}</td>
                    <td className="num">{formatNumber(r.n)}</td><td className="num">{pct(r.recall)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="panel-note">
            Recall on one dataset's photos when that dataset is left out of training. Near zero means the class is learned from its
            source's look (background, lighting), not from the disease.
          </p>
        </>
      )}
    </Panel>
  )
}

// ---------- unknown detection ----------

function UnknownPanel({ ev, thresholds }: { ev: EvalReport; thresholds: Thresholds | null }) {
  const o = ev.ood ?? {}
  const probe = ev.probes?.unknown_detection_auroc
  const pv = (probe && 'val' in probe ? probe.val : undefined) as PerHead | undefined
  const pt = (probe && 'test' in probe ? probe.test : undefined) as PerHead | undefined
  const method = o.method ?? thresholds?.ood_method ?? 'energy'
  const methods = ['energy', 'msp', 'knn']
  const testAuroc = (m: string) => (m === method ? o.unknown_auroc_mean : o.baselines?.[m])
  return (
    <Panel title="Unknown detection">
      <p style={{ marginTop: 0 }}>
        Method: <strong>{METHOD_LABEL[method] ?? method}</strong>. A photo whose score is above its head's threshold is “not known”.
        AUROC by fold, with each fold's classes removed from training (TDD 12.3):
      </p>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Fold</th><th>Held-out classes</th><th className="num">AUROC</th></tr></thead>
          <tbody>
            {(o.unknown_auroc_folds ?? []).map((a, i) => (
              <tr key={i}><td className="cell-main">{i + 1}</td><td>{FOLDS[i] ?? '—'}</td><td className="num">{dec(a)}</td></tr>
            ))}
            <tr><td className="cell-main" colSpan={2}>Mean (E8, target ≥ {String(ev.targets?.E8 ?? 0.8)})</td><td className="num cell-main">{dec(o.unknown_auroc_mean)}</td></tr>
          </tbody>
        </table>
      </div>
      <h3 className="sub-title">Methods compared</h3>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Method</th><th className="num">Val, 3 folds</th><th className="num">Test, 3 folds</th><th className="num">Probe val</th><th className="num">Probe test</th></tr></thead>
          <tbody>
            {methods.map((m) => (
              <tr key={m}>
                <td className="cell-main">{METHOD_LABEL[m]}{m === method && <> <Chip tone="sage">in use</Chip></>}</td>
                <td className="num">{dec(o.val_auroc_mean?.[m])}</td>
                <td className="num">{dec(testAuroc(m))}</td>
                <td className="num">{dec(pv?.[m])}</td>
                <td className="num">{dec(pt?.[m])}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="panel-note">
        The 3-fold protocol ranks energy first on val; the single-split ablation probe ranks max softmax probability first
        {ev.probes?.decisions?.unknown_detection_best_on_val ? ` (recorded as “${ev.probes.decisions.unknown_detection_best_on_val}”)` : ''}.
        Energy is used because the softmax method's cut (top-1 0.66 to 0.78) sits above the 60% confidence threshold, so “not sure” could never occur.
      </p>
      <dl className="dl" style={{ marginTop: 14 }}>
        <dt>Plant gate AUROC (E7)</dt><dd>{dec(o.plant_gate_auroc)}</dd>
        <dt>Wrong plant part flagged</dt><dd>{pct(o.wrong_organ_flag_rate)} <span className="cell-sub">Tuber photos sent to a leaf head (and the reverse) that come out not known or not a plant</span></dd>
        <dt>Sample unknown flagged</dt><dd>{pct(o.sample_unknown_flag_rate)} <span className="cell-sub">Share of the sample's out-of-scope disease photos (powdery mildew) flagged as not known; the sample uses a flagged photo</span></dd>
        <dt>Thresholds</dt>
        <dd>{Object.entries(thresholds?.ood_threshold ?? {}).map(([h, t]) => `${headLabel(h)} ${t.toFixed(2)}`).join(' · ') || '—'}</dd>
      </dl>
    </Panel>
  )
}

// ---------- probes and ablations ----------

function ProbesPanel({ ev, fallbacks }: { ev: EvalReport; fallbacks: ModelReport['accepted_fallbacks'] | undefined }) {
  const p = ev.probes ?? {}
  const border = p.shortcut_border_acc ?? {}
  const decisions = p.decisions ?? {}
  return (
    <Panel title="Probes and ablations">
      <h3 className="sub-title" style={{ marginTop: 0 }}>Shortcut probe</h3>
      <p style={{ marginTop: 0 }}>
        A simple classifier that sees only the 8-pixel border of a 32 × 32 thumbnail (no leaf) predicts the class well above chance:
        the training photos' backgrounds give the class away. The model can learn the background, which is a main reason field accuracy is low.
      </p>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Head</th><th className="num">Border-only accuracy</th><th className="num">Chance</th><th className="num">Times chance</th></tr></thead>
          <tbody>
            {Object.entries(border).map(([h, a]) => {
              const c = p.chance?.[h]
              return (
                <tr key={h}><td className="cell-main">{headLabel(h)}</td><td className="num cell-main">{pct(a)}</td>
                  <td className="num">{pct(c)}</td><td className="num">{c ? `${(a / c).toFixed(1)}×` : '—'}</td></tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <h3 className="sub-title">Ablations (chosen on Tomato-Village, never on PlantDoc)</h3>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Choice</th><th>Tomato-Village top-1</th><th>Other</th><th>Decision</th></tr></thead>
          <tbody>
            <tr className="score-row">
              <td className="cell-main">Background compositing</td>
              <td>On {pct(p.compositing_field_dev_top1?.on)} · off {pct(p.compositing_field_dev_top1?.off)}</td>
              <td className="cell-sub">—</td>
              <td>{decisions.compositing ? cap(decisions.compositing) : '—'}</td>
            </tr>
            <tr className="score-row">
              <td className="cell-main">Backbone ViT-B vs ViT-S</td>
              <td>ViT-B {pct(p.backbone_field_dev_top1?.vit_b)} · ViT-S {pct(p.backbone_field_dev_top1?.vit_s)}
                <div className="cell-sub">Measured with compositing on</div></td>
              <td className="cell-sub">Backbone time ViT-B {formatNumber(p.backbone_latency_ms?.vit_b ?? 0, 1)} ms · ViT-S {formatNumber(p.backbone_latency_ms?.vit_s ?? 0, 1)} ms</td>
              <td>{decisions.backbone ? cap(decisions.backbone) : '—'}
                <div className="cell-sub">ViT-B is kept unless ViT-S is within 1 point on both val and Tomato-Village; with compositing off ViT-S was clearly worse on Tomato-Village</div></td>
            </tr>
            <tr className="score-row">
              <td className="cell-main">Partial fine-tuning (E4 fallback)</td>
              <td colSpan={2}>{fallbacks?.E4?.action ?? <span className="muted">Not recorded</span>}</td>
              <td>Frozen model kept ({ev.model_version ?? '—'})</td>
            </tr>
          </tbody>
        </table>
      </div>
    </Panel>
  )
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

// ---------- severity, gates, latency, data ----------

function SeverityPanel({ ev }: { ev: EvalReport }) {
  const s = ev.severity ?? {}
  const per = Object.entries(s.per_disease ?? {})
  return (
    <Panel title="Severity">
      <div className="grid grid-kpi" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))' }}>
        <Stat label="Lesion IoU (E9)" value={dec(s.lesion_iou)} note={`Target ≥ 0.50 · lesion threshold ${s.lesion_min ?? '—'}`} />
        <Stat label="Severity error (E10)" value={s.mae_pp == null ? '—' : `${formatNumber(s.mae_pp, 1)} pp`}
          note={`Target ≤ 8 pp · mean signed ${s.mean_signed_err_pp == null ? '—' : `${s.mean_signed_err_pp > 0 ? '+' : ''}${formatNumber(s.mean_signed_err_pp, 1)} pp`}`} />
        <Stat label="Band within ±1 (E11)" value={pct(s.band_within_1, 0)} note={`Target ≥ 85% · ${formatNumber(s.n_images ?? s.n_annotated ?? 0)} photos`} />
      </div>
      <p className="panel-note">
        E10 and E11 are measured on in-distribution test photos, most of them lab photos{s.protocol ? `: ${s.protocol}` : ''}.
        The lesion mask over-covers healthy tissue (positive signed error), so severity reads high. Maize severity is turned off in the app.
      </p>
      {per.length > 0 && (
        <>
          <h3 className="sub-title">Lesion IoU per disease (PlantSeg test)</h3>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Disease</th><th className="num">Photos</th><th className="num">IoU</th></tr></thead>
              <tbody>
                {per.map(([d, v]) => (
                  <tr key={d}><td>{cap(d)}</td><td className="num">{formatNumber(v.n)}</td><td className="num">{dec(v.iou)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Panel>
  )
}

function GatesPanel({ ev, thresholds }: { ev: EvalReport; thresholds: Thresholds | null }) {
  const q = ev.quality ?? {}
  return (
    <Panel title="Photo gates">
      <dl className="dl">
        <dt>Blur threshold</dt>
        <dd>{q.blur_min ?? thresholds?.blur_min ?? '—'} <span className="cell-sub">Variance of the Laplacian; below it the photo is retaken. {q.rule ?? ''}</span></dd>
        <dt>Blur gate (E12)</dt>
        <dd>{pct(q.blurred_rejected)} of blurred photos rejected, {pct(q.sharp_rejected)} of sharp photos rejected
          {q.motion15_rejected != null && <span className="cell-sub">Motion blur (15 px) rejected: {pct(q.motion15_rejected)}</span>}</dd>
        {thresholds && (
          <>
            <dt>Confidence</dt><dd>{pct(thresholds.confidence_min, 0)} <span className="cell-sub">Top-1 below it: not sure (top 3 shown)</span></dd>
            <dt>Plant gate</dt><dd>{pct(thresholds.plant_min, 0)} <span className="cell-sub">Plant probability below it: not a plant</span></dd>
            <dt>Leaf in photo</dt><dd>{pct(thresholds.fg_min, 0)} <span className="cell-sub">Foreground share below it: no leaf found (retake)</span></dd>
            <dt>Lesion mask</dt><dd>{thresholds.lesion_min} <span className="cell-sub">Lesion probability cut for the severity mask</span></dd>
          </>
        )}
      </dl>
    </Panel>
  )
}

function LatencyPanel({ ev }: { ev: EvalReport }) {
  const l = ev.latency ?? {}
  return (
    <Panel title="Latency (E13)">
      <div className="grid grid-kpi" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))' }}>
        <Stat label="p95" value={l.p95_s == null ? '—' : `${l.p95_s.toFixed(2)} s`} note={`Target ≤ ${String(ev.targets?.E13 ?? 1.5)} s`} />
        <Stat label="p50" value={l.p50_s == null ? '—' : `${l.p50_s.toFixed(2)} s`} note={`${formatNumber(l.n ?? 0)} requests to the running server`} />
      </div>
      {l.measured && <p className="panel-note">Measured {formatDateTime(l.measured)} on the laptop.</p>}
    </Panel>
  )
}

function DataPanel({ ev }: { ev: EvalReport }) {
  const { name } = useTaxonomy()
  const d = ev.data ?? {}
  const heads = Object.entries(ev.heads ?? {})
  const dropped = Array.isArray(d.dropped_classes) ? d.dropped_classes : null
  const unique = d.per_class_unique ? Object.entries(d.per_class_unique) : null
  return (
    <Panel title="Data">
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Head</th><th className="num">Classes</th><th className="num">Test photos</th><th className="num">PlantDoc photos</th><th className="num">Tomato-Village photos</th></tr></thead>
          <tbody>
            {heads.map(([k, h]) => (
              <tr key={k}>
                <td className="cell-main">{headLabel(k)}{k.endsWith('_tuber') && d.tuber_enabled === false && <> <Chip tone="surface">off in the app</Chip></>}</td>
                <td className="num">{formatNumber(h.classes?.length ?? h.id_test?.per_class?.length ?? 0)}</td>
                <td className="num">{formatNumber(h.id_test?.n ?? 0)}</td>
                <td className="num">{h.field_test ? formatNumber(h.field_test.n ?? 0) : '—'}</td>
                <td className="num">{h.field_dev ? formatNumber(h.field_dev.n ?? 0) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {unique && (
        <>
          <h3 className="sub-title">Unique photos per class</h3>
          <p className="meta">{unique.map(([c, n]) => `${name(c)} ${formatNumber(n)}`).join(' · ')}</p>
        </>
      )}
      <h3 className="sub-title">Dropped classes</h3>
      {dropped ? (
        dropped.length === 0 ? <p className="meta">None.</p> : (
          <ul className="meta">
            {dropped.map((x, i) => <li key={i}>{typeof x === 'string' ? x : JSON.stringify(x)}</li>)}
          </ul>
        )
      ) : (
        <p className="meta">Not listed in this evaluation report (Data Scope Table, doc 05, has the list and reasons).</p>
      )}
      <p className="panel-note">Tuber mode: {d.tuber_enabled === false ? 'off' : d.tuber_enabled ? 'on' : '—'}. Per-class test counts are in the F1 tooltips above.</p>
    </Panel>
  )
}
