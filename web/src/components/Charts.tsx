// Chart building blocks shared by Trends (W4), Map (W3) and the Model report (W8): tooltip box, segmented
// control and legend swatch. Styling values live in chartTheme.ts.
import type { ReactNode } from 'react'
import { color } from '@shared/tokens'

/** Custom tooltip body with the Design System box, for charts whose rows need their own wording. */
export function TipBox({ title, rows }: { title?: ReactNode; rows: ReactNode[] }) {
  return (
    <div className="chart-tip">
      {title && <div className="chart-tip-title">{title}</div>}
      {rows.map((r, i) => <div key={i}>{r}</div>)}
    </div>
  )
}

export interface SegOption<T extends string> { value: T; label: ReactNode; disabled?: boolean; title?: string }

/** Segmented control (the .segmented style used by ImageView): one pressed button. */
export function Segmented<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: SegOption<T>[]; onChange: (v: T) => void
}) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={value === o.value} disabled={o.disabled} title={o.title}
          onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

/** Small swatch with a text label, for chart legends that are not bands. */
export function Swatch({ fill, label, dashed, plate }: { fill: string; label: ReactNode; dashed?: boolean; plate?: boolean }) {
  return (
    <span className="swatch">
      {dashed
        ? <svg width="22" height="10" aria-hidden><line x1="0" y1="5" x2="22" y2="5" stroke={fill} strokeWidth="2" strokeDasharray="4 3" /></svg>
        : <span className="swatch-box" style={{ background: fill, border: plate ? `2px solid ${color.accentDeepest}` : undefined }} aria-hidden />}
      {label}
    </span>
  )
}
