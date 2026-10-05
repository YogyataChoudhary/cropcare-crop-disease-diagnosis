import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, BookOpen, Check, ExternalLink, Library, Languages, SearchX } from 'lucide-react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { formatFraction, formatNumber } from '@shared/format'
import type { Crop, Evidence, KbEntryOfficer, Lang, Organ, SourceRef, TaxonomyClass } from '@shared/types'
import { api, ApiFailure } from '../api'
import { Segmented } from '../components/Charts'
import { Chip } from '../components/Chip'
import { Banner, EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { CROP_LABEL, cropOrgan, formatDay, LANG_LABEL, ORGAN_LABEL } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import { useApi } from '../lib/useApi'

const LANGS: Lang[] = ['en', 'hi', 'kn', 'ta']
const KIND_LABEL: Record<TaxonomyClass['kind'], string> = {
  fungal: 'Fungal', bacterial: 'Bacterial', viral: 'Viral', pest: 'Pest', abiotic: 'Abiotic', healthy: 'Healthy',
}
const EVIDENCE_LABEL: Record<Evidence, string> = { strong: 'Strong evidence', moderate: 'Moderate evidence', limited: 'Limited evidence' }
const WEATHER_LABEL: Record<KbEntryOfficer['weather_rule'], string> = {
  late_blight: 'Late blight rule (cool and humid days)', humid_wet: 'Humid and wet rule', none: 'No weather rule',
}
const POLICY_LABEL: Record<KbEntryOfficer['chemical_policy'], string> = {
  list: 'Chemical lines listed', consult: 'Consult the local agriculture officer', none: 'No chemical control',
}
const LOSS_LABEL: Record<KbEntryOfficer['loss']['type'], string> = {
  yield: 'Yield loss', quality: 'Quality loss', storage: 'Storage loss', none: 'No loss model',
}

type KbAll = Record<Lang, KbEntryOfficer>

/** W9 Knowledge base (FR-W70): read-only class list grouped by crop and plant part, and the officer entry. */
export default function Knowledge() {
  const { classId } = useParams()
  const [sp] = useSearchParams()
  const { classes, byId, taxonomy } = useTaxonomy()
  const cls = classId ? byId[classId] : undefined
  const listSearch = sp.toString() ? `?${sp.toString()}` : ''
  const listRef = useRef<HTMLElement>(null)
  // Keep the selected condition visible in the (scrolling) list, e.g. after a deep link.
  useEffect(() => {
    const list = listRef.current
    const el = list?.querySelector<HTMLElement>('.kb-item.selected')
    if (!list || !el) return
    if (el.offsetTop < list.scrollTop || el.offsetTop + el.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = el.offsetTop - list.clientHeight / 3
    }
  }, [classId, classes.length])

  const groups: { key: string; crop: Crop; organ: Organ; enabled: boolean; items: TaxonomyClass[] }[] = []
  for (const c of classes) {
    const key = `${c.crop}_${c.organ}`
    let g = groups.find((x) => x.key === key)
    if (!g) {
      const enabled = taxonomy?.organs[c.crop]?.[c.organ]?.enabled ?? true
      groups.push(g = { key, crop: c.crop, organ: c.organ, enabled, items: [] })
    }
    g.items.push(c)
  }

  return (
    <>
      <PageHeader title="Knowledge base" subtitle="Advice shown to farmers, with its sources. Read-only" />
      <div className="kb-layout">
        <nav className="kb-list" aria-label="Conditions" ref={listRef}>
          {classes.length === 0 && <Loading label="Loading conditions" />}
          {groups.map((g) => (
            <section key={g.key} className="kb-group">
              <h2 className="kb-group-title">
                {CROP_LABEL[g.crop]} · {ORGAN_LABEL[g.organ].toLowerCase()}
                {!g.enabled && <Chip tone="surface" title="This plant part is turned off in the app">off in the app</Chip>}
              </h2>
              {g.items.map((c) => (
                <Link key={c.id} to={`/kb/${c.id}${listSearch}`} className={`kb-item${c.id === classId ? ' selected' : ''}`}
                  aria-current={c.id === classId ? 'page' : undefined}>
                  <span className="cell-main">{c.name}</span>
                  <span className="cell-sub">{KIND_LABEL[c.kind]}{c.evidence === 'limited' ? ' · limited evidence' : ''}</span>
                </Link>
              ))}
            </section>
          ))}
        </nav>
        <div className="stack" style={{ minWidth: 0 }}>
          {!classId && (
            <Panel><EmptyState icon={Library} title="Pick a condition"
              text="Choose a condition on the left to see its summary, cultural steps, chemical lines with CIBRC status, sources, loss parameters and weather rule." /></Panel>
          )}
          {classId && taxonomy && !cls && (
            <Panel><EmptyState icon={SearchX} title="Not in the knowledge base" text={`No condition with ID ${classId}.`} /></Panel>
          )}
          {classId && (!taxonomy || cls) && <Entry key={classId} classId={classId} cls={cls} />}
        </div>
      </div>
    </>
  )
}

function Entry({ classId, cls }: { classId: string; cls: TaxonomyClass | undefined }) {
  const { data, error, loading, reload } = useApi<KbAll>(`kb:${classId}`, async (signal) => {
    const all = await Promise.all(LANGS.map((l) => api.kb(classId, l, signal)))
    return Object.fromEntries(LANGS.map((l, i) => [l, all[i]])) as KbAll
  })
  const [lang, setLang] = useState<Lang>('en')

  if (error instanceof ApiFailure && error.status === 404) {
    return <Panel><EmptyState icon={SearchX} title="Not in the knowledge base" text={`No condition with ID ${classId}.`} /></Panel>
  }
  if (!data) return error != null ? <ErrorNotice error={error} onRetry={reload} /> : <Loading />
  const en = data.en
  const shown = data[lang]
  const name = cls?.name ?? classId

  return (
    <>
      {error != null && <ErrorNotice error={error} onRetry={reload} />}
      <Panel>
        <div className="kb-head">
          <div>
            <div className="kpi-label">{cls ? cropOrgan(cls.crop, cls.organ) : classId}</div>
            <h2 className="kb-title">{name}</h2>
            <div className="chips" style={{ marginTop: 6 }}>
              {cls && <Chip tone="ground">{KIND_LABEL[cls.kind]}</Chip>}
              <Chip tone={en.evidence === 'limited' ? 'neutral' : 'ground'}>{EVIDENCE_LABEL[en.evidence]}</Chip>
              <Chip tone="ground">{en.severity ? 'Severity measured' : 'Severity not measured'}</Chip>
              {loading && <span className="spinner" aria-label="Refreshing" />}
            </div>
          </div>
          <span className="meta" style={{ fontFamily: 'ui-monospace, monospace', fontSize: 13 }}>{classId}</span>
        </div>
        <hr className="divider" />
        <dl className="dl">
          <dt>Chemical policy</dt><dd>{POLICY_LABEL[en.chemical_policy]}</dd>
          <dt>Weather rule</dt><dd>{WEATHER_LABEL[en.weather_rule]}</dd>
          <dt>Loss model</dt>
          <dd>
            {LOSS_LABEL[en.loss.type]}
            {en.loss.type !== 'none' && (
              <span className="cell-sub">
                {en.loss.cap_pct == null ? 'No citable maximum loss: no loss estimate is shown'
                  : `Up to ${formatNumber(en.loss.cap_pct)}%; ${slopeText(en.loss.cap_pct, en.loss.slope)}`}
              </span>
            )}
            {en.loss.source_text && <span className="cell-sub">Source: {en.loss.source_text}</span>}
          </dd>
          <dt>Control efficacy</dt>
          <dd>{formatFraction(en.control_efficacy)}
            <span className="cell-sub">{en.control_efficacy === 0 ? 'No treated-vs-untreated saving is shown' : 'Share of the loss avoided when treated now (impact estimate)'}</span>
          </dd>
          {en.storage_loss_text && (<><dt>Storage loss</dt><dd>{en.storage_loss_text}</dd></>)}
          <dt>Native-speaker review</dt>
          <dd>
            <div className="chips">
              {LANGS.map((l) => (
                <Chip key={l} tone={l === 'en' || !data[l].machine_translated ? 'sage' : 'neutral'}
                  icon={l === 'en' || !data[l].machine_translated ? <Check size={14} aria-hidden /> : <Languages size={14} aria-hidden />}>
                  {LANG_LABEL[l]}: {l === 'en' ? 'source text' : data[l].machine_translated ? 'machine translated' : 'reviewed'}
                </Chip>
              ))}
            </div>
          </dd>
        </dl>
      </Panel>

      <Panel title="Advice" action={
        <Segmented label="Advice language" value={lang} onChange={setLang}
          options={LANGS.map((l) => ({ value: l, label: LANG_LABEL[l] }))} />
      }>
        <div className="stack indic" lang={lang} style={{ gap: 14 }}>
          {lang !== 'en' && shown.machine_translated && <Banner>Machine translated: not yet reviewed in {LANG_LABEL[lang]}.</Banner>}
          {en.evidence === 'limited' && <Banner>Limited evidence: the model has few training photos of this condition, and the app says so.</Banner>}
          <p style={{ margin: 0, color: 'var(--ink)' }}>{shown.summary}</p>
          {shown.cultural.length > 0 && (
            <ol className="steps" aria-label="Cultural steps">
              {shown.cultural.map((c, i) => (
                <li key={i} className="step">
                  <span className="step-num">{i + 1}</span>
                  <div>{c.text}<SourceLine source={c.source} /></div>
                </li>
              ))}
            </ol>
          )}
          {shown.cultural.length === 0 && <p className="meta" style={{ margin: 0 }}>No cultural steps.</p>}
        </div>
      </Panel>

      <Panel title="Chemical control">
        <ChemicalBlock entry={en} />
      </Panel>

      <Panel title="Sources">
        <SourceList entry={en} />
      </Panel>
    </>
  )
}

function slopeText(cap: number, slope: number | null): string {
  const eff = slope ?? cap / 50
  return `${formatNumber(eff, 2)}% loss per 1% of leaf area affected${slope == null ? ' (default: maximum ÷ 50)' : ''}`
}

function SourceLine({ source }: { source: SourceRef }) {
  return (
    <div className="source">
      <BookOpen size={14} aria-hidden />
      <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
      <ExternalLink size={12} aria-hidden />
      <span>{source.publisher}{source.list_date ? `, list as on ${formatDay(source.list_date)}` : ''}</span>
      {source.region === 'non_india' && <span>(international guidance)</span>}
    </div>
  )
}

function ChemicalBlock({ entry }: { entry: KbEntryOfficer }) {
  if (entry.chemical_policy === 'consult') return <Banner>The farmer is told to consult the local agriculture officer; no chemical is named.</Banner>
  if (entry.chemical_policy === 'none' || entry.chemical.length === 0) return <p className="meta" style={{ margin: 0 }}>No chemical control for this condition.</p>
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr><th>Active ingredient</th><th>Formulation and dose</th><th className="num">Wait before harvest</th><th>CIBRC</th><th>Source</th></tr>
        </thead>
        <tbody>
          {entry.chemical.map((c, i) => (
            <tr key={i} className="score-row">
              <td><span className="cell-main">{c.active}</span></td>
              <td><div className="cell-main">{c.formulation}</div><div className="cell-sub">{c.dose}</div></td>
              <td className="num">{c.phi_days == null ? <span className="muted">Not stated</span> : `${formatNumber(c.phi_days)} days`}</td>
              <td>
                {c.cibrc === 'confirmed'
                  ? <Chip tone="sage" icon={<Check size={14} aria-hidden />}>Registered for this use</Chip>
                  : <Chip tone="neutral" icon={<AlertTriangle size={14} aria-hidden />}>Not confirmed</Chip>}
                {c.cibrc_source && (
                  <div className="cell-sub" style={{ marginTop: 4 }}>
                    {c.cibrc_source.title}{c.cibrc_source.list_date ? `, list as on ${formatDay(c.cibrc_source.list_date)}` : ''}
                  </div>
                )}
              </td>
              <td style={{ minWidth: 200 }}><a className="cell-sub" href={c.source.url} target="_blank" rel="noreferrer">{c.source.title}</a>
                <div className="cell-sub">{c.source.publisher}</div></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function SourceList({ entry }: { entry: KbEntryOfficer }) {
  const seen = new Map<string, { s: SourceRef; uses: Set<string> }>()
  const add = (s: SourceRef | null, use: string) => {
    if (!s) return
    const e = seen.get(s.key) ?? { s, uses: new Set<string>() }
    e.uses.add(use)
    seen.set(s.key, e)
  }
  entry.cultural.forEach((c) => add(c.source, 'cultural steps'))
  entry.chemical.forEach((c) => { add(c.source, 'chemical lines'); add(c.cibrc_source, 'CIBRC status') })
  const list = [...seen.values()]
  if (list.length === 0) return <p className="meta" style={{ margin: 0 }}>No sources cited.</p>
  return (
    <ul className="kb-sources">
      {list.map(({ s, uses }) => (
        <li key={s.key}>
          <div className="cell-main"><a href={s.url} target="_blank" rel="noreferrer">{s.title}</a> <ExternalLink size={12} aria-hidden /></div>
          <div className="cell-sub">
            {s.publisher} · {s.region === 'india' ? 'Indian source' : 'International guidance'}
            {s.list_date ? ` · list as on ${formatDay(s.list_date)}` : ''} · used for {[...uses].join(', ')} · key {s.key}
          </div>
        </li>
      ))}
      {entry.loss.source_text && (
        <li><div className="cell-main">Loss figures</div><div className="cell-sub">{entry.loss.source_text}</div></li>
      )}
    </ul>
  )
}
