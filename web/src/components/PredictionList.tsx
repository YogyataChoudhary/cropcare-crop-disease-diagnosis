import { formatFraction } from '@shared/format'
import type { Prediction } from '@shared/types'

/** Top-3 (Design System 6 PredictionList): name, probability bar (accent on surfacePressed), % at right. */
export function PredictionList({ top }: { top: Prediction[] }) {
  if (top.length === 0) return <p className="meta">No predictions: the photo did not reach the classifier.</p>
  return (
    <ol className="preds" aria-label="Model top 3">
      {top.map((p) => (
        <li key={p.class_id} className="pred-row">
          <span className="pred-name">{p.name}</span>
          <span className="pred-pct">{formatFraction(p.prob)}</span>
          <div className="pred-bar" aria-hidden><div style={{ width: `${Math.max(0, Math.min(1, p.prob)) * 100}%` }} /></div>
        </li>
      ))}
    </ol>
  )
}
