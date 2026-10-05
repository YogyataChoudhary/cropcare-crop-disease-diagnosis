import { ChevronLeft, ChevronRight } from 'lucide-react'
import { formatNumber } from '@shared/format'
import { Button } from './Button'

interface Props {
  page: number
  pageSize: number
  total: number
  onPage: (page: number) => void
}

export function Pagination({ page, pageSize, total, onPage }: Props) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1
  const last = Math.min(total, page * pageSize)
  return (
    <nav className="pagination" aria-label="Pages">
      <span className="meta">{formatNumber(first)} to {formatNumber(last)} of {formatNumber(total)}</span>
      <div className="pagination-controls">
        <Button variant="outline" small disabled={page <= 1} onClick={() => onPage(page - 1)}
          icon={<ChevronLeft size={18} aria-hidden />}>Previous</Button>
        <span className="meta">Page {page} of {pages}</span>
        <Button variant="outline" small disabled={page >= pages} onClick={() => onPage(page + 1)}>
          Next<ChevronRight size={18} aria-hidden />
        </Button>
      </div>
    </nav>
  )
}
