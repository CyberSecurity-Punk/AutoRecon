import { ChevronLeft, ChevronRight } from "lucide-react"

export function Pagination({ page, size, total, onChange, onSizeChange, label = "Pagination", maxPage = Infinity }: {
  page: number
  size: number
  total: number
  onChange: (page: number) => void
  onSizeChange?: (size: number) => void
  label?: string
  maxPage?: number
}) {
  const pages = Math.min(maxPage, Math.max(1, Math.ceil(total / size)))
  const first = total === 0 ? 0 : (page - 1) * size + 1
  const last = Math.min(page * size, total)
  return <nav className="pagination" aria-label={label}>
    <span className="result-range" aria-live="polite">Showing {first}–{last} of {total}</span>
    <div className="page-controls">
      {onSizeChange && <label className="page-size"><span>Rows</span><select value={size} onChange={(event) => onSizeChange(Number(event.target.value))} aria-label="Rows per page">
        {[5, 10, 25].map((value) => <option key={value} value={value}>{value}</option>)}
      </select></label>}
      <button type="button" className="icon-button" aria-label="Previous page" disabled={page <= 1} onClick={() => onChange(page - 1)}><ChevronLeft size={16} /></button>
      <span className="page-number">{page} / {pages}</span>
      <button type="button" className="icon-button" aria-label="Next page" disabled={page >= pages} onClick={() => onChange(page + 1)}><ChevronRight size={16} /></button>
    </div>
  </nav>
}
