import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { fileUrl } from '../api'

export type ImageLayer = 'photo' | 'lesion' | 'heatmap'
const LAYER_LABEL: Record<ImageLayer, string> = { photo: 'Photo', lesion: 'Lesions', heatmap: 'Heatmap' }
const LAYERS: ImageLayer[] = ['photo', 'lesion', 'heatmap']

export interface ImageSources {
  photo: string | null          // API paths (/files/…); the token is appended here
  lesion?: string | null
  heatmap?: string | null
}

/** <img> for a /files path with the ?t= token (TDD 7.3). */
export function AuthImage({ path, alt, className }: { path: string | null | undefined; alt: string; className?: string }) {
  const src = fileUrl(path)
  if (!src) return <div className={`imageview-missing ${className ?? ''}`}>No image</div>
  return <img src={src} alt={alt} className={className} loading="lazy" />
}

function Segmented({ value, onChange, sources }: { value: ImageLayer; onChange: (l: ImageLayer) => void; sources: ImageSources }) {
  return (
    <div className="segmented" role="group" aria-label="Image layer">
      {LAYERS.map((l) => (
        <button key={l} type="button" aria-pressed={value === l} disabled={!sources[l]}
          title={!sources[l] ? `No ${LAYER_LABEL[l].toLowerCase()} image for this result` : undefined}
          onClick={() => onChange(l)}>
          {LAYER_LABEL[l]}
        </button>
      ))}
    </div>
  )
}

/** Full-screen viewer on cameraDark with the same layer toggle; Esc or Close returns. */
export function ImageViewer({ sources, layer, onLayer, onClose, alt }: {
  sources: ImageSources; layer: ImageLayer; onLayer: (l: ImageLayer) => void; onClose: () => void; alt: string
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  const src = fileUrl(sources[layer] ?? sources.photo)
  return (
    <div className="viewer" role="dialog" aria-modal="true" aria-label={`${alt}: ${LAYER_LABEL[layer]}`}>
      <div className="viewer-bar">
        <Segmented value={layer} onChange={onLayer} sources={sources} />
        <button type="button" className="viewer-close" onClick={onClose} autoFocus>
          <X size={20} aria-hidden />Close
        </button>
      </div>
      <div className="viewer-body" onClick={onClose}>
        {src ? <img src={src} alt={`${alt}: ${LAYER_LABEL[layer]}`} onClick={(e) => e.stopPropagation()} /> : null}
      </div>
    </div>
  )
}

/**
 * ImageView / ImageCompare (Design System 6, 7): photo with a Photo | Lesions | Heatmap toggle. Overlays are
 * rendered server-side (DS 8.3). Clicking the image opens the full-screen viewer.
 */
export function ImageView({ sources, alt, initial = 'photo' }: { sources: ImageSources; alt: string; initial?: ImageLayer }) {
  const [layer, setLayer] = useState<ImageLayer>(sources[initial] ? initial : 'photo')
  const [open, setOpen] = useState(false)
  const path = sources[layer] ?? sources.photo
  return (
    <div className="imageview">
      <button type="button" className="imageview-frame" onClick={() => setOpen(true)} aria-label={`Open ${alt} full screen`}>
        <AuthImage path={path} alt={`${alt}: ${LAYER_LABEL[layer]}`} />
      </button>
      <Segmented value={layer} onChange={setLayer} sources={sources} />
      {open && <ImageViewer sources={sources} layer={layer} onLayer={setLayer} onClose={() => setOpen(false)} alt={alt} />}
    </div>
  )
}
