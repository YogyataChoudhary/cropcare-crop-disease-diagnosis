import type { ReactNode } from 'react'
import { AlertTriangle, Inbox, Info } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { errorMessage } from '../api'

/** Centred 48 px icon, title, text, optional action (Design System 6). */
export function EmptyState({ icon: Icon = Inbox, title, text, action }: { icon?: LucideIcon; title: string; text?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty" role="status">
      <Icon size={48} strokeWidth={1.9} aria-hidden />
      <div className="empty-title">{title}</div>
      {text && <p className="empty-text">{text}</p>}
      {action}
    </div>
  )
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return <div className="loading" role="status"><span className="spinner" aria-hidden />{label}…</div>
}

export function Banner({ tone = 'notice', icon, children }: { tone?: 'info' | 'notice' | 'error'; icon?: ReactNode; children: ReactNode }) {
  const fallback = tone === 'error' ? <AlertTriangle size={20} aria-hidden /> : <Info size={20} aria-hidden />
  return <div className={`banner banner-${tone}`} role={tone === 'error' ? 'alert' : 'note'}>{icon ?? fallback}<div>{children}</div></div>
}

/** API error with a retry button. */
export function ErrorNotice({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <Banner tone="error">
      {errorMessage(error)}{' '}
      {onRetry && <button type="button" className="btn btn-text" onClick={onRetry}>Try again</button>}
    </Banner>
  )
}
