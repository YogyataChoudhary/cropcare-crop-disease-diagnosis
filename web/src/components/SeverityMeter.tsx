import { bandOrder } from '@shared/tokens'
import type { Band } from '@shared/types'
import { BAND_LABEL } from '../lib/labels'

// Segment ranges (Design System 6 SeverityMeter): healthy 0, mild 1-10, moderate 11-25, severe 26-50, critical 51-100.
const RANGE: Record<Band, [number, number]> = {
  healthy: [0, 0], mild: [1, 10], moderate: [11, 25], severe: [26, 50], critical: [51, 100],
}

/** Five band segments in an accentDeepest gutter with an ink marker placed linearly within the band's range. */
export function SeverityMeter({ pct, band }: { pct: number; band: Band }) {
  const i = bandOrder.indexOf(band)
  const [lo, hi] = RANGE[band]
  const within = hi === lo ? 0.5 : Math.min(1, Math.max(0, (pct - lo) / (hi - lo)))
  const left = ((i + within) / bandOrder.length) * 100
  return (
    <div>
      <div className="meter-wrap" role="img" aria-label={`${pct}% of leaf area affected, ${BAND_LABEL[band]}`}>
        <div className="meter-marker" style={{ left: `${left}%` }} />
        <div className="meter">
          {bandOrder.map((b) => <div key={b} style={{ background: `var(--band-${b}-fill)` }} />)}
        </div>
      </div>
      <div className="meter-scale" aria-hidden>
        {bandOrder.map((b) => <span key={b}>{BAND_LABEL[b]}</span>)}
      </div>
    </div>
  )
}
