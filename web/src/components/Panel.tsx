import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

interface PanelProps {
  title?: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
  id?: string
}

/** Panel (Design System 7): surface, radius 28, padding 24, title panelTitle, optional action at right. */
export function Panel({ title, action, children, className, id }: PanelProps) {
  return (
    <section className={`panel on-surface ${className ?? ''}`} id={id} aria-label={typeof title === 'string' ? title : undefined}>
      {(title || action) && (
        <div className="panel-head">
          {title ? <h2 className="panel-title">{title}</h2> : <span />}
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

interface KpiProps {
  label: string
  value: ReactNode
  note?: ReactNode
  to?: string                       // makes the tile a link
}

/** KPI tile: label columnHeader, figure kpi, note meta. */
export function KpiTile({ label, value, note, to }: KpiProps) {
  const body = (
    <>
      <div className="kpi-label">{label}</div>
      <div className="kpi-figure">{value}</div>
      {note && <div className="kpi-note">{note}</div>}
    </>
  )
  return to ? <Link className="panel" to={to}>{body}</Link> : <div className="panel">{body}</div>
}
