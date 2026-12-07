import { Search, X } from "lucide-react"

export function SearchInput({ label, value, onChange, placeholder, maxLength }: {
  label: string
  value: string
  onChange: (value: string) => void
  placeholder: string
  maxLength?: number
}) {
  return <div className="search-input">
    <Search size={16} aria-hidden />
    <input type="search" aria-label={label} value={value} placeholder={placeholder} maxLength={maxLength} onChange={(event) => onChange(event.target.value)} />
    {value && <button className="clear-search" type="button" aria-label={`Clear ${label.toLowerCase()}`} onClick={() => onChange("")}><X size={15} /></button>}
  </div>
}
