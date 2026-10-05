// English labels for the portal (portal language is English, FRD §1 item 5). Status labels follow
// Design System 2.6; band ranges Data Model 4.3; reasons Data Model 4.4; verdicts Data Model 9.4.
import type { Band, Crop, Lang, Organ, QueueReason, Review, Status } from '@shared/types'

export const CROP_LABEL: Record<Crop, string> = { tomato: 'Tomato', potato: 'Potato', maize: 'Maize' }
export const ORGAN_LABEL: Record<Organ, string> = { leaf: 'Leaf', tuber: 'Tuber' }
export const LANG_LABEL: Record<Lang, string> = { en: 'English', hi: 'Hindi', kn: 'Kannada', ta: 'Tamil' }

export const STATUS_LABEL: Record<Status, string> = {
  ok: 'Named',
  uncertain: 'Not sure',
  unknown: 'Not known',
  not_plant: 'Not a plant',
  bad_quality: 'Retake photo',
  error: 'Server problem',
}

export const BAND_LABEL: Record<Band, string> = {
  healthy: 'Healthy', mild: 'Mild', moderate: 'Moderate', severe: 'Severe', critical: 'Critical',
}
export const BAND_RANGE: Record<Band, string> = {
  healthy: '0%', mild: '1 to 10%', moderate: '11 to 25%', severe: '26 to 50%', critical: '51 to 100%',
}

export const REASON_LABEL: Record<string, string> = {
  low_confidence: 'Top-1 below the confidence threshold',
  out_of_distribution: 'Unknown score above the threshold',
  not_plant: 'Plant gate rejected the photo',
  blurry: 'Photo is blurry',
  too_dark: 'Photo is too dark',
  too_bright: 'Photo is too bright',
  no_subject: 'No leaf found in the photo',
  internal: 'Pipeline error',
}

export const QUEUE_REASON_LABEL: Record<QueueReason, string> = {
  referred: 'Referred by farmer',
  unknown: 'Unknown to the model',
  uncertain: 'Model not sure',
}

export const VERDICT_LABEL: Record<Review['verdict'], string> = {
  confirmed: 'Confirmed',
  corrected: 'Corrected',
  new_condition: 'New condition',
  unusable: 'Unusable photo',
}

export const cropOrgan = (crop: Crop, organ: Organ) => `${CROP_LABEL[crop]} · ${ORGAN_LABEL[organ].toLowerCase()}`

const dateFmt = new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
const dateTimeFmt = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false,
})

/** ISO UTC timestamp -> local "05 Oct 2026". */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : dateFmt.format(d)
}

/** ISO UTC timestamp -> local "05 Oct 2026, 14:20". */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : dateTimeFmt.format(d)
}

/** "YYYY-MM-DD" local day -> "05 Oct 2026" without timezone shifts. */
export function formatDay(day: string): string {
  const [y, m, d] = day.split('-').map(Number)
  return dateFmt.format(new Date(y, m - 1, d))
}
