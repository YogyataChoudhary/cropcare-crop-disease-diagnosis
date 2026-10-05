// Chart and map styling values (Design System 8.1, 8.2) shared by Trends (W4), Map (W3) and the Model report
// (W8). Colours come from shared/tokens.ts: SVG attributes and Leaflet path options need values, not CSS variables.
import { band as bandTokens, color, line, neutral } from '@shared/tokens'
import type { Evidence, MapPoint } from '@shared/types'

/** Axis props (Design System 8.1): 1 px lineTableHeader axis line, meta tick labels in inkMuted, no tick marks. */
export const axisProps = {
  stroke: line.tableHeader,
  tick: { fill: color.inkMuted, fontSize: 13 },
  tickLine: false,
  axisLine: { stroke: line.tableHeader, strokeWidth: 1 },
} as const

/** Gridlines on the value axis only, lineTableRow. */
export const gridProps = { stroke: line.tableRow, strokeDasharray: undefined } as const

/** Tooltip box (Design System 8.1): ink fill, ground text, radius 12, padding 10. */
export const tooltipProps = {
  contentStyle: { background: color.ink, border: 0, borderRadius: 12, padding: 10, color: color.ground, fontSize: 14 },
  labelStyle: { color: color.ground, fontWeight: 600, marginBottom: 4 },
  itemStyle: { color: color.ground, padding: 0 },
  cursor: { fill: color.ground, fillOpacity: 0.7 },
  isAnimationActive: false,
} as const

/** Confusion-matrix cell ramp (Design System 8.1): ground (0) to accentDeep (row max) in 5 steps. */
export const CONFUSION_STEPS = [color.ground, color.accentPale, color.accentMid, color.accent, color.accentDeep] as const

/** Text on a confusion step: ink on the first four, ground on accentDeep. */
export const confusionInk = (step: number) => (step >= 4 ? color.ground : color.ink)

/** Step 0..4 for value/rowMax; 0 only for an exact zero. */
export function confusionStep(value: number, rowMax: number): number {
  if (value <= 0 || rowMax <= 0) return 0
  const f = value / rowMax
  return f > 0.75 ? 4 : f > 0.5 ? 3 : f > 0.25 ? 2 : 1
}

/** Map unknown-rate steps (Design System 8.2), lower edge inclusive. */
export const UNKNOWN_STEPS: { min: number; max: number; fill: string; label: string }[] = [
  { min: 0, max: 0.05, fill: color.sagePale, label: '0 to 5%' },
  { min: 0.05, max: 0.1, fill: color.accentPale, label: '5 to 10%' },
  { min: 0.1, max: 0.2, fill: color.accentMid, label: '10 to 20%' },
  { min: 0.2, max: 0.4, fill: color.accent, label: '20 to 40%' },
  { min: 0.4, max: 1.0001, fill: color.accentDeep, label: '40 to 100%' },
]

export function unknownStep(rate: number) {
  return UNKNOWN_STEPS.find((s) => rate >= s.min && rate < s.max) ?? UNKNOWN_STEPS[UNKNOWN_STEPS.length - 1]
}

/** Per-class F1 bar fill by evidence level (Design System 8.1). */
export const EVIDENCE_FILL: Record<Evidence, string> = { strong: color.sageDark, moderate: color.sage, limited: color.sageLight }

// ---------- map (Design System 8.2) ----------

export type MapColouring = 'band' | 'unknown'

export const circleRadius = (count: number) => Math.min(30, 6 + 4 * Math.sqrt(count))

export function circleFill(p: MapPoint, colouring: MapColouring): string {
  if (colouring === 'unknown') return unknownStep(p.unknown_rate).fill
  return p.worst_band ? bandTokens[p.worst_band].fill : neutral.fill
}
