import { bandOrder } from '@shared/tokens'
import type { Status } from '@shared/types'
import { BandChip, StatusChip } from './Chip'

const NEUTRAL: Status[] = ['uncertain', 'unknown', 'not_plant', 'bad_quality', 'error']

/** Legend (Design System 7): band chips in order with ranges; neutral statuses after a divider. */
export function Legend({ statuses = NEUTRAL }: { statuses?: Status[] }) {
  return (
    <div className="legend" aria-label="Legend">
      {bandOrder.map((b) => <BandChip key={b} band={b} range />)}
      {statuses.length > 0 && <span className="legend-divider" aria-hidden />}
      {statuses.map((s) => <StatusChip key={s} status={s} />)}
    </div>
  )
}
