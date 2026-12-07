import { ChevronDown } from "lucide-react"

export function FilterDropdown({ label, value, onChange, options, allLabel }: {
  label: string
  value: string
  onChange: (value: string) => void
  options: readonly { value: string; label: string }[]
  allLabel: string
}) {
  return <div className="filter-select">
    <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{allLabel}</option>
      {options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
    <ChevronDown className="select-chevron" size={14} aria-hidden />
  </div>
}
