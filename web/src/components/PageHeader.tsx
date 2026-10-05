import type { ReactNode } from 'react'
import { ChevronLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import { FilterBar } from './FilterBar'

interface Props {
  title: ReactNode
  subtitle?: ReactNode
  /** Show the global FilterBar at right (pages whose data the global filters apply to). */
  filters?: boolean
  /** Page-specific URL keys that the FilterBar "Clear" should also remove. */
  pageKeys?: readonly string[]
  actions?: ReactNode
  back?: { to: string; label: string }
}

/** Top bar (Design System 7 Shell): screen title at left, global FilterBar and/or actions at right. */
export function PageHeader({ title, subtitle, filters, pageKeys, actions, back }: Props) {
  return (
    <header className="page-header">
      <div>
        {back && <Link className="back-link" to={back.to}><ChevronLeft size={18} aria-hidden />{back.label}</Link>}
        <h1 className="page-title">{title}</h1>
        {subtitle && <div className="page-sub">{subtitle}</div>}
      </div>
      {(filters || actions) && (
        <div className="page-actions">
          {actions}
          {filters && <FilterBar pageKeys={pageKeys} />}
        </div>
      )}
    </header>
  )
}
