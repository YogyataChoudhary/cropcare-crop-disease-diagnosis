import { useState } from 'react'
import { Check, ClipboardCheck } from 'lucide-react'
import type { Crop, DiagnosisResult, Organ, Prediction, Review, Status } from '@shared/types'
import { api, ApiFailure, errorMessage } from '../api'
import type { ReviewBody } from '../api'
import { formatDateTime, VERDICT_LABEL } from '../lib/labels'
import { useTaxonomy } from '../lib/taxonomy'
import { Button } from './Button'
import { Chip } from './Chip'
import { Banner } from './EmptyState'
import { PillSelect } from './PillSelect'

export interface Reviewable {
  id: string
  status: Status
  crop: Crop
  organ: Organ
  top: Prediction[]
}

// Data Model 9.4
const canConfirm = (s: Status) => s === 'ok' || s === 'uncertain'
const canLabel = (s: Status) => s !== 'bad_quality' && s !== 'error'
const NOTE_MAX = 500

/**
 * Review actions (FR-W40, Design System 7 ReviewCard action row): Confirm (primary), Correct to class
 * (Select + secondary, same head only), New condition (outline, opens a note field), Unusable (text).
 * Rules follow Data Model 9.4; a second review (409) is reported and handed to onAlreadyReviewed.
 */
export function ReviewForm({ item, onSaved, onAlreadyReviewed }: {
  item: Reviewable
  onSaved: (result: DiagnosisResult) => void
  onAlreadyReviewed?: () => void
}) {
  const { headClasses } = useTaxonomy()
  const [label, setLabel] = useState('')
  const [noteOpen, setNoteOpen] = useState(false)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState<ReviewBody['verdict'] | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [conflict, setConflict] = useState(false)

  const top1 = item.top[0]
  const confirmable = canConfirm(item.status) && !!top1
  // For ok/uncertain the top-1 is what Confirm is for, so Correct offers the other classes of the head.
  const options = headClasses(item.crop, item.organ)
    .filter((c) => !(confirmable && c.id === top1?.class_id))
    .map((c) => ({ value: c.id, label: c.name }))

  const save = async (body: ReviewBody) => {
    setBusy(body.verdict)
    setError(null)
    try {
      const res = await api.review(item.id, body)
      onSaved(res)
    } catch (e) {
      if (e instanceof ApiFailure && e.code === 'already_reviewed') {
        setConflict(true)
        onAlreadyReviewed?.()
      } else {
        setError(e)
      }
    } finally {
      setBusy(null)
    }
  }

  if (conflict) {
    return <Banner>Another officer has already reviewed this diagnosis. Its review is shown once the page reloads.</Banner>
  }

  const noteTrim = note.trim()
  return (
    <div className="review-actions">
      <div className="action-row">
        <Button icon={<Check size={18} aria-hidden />} disabled={!confirmable || busy !== null}
          loading={busy === 'confirmed'} onClick={() => void save({ verdict: 'confirmed' })}
          title={confirmable ? 'The model\'s top-1 is right' : 'Confirm is only for named and not-sure results'}>
          {confirmable ? `Confirm: ${top1.name}` : 'Confirm'}
        </Button>
        {!confirmable && (
          <span className="meta">
            {canLabel(item.status) ? 'Confirm is only for named and not-sure results.' : 'Only "Unusable photo" applies to this result.'}
          </span>
        )}
      </div>
      {canLabel(item.status) && (
        <div className="action-row">
          <PillSelect label="Correct to class" value={label} placeholder="Correct to class…" options={options}
            onChange={setLabel} disabled={busy !== null} />
          <Button variant="secondary" disabled={!label || busy !== null} loading={busy === 'corrected'}
            onClick={() => void save({ verdict: 'corrected', label_class_id: label })}>Correct</Button>
          <Button variant="outline" aria-expanded={noteOpen} disabled={busy !== null}
            onClick={() => setNoteOpen((o) => !o)}>New condition</Button>
        </div>
      )}
      {canLabel(item.status) && noteOpen && (
        <div className="field">
          <label className="field-label" htmlFor={`note-${item.id}`}>
            What is it? Describe the condition (required, up to {NOTE_MAX} characters)
          </label>
          <textarea id={`note-${item.id}`} className="textarea" value={note} maxLength={NOTE_MAX}
            onChange={(e) => setNote(e.target.value)} placeholder="e.g. Powdery mildew: white powder on the upper leaf surface" />
          <div className="action-row">
            <Button variant="secondary" disabled={!noteTrim || busy !== null} loading={busy === 'new_condition'}
              onClick={() => void save({ verdict: 'new_condition', note: noteTrim })}>Save new condition</Button>
            <span className="meta">{note.length} / {NOTE_MAX}</span>
          </div>
        </div>
      )}
      <div className="action-row">
        <button type="button" className="btn btn-text" disabled={busy !== null}
          onClick={() => void save({ verdict: 'unusable' })}>
          {busy === 'unusable' ? 'Saving…' : 'Unusable photo'}
        </button>
      </div>
      {error != null && <Banner tone="error">{errorMessage(error)}</Banner>}
    </div>
  )
}

/** A saved review (farmer sees "Expert confirmed" or "Expert says: <label>", FR-A71). */
export function ReviewSummary({ review }: { review: Review }) {
  return (
    <div className="review-done">
      <div className="chips">
        <Chip tone="sage" icon={<ClipboardCheck size={14} aria-hidden />}>{VERDICT_LABEL[review.verdict]}</Chip>
        {review.label_name && <span className="cell-main">{review.label_name}</span>}
      </div>
      {review.note && <p style={{ margin: 0 }} className="indic">{review.note}</p>}
      <span className="meta">By {review.reviewer} · {formatDateTime(review.created_at)}</span>
    </div>
  )
}
