import { CalendarDays } from "lucide-react"

export interface DateRange {
  from: string
  to: string
}

export const emptyDateRange: DateRange = { from: "", to: "" }

export function inDateRange(timestamp: string, range: DateRange) {
  if (range.from && range.to && range.from > range.to) return true
  const day = timestamp.slice(0, 10)
  return (!range.from || day >= range.from) && (!range.to || day <= range.to)
}

export function DateRangeFilter({ value, onChange }: { value: DateRange; onChange: (value: DateRange) => void }) {
  return <details className="date-range">
    <summary className="control-button"><CalendarDays size={15} aria-hidden />{value.from || value.to ? "Date range set" : "Date range"}</summary>
    <div className="date-range-fields">
      <label>From (UTC)<input type="date" value={value.from} max={value.to || undefined} onChange={(event) => onChange({ ...value, from: event.target.value })} /></label>
      <label>Through (UTC)<input type="date" value={value.to} min={value.from || undefined} onChange={(event) => onChange({ ...value, to: event.target.value })} /></label>
      {value.from && value.to && value.from > value.to && <p role="alert">Choose an end date on or after the start date.</p>}
      <button type="button" className="control-button" onClick={() => onChange(emptyDateRange)} disabled={!value.from && !value.to}>Clear dates</button>
    </div>
  </details>
}
