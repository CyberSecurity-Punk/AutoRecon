import { ChevronDown, Layers3 } from "lucide-react"
export type AssessmentOption = { id: string; name: string; revision: number }

export function AssessmentSelector({ value, options, onChange }: {
  value: string
  options: AssessmentOption[]
  onChange: (value: string) => void
}) {
  return <div className="assessment-control">
    <Layers3 size={16} aria-hidden className="assessment-icon" />
    <select aria-label="Assessment" value={value} disabled={options.length === 0} onChange={(event) => onChange(event.target.value)}>
      <option value="">Select an assessment</option>
      {options.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
    </select>
    <ChevronDown size={14} aria-hidden className="select-chevron" />
  </div>
}
