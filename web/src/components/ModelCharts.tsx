// Model report charts (FR-W60, TDD 11, Design System 8.1): reliability diagram, per-class F1 bars by evidence
// level with the target line, and the row-normalised confusion matrix as an HTML table.
import {
  Bar, BarChart, CartesianGrid, ComposedChart, Line, Rectangle, ReferenceLine, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { BarShapeProps } from 'recharts'
import { formatFraction, formatNumber } from '@shared/format'
import { color } from '@shared/tokens'
import type { Evidence } from '@shared/types'
import { axisProps, CONFUSION_STEPS, confusionInk, confusionStep, EVIDENCE_FILL, gridProps, tooltipProps } from './chartTheme'
import { Swatch, TipBox } from './Charts'


// ---------- reliability diagram ----------

export interface CalBin { conf: number; acc: number; n: number }

/**
 * Reliability diagram: accuracy per confidence bin (sageLight bars) against the diagonal (1.5 px dashed inkMuted).
 * Bins are the 15 equal-width bins of the ECE (TDD 12.2); empty bins draw no bar.
 */
export function ReliabilityChart({ bins, nBins = 15, height = 240 }: { bins: CalBin[]; nBins?: number; height?: number }) {
  const rows = Array.from({ length: nBins }, (_, i) => {
    const lo = i / nBins
    const hi = (i + 1) / nBins
    const inBin = bins.filter((b) => b.conf >= lo && (b.conf < hi || (i === nBins - 1 && b.conf <= 1)))
    const n = inBin.reduce((s, b) => s + b.n, 0)
    const acc = n ? inBin.reduce((s, b) => s + b.acc * b.n, 0) / n : null
    const conf = n ? inBin.reduce((s, b) => s + b.conf * b.n, 0) / n : null
    return { key: `${Math.round(lo * 100)}–${Math.round(hi * 100)}%`, mid: ((lo + hi) / 2) * 100, acc: acc == null ? null : acc * 100, conf, n }
  })
  return (
    <div className="chart" role="img" aria-label="Reliability diagram: accuracy against confidence">
      <ComposedChart responsive style={{ width: '100%', height }} data={rows} margin={{ top: 8, right: 8, bottom: 18, left: 0 }} barCategoryGap={1}>
        <CartesianGrid {...gridProps} vertical={false} />
        <XAxis dataKey="key" {...axisProps} interval={2} label={{ value: 'Confidence (top-1 probability)', position: 'insideBottom', offset: -12, fill: color.inkMuted, fontSize: 13 }} />
        <YAxis {...axisProps} domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tickFormatter={(v: number) => `${v}%`} width={48} />
        <Tooltip {...tooltipProps} content={({ active, payload }) => {
          const r = active ? (payload?.[0]?.payload as (typeof rows)[number] | undefined) : undefined
          if (!r) return null
          return <TipBox title={`Confidence ${r.key}`} rows={r.n === 0 ? ['No test images in this bin'] : [
            `Accuracy ${formatFraction((r.acc ?? 0) / 100, 1)}`, `Mean confidence ${formatFraction(r.conf ?? 0, 1)}`, `${formatNumber(r.n)} images`,
          ]} />
        }} />
        <Bar dataKey="acc" name="Accuracy" fill={color.sageLight} isAnimationActive={false} />
        <Line dataKey="mid" name="Perfect calibration" stroke={color.inkMuted} strokeWidth={1.5} strokeDasharray="5 4" dot={false} activeDot={false} isAnimationActive={false} />
      </ComposedChart>
      <div className="legend chart-legend">
        <Swatch fill={color.sageLight} label="Accuracy in the bin" />
        <Swatch fill={color.inkMuted} dashed label="Perfect calibration" />
      </div>
    </div>
  )
}

// ---------- per-class F1 ----------

export interface F1Row { class_id: string; name: string; f1: number; precision: number; recall: number; support: number; evidence?: Evidence }

export function F1Bars({ rows, target }: { rows: F1Row[]; target: number }) {
  const data = rows.map((r) => ({ ...r, pct: r.f1 * 100 }))
  return (
    <div className="chart" role="img" aria-label="F1 per class">
      <BarChart responsive layout="vertical" data={data} margin={{ top: 0, right: 48, bottom: 0, left: 0 }}
        style={{ width: '100%', height: Math.max(120, data.length * 30 + 34) }}>
        <CartesianGrid {...gridProps} horizontal={false} />
        <XAxis type="number" domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tickFormatter={(v: number) => `${v}%`} {...axisProps} />
        <YAxis type="category" dataKey="name" {...axisProps} width={200} interval={0} />
        <Tooltip {...tooltipProps} content={({ active, payload }) => {
          const r = active ? (payload?.[0]?.payload as (typeof data)[number] | undefined) : undefined
          if (!r) return null
          return <TipBox title={r.name} rows={[
            `F1 ${formatFraction(r.f1, 1)}`, `Precision ${formatFraction(r.precision, 1)} · recall ${formatFraction(r.recall, 1)}`,
            `${formatNumber(r.support)} test images`, r.evidence ? `${r.evidence[0].toUpperCase()}${r.evidence.slice(1)} evidence` : '',
          ]} />
        }} />
        <Bar dataKey="pct" name="F1" isAnimationActive={false} maxBarSize={20}
          label={{ position: 'right', fill: color.inkMuted, fontSize: 12, formatter: (v: unknown) => `${Number(v).toFixed(1)}` }}
          shape={(p: BarShapeProps) => {
            const ev = (p.payload as F1Row).evidence
            return <Rectangle {...p} fill={ev ? EVIDENCE_FILL[ev] : color.sage} />
          }} />
        <ReferenceLine x={target * 100} stroke={color.accentDeep} strokeWidth={1.5} strokeDasharray="5 4" ifOverflow="extendDomain" />
      </BarChart>
      <div className="legend chart-legend">
        <Swatch fill={EVIDENCE_FILL.strong} label="Strong evidence" />
        <Swatch fill={EVIDENCE_FILL.moderate} label="Moderate evidence" />
        <Swatch fill={EVIDENCE_FILL.limited} label="Limited evidence" />
        <Swatch fill={color.accentDeep} dashed label={`Target macro F1 ${formatFraction(target)}`} />
      </div>
    </div>
  )
}

// ---------- confusion matrix ----------

/** Confusion matrix (rows = true class, columns = predicted), cells row-normalised in 5 steps. */
export function ConfusionMatrix({ names, matrix }: { names: string[]; matrix: number[][] }) {
  return (
    <div className="table-wrap">
      <table className="confusion">
        <caption className="visually-hidden">Confusion matrix: rows are the true class, columns the predicted class</caption>
        <thead>
          <tr>
            <th scope="col" className="cm-corner">True ↓ · predicted →</th>
            {names.map((n, j) => <th key={j} scope="col" title={n} className="cm-col">{j + 1}</th>)}
            <th scope="col" className="cm-col">n</th>
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => {
            const max = Math.max(0, ...row)
            const total = row.reduce((a, b) => a + b, 0)
            return (
              <tr key={i}>
                <th scope="row" className="cm-row"><span className="cm-idx">{i + 1}</span>{names[i]}</th>
                {row.map((v, j) => {
                  const step = confusionStep(v, max)
                  return (
                    <td key={j} className={i === j ? 'cm-diag' : undefined}
                      style={{ background: CONFUSION_STEPS[step], color: confusionInk(step) }}
                      title={`${names[i]} predicted as ${names[j]}: ${v} of ${total}`}>
                      {v === 0 ? '' : formatNumber(v)}
                    </td>
                  )
                })}
                <td className="cm-n">{formatNumber(total)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
