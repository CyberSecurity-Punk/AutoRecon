import { ArrowDown, ArrowUp, ArrowUpDown, ChevronRight } from "lucide-react"
import { useEffect, useId, useState } from "react"
import type { ReactNode } from "react"
import { Pagination } from "./Pagination"

export interface Column<T> {
  id: string
  label: string
  cell: (row: T) => ReactNode
  sortValue?: (row: T) => string | number | null
  className?: string
}

type TableSort = { id: string; direction: "ascending" | "descending" }

export function DataTable<T>({ rows, columns, getId, getLabel, label, onSelect, selectedId, filterKey = "", server }: {
  rows: T[]
  columns: Column<T>[]
  getId: (row: T) => string
  getLabel: (row: T) => string
  label: string
  onSelect: (row: T) => void
  selectedId?: string
  filterKey?: string
  server?: {
    sort: TableSort
    onSort: (sort: TableSort) => void
    page: number
    size: number
    total: number
    onPageChange: (page: number) => void
    onSizeChange: (size: number) => void
  }
}) {
  const [page, setPage] = useState(1)
  const [size, setSize] = useState(5)
  const [localSort, setLocalSort] = useState<TableSort | null>(null)
  const scrollHint = useId()
  const sort = server?.sort ?? localSort
  useEffect(() => setPage(1), [filterKey])
  const sortValue = columns.find((column) => column.id === sort?.id)?.sortValue
  const orderedRows = !server && sortValue && sort ? [...rows].sort((first, second) => {
    const a = sortValue(first)
    const b = sortValue(second)
    if (a === null || b === null) return a === b ? 0 : a === null ? 1 : -1
    const compared = typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b))
    return sort.direction === "ascending" ? compared : -compared
  }) : rows
  const safePage = Math.min(page, Math.max(1, Math.ceil(rows.length / size)))
  const displayedRows = server ? rows : orderedRows.slice((safePage - 1) * size, safePage * size)
  return <>
    <p id={scrollHint} className="table-scroll-hint">Scroll horizontally to see all columns.</p>
    <div className="table-scroll" tabIndex={0} role="region" aria-label={`${label} table`} aria-describedby={scrollHint}>
      <table aria-label={label} className="evidence-table">
        <thead><tr>{columns.map((column) => {
          const direction = sort?.id === column.id ? sort.direction : undefined
          const SortIcon = direction === "ascending" ? ArrowUp : direction === "descending" ? ArrowDown : ArrowUpDown
          return <th key={column.id} scope="col" className={column.className} aria-sort={direction}>
            {column.sortValue ? <button type="button" className="sort-button" onClick={() => {
              const next: TableSort = { id: column.id, direction: direction === "ascending" ? "descending" : "ascending" }
              if (server) server.onSort(next)
              else {
                setLocalSort(next)
                setPage(1)
              }
            }}>{column.label}<SortIcon size={13} aria-hidden /></button> : column.label}
          </th>
        })}<th scope="col"><span className="sr-only">Details</span></th></tr></thead>
        <tbody>{displayedRows.map((row) => {
          const id = getId(row)
          return <tr key={id} className={selectedId === id ? "row-selected" : undefined} onClick={() => onSelect(row)}>
            {columns.map((column) => <td key={column.id} className={column.className}>{column.cell(row)}</td>)}
            <td className="details-cell"><button type="button" className="icon-button" aria-label={`Details for ${getLabel(row)}`} onClick={(event) => { event.stopPropagation(); onSelect(row) }}><ChevronRight size={16} /></button></td>
          </tr>
        })}</tbody>
      </table>
    </div>
    {server ? <Pagination page={server.page} size={server.size} total={server.total}
      onChange={server.onPageChange} onSizeChange={server.onSizeChange} maxPage={10000} />
      : <Pagination page={safePage} size={size} total={rows.length} onChange={setPage} onSizeChange={(next) => { setSize(next); setPage(1) }} />}
  </>
}
