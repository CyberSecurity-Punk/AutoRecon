import { Menu, RefreshCw, ShieldCheck } from "lucide-react"
import { AssessmentSelector } from "./AssessmentSelector"
import type { AssessmentOption } from "./AssessmentSelector"
import { ScopeRevisionBadge } from "./ScopeRevisionBadge"

export function Topbar({ title, assessment, options, onAssessmentChange, onOpenMenu, refreshing, onRefresh, live = false }: {
  title: string
  assessment?: AssessmentOption
  options: AssessmentOption[]
  onAssessmentChange: (id: string) => void
  onOpenMenu: () => void
  refreshing: boolean
  onRefresh: () => void
  live?: boolean
}) {
  return <header className="topbar">
    <div className="topbar-title">
      <button className="icon-button mobile-menu-toggle" type="button" aria-label="Open navigation" onClick={onOpenMenu}><Menu size={18} /></button>
      <h1>{title}</h1>
    </div>
    <div className="topbar-controls">
      <AssessmentSelector value={assessment?.id ?? ""} options={options} onChange={onAssessmentChange} />
      <ScopeRevisionBadge revision={assessment?.revision} />
      <span className="local-status" title="Local only"><ShieldCheck size={16} aria-hidden /><span>Local only</span></span>
      <button type="button" className="control-button refresh-button" onClick={onRefresh} disabled={refreshing} aria-label={live ? "Refresh overview" : "Refresh preview"}>
        <RefreshCw size={15} className={refreshing ? "refreshing-icon" : undefined} aria-hidden />
        <span>{refreshing ? "Refreshing" : "Refresh"}</span>
      </button>
    </div>
  </header>
}
