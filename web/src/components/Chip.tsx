import type { ReactNode } from 'react'
import { AlertTriangle, CameraOff, Check, CircleDashed, HelpCircle, ImageOff } from 'lucide-react'
import type { Band, Status } from '@shared/types'
import { BAND_LABEL, BAND_RANGE, STATUS_LABEL } from '../lib/labels'

type Tone = 'neutral' | 'surface' | 'ground' | 'ink' | 'sage'

export function Chip({ tone = 'neutral', icon, children, title }: { tone?: Tone; icon?: ReactNode; children: ReactNode; title?: string }) {
  return <span className={`chip chip-${tone}`} title={title}>{icon}{children}</span>
}

/** Band chip: fixed band pair (Design System 2.5), always with its text label. */
export function BandChip({ band, pct, range }: { band: Band; pct?: number | null; range?: boolean }) {
  return (
    <span className={`chip chip-band-${band}`}>
      {BAND_LABEL[band]}
      {pct != null && <span className="legend-range">{pct}%</span>}
      {range && <span className="legend-range">{BAND_RANGE[band]}</span>}
    </span>
  )
}

const STATUS_ICON: Record<Exclude<Status, 'ok'>, typeof HelpCircle> = {
  uncertain: HelpCircle, unknown: CircleDashed, not_plant: ImageOff, bad_quality: CameraOff, error: AlertTriangle,
}

/** Status chip (Design System 2.6): neutral fills, never band colours. `ok` shows "Named". */
export function StatusChip({ status }: { status: Status }) {
  if (status === 'ok') return <Chip tone="ground" icon={<Check size={14} strokeWidth={1.9} aria-hidden />}>{STATUS_LABEL.ok}</Chip>
  const Icon = STATUS_ICON[status]
  const tone: Tone = status === 'uncertain' || status === 'unknown' ? 'neutral' : 'surface'
  return <Chip tone={tone} icon={<Icon size={14} strokeWidth={1.9} aria-hidden />}>{STATUS_LABEL[status]}</Chip>
}

/** One chip for a result: band chip when ok with a band, otherwise the status chip. */
export function ResultChip({ status, band, pct }: { status: Status; band: Band | null; pct?: number | null }) {
  if (status === 'ok' && band) return <BandChip band={band} pct={pct} />
  return <StatusChip status={status} />
}

/** Seeded sample rows (Data Model 9.3). */
export function SampleChip() {
  return <Chip tone="surface" title="Seeded sample data">sample</Chip>
}
