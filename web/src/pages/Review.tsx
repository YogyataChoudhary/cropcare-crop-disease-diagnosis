import { useState } from 'react'
import { CheckCircle2, Download, ExternalLink } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { formatNumber } from '@shared/format'
import type { DiagnosisResult, ReviewQueueItem } from '@shared/types'
import { api, errorMessage, saveBlob } from '../api'
import { Button } from '../components/Button'
import { Chip, SampleChip, StatusChip } from '../components/Chip'
import { Banner, EmptyState, ErrorNotice, Loading } from '../components/EmptyState'
import { AuthImage, ImageViewer } from '../components/ImageView'
import type { ImageLayer } from '../components/ImageView'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PredictionList } from '../components/PredictionList'
import { ReviewForm } from '../components/ReviewPanel'
import { cropOrgan, formatDateTime, QUEUE_REASON_LABEL, REASON_LABEL, VERDICT_LABEL } from '../lib/labels'
import { useApi } from '../lib/useApi'

const QUEUE_PAGE = 100

/**
 * W5 Review queue (FR-W40, FR-W41): Data Model 3.2 queue, oldest first. The selected item is in the URL (?id=);
 * after a review is saved the next item opens. Export CSV downloads all reviews with the bearer token.
 */
export default function Review() {
  const [sp, setSp] = useSearchParams()
  const { data, error, loading, reload } = useApi('review-queue', (s) => api.reviewQueue(1, QUEUE_PAGE, s))
  const [last, setLast] = useState<{ result: DiagnosisResult; nextId: string | null } | null>(null)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)
  const [conflict, setConflict] = useState(false)

  const items = data?.items ?? []
  const wanted = sp.get('id')
  const index = Math.max(0, items.findIndex((i) => i.id === wanted))
  const current: ReviewQueueItem | undefined = items[index]

  const select = (id: string | null) => {
    setSp((prev) => {
      const next = new URLSearchParams(prev)
      if (id) next.set('id', id)
      else next.delete('id')
      return next
    }, { replace: true })
  }

  const onSaved = (result: DiagnosisResult) => {
    const rest = items.filter((i) => i.id !== result.id)
    const nextItem = rest[Math.min(index, rest.length - 1)] ?? null   // the item that followed, or the new last
    setLast({ result, nextId: nextItem?.id ?? null })
    setConflict(false)
    select(nextItem?.id ?? null)
    reload()
  }

  const exportCsv = async () => {
    setExporting(true)
    setExportError(null)
    try {
      saveBlob(await api.reviewsCsv(), `cropcare_reviews_${new Date().toISOString().slice(0, 10)}.csv`)
    } catch (e) {
      setExportError(errorMessage(e))
    } finally {
      setExporting(false)
    }
  }

  const total = data?.total ?? 0
  return (
    <>
      <PageHeader title="Review queue"
        subtitle={data ? `${formatNumber(total)} waiting · referred by farmers, not known, or not sure; oldest first` : undefined}
        actions={
          <Button variant="outline" icon={<Download size={18} aria-hidden />} loading={exporting} onClick={() => void exportCsv()}>
            Export CSV
          </Button>
        } />
      {exportError && <div style={{ marginBottom: 16 }}><Banner tone="error">Export failed: {exportError}</Banner></div>}
      {last && (
        <div style={{ marginBottom: 16 }}>
          <Banner tone="info" icon={<CheckCircle2 size={20} aria-hidden />}>
            Saved: {VERDICT_LABEL[last.result.review?.verdict ?? 'confirmed']}
            {last.result.review?.label_name ? ` as ${last.result.review.label_name}` : ''}
            {' '}({cropOrgan(last.result.crop, last.result.organ)}, {last.result.region.district}).{' '}
            <Link to={`/diagnoses/${last.result.id}`} state={{ from: '/review' }}>Open it</Link>
          </Banner>
        </div>
      )}
      {conflict && (
        <div style={{ marginBottom: 16 }}>
          <Banner>Another officer had already reviewed that diagnosis, so it has left the queue.</Banner>
        </div>
      )}
      {error != null && <ErrorNotice error={error} onRetry={reload} />}
      {!data && loading && <Loading />}
      {data && items.length === 0 && (
        <Panel>
          <EmptyState icon={CheckCircle2} title="Queue is empty"
            text="Every referred, unknown and not-sure diagnosis has a review. New ones appear here as farmers send them." />
        </Panel>
      )}
      {data && current && (
        <div className="review-layout">
          <nav aria-label="Queue">
            <div className="queue-list">
              {items.map((it) => (
                <button key={it.id} type="button" className={`queue-item${it.id === current.id ? ' selected' : ''}`}
                  aria-current={it.id === current.id ? 'true' : undefined} aria-pressed={it.id === current.id}
                  aria-label={`${QUEUE_REASON_LABEL[it.queue_reason]}, ${cropOrgan(it.crop, it.organ)}, ${it.region.district}, ${formatDateTime(it.created_at)}`}
                  onClick={() => select(it.id)}>
                  <AuthImage path={it.thumb_url} alt="" />
                  <span>
                    <span className="cell-main" style={{ display: 'block' }}>{QUEUE_REASON_LABEL[it.queue_reason]}</span>
                    <span className="cell-sub" style={{ display: 'block' }}>{cropOrgan(it.crop, it.organ)} · {it.region.district}</span>
                    <span className="cell-sub" style={{ display: 'block' }}>{formatDateTime(it.created_at)}</span>
                  </span>
                </button>
              ))}
            </div>
            {total > items.length && <p className="meta">Showing the oldest {formatNumber(items.length)} of {formatNumber(total)}.</p>}
          </nav>
          <ReviewCard key={current.id} item={current} position={index + 1} total={total}
            onSaved={onSaved} onConflict={() => { setLast(null); setConflict(true); reload() }} />
        </div>
      )}
    </>
  )
}

/** ReviewCard (Design System 7): photo and heatmap side by side, metadata, top-3, actions. */
function ReviewCard({ item, position, total, onSaved, onConflict }: {
  item: ReviewQueueItem; position: number; total: number
  onSaved: (r: DiagnosisResult) => void; onConflict: () => void
}) {
  const [viewer, setViewer] = useState<ImageLayer | null>(null)
  const sources = { photo: item.image_url, heatmap: item.cam_url }
  return (
    <Panel title={`Item ${position} of ${formatNumber(total)}`}
      action={<Link className="btn btn-text" to={`/diagnoses/${item.id}`} state={{ from: `/review?id=${item.id}` }}>
        Full detail <ExternalLink size={14} aria-hidden /></Link>}>
      <div className="stack" style={{ gap: 18 }}>
        <div className="review-images">
          <figure className="review-image" style={{ margin: 0 }}>
            <button type="button" onClick={() => setViewer('photo')} aria-label="Open photo full screen">
              <AuthImage path={item.image_url} alt="Farmer's photo" />
            </button>
            <figcaption className="meta">Photo</figcaption>
          </figure>
          <figure className="review-image" style={{ margin: 0 }}>
            {item.cam_url ? (
              <button type="button" onClick={() => setViewer('heatmap')} aria-label="Open heatmap full screen">
                <AuthImage path={item.cam_url} alt="Heatmap: where the model looked" />
              </button>
            ) : <div className="imageview-missing">No heatmap for this result</div>}
            <figcaption className="meta">Heatmap (where the model looked)</figcaption>
          </figure>
        </div>
        <dl className="dl">
          <dt>Why in the queue</dt>
          <dd><span className="chips"><Chip tone="ink">{QUEUE_REASON_LABEL[item.queue_reason]}</Chip>
            {item.referred && item.queue_reason !== 'referred' && <Chip tone="neutral">Also referred</Chip>}</span></dd>
          <dt>Status</dt>
          <dd><span className="chips"><StatusChip status={item.status} />
            {item.status === 'uncertain' && <span className="cell-sub">{REASON_LABEL.low_confidence}</span>}
            {item.status === 'unknown' && <span className="cell-sub">{REASON_LABEL.out_of_distribution}</span>}</span></dd>
          <dt>Crop / part</dt><dd>{cropOrgan(item.crop, item.organ)}</dd>
          <dt>District</dt><dd>{item.region.district}, {item.region.state}</dd>
          <dt>Date</dt><dd>{formatDateTime(item.created_at)}</dd>
          <dt>Farmer</dt><dd><span className="chips"><span className="indic">{item.farmer}</span>{item.seeded && <SampleChip />}</span></dd>
        </dl>
        <div>
          <h3 className="panel-title" style={{ fontSize: 18, marginBottom: 10 }}>Model top 3</h3>
          <PredictionList top={item.top} />
        </div>
        <hr className="divider" style={{ margin: 0 }} />
        <ReviewForm item={item} onSaved={onSaved} onAlreadyReviewed={onConflict} />
      </div>
      {viewer && <ImageViewer sources={sources} layer={viewer} onLayer={setViewer} onClose={() => setViewer(null)} alt="Farmer's photo" />}
    </Panel>
  )
}
