import { Activity, ArrowUpRight, CircleSlash2, ClipboardList, Globe2, Server } from "lucide-react"
import { lazy, Suspense } from "react"
import { Link, useLocation } from "react-router-dom"
import { PreviewPanel } from "../components/PreviewPanel"
import { ScopeRevisionBadge } from "../components/ScopeRevisionBadge"
import { StatCard } from "../components/StatCard"
import { StatusBadge } from "../components/StatusBadge"
import type { OverviewDays, OverviewResponse } from "../services/contracts"

const EvidenceChart = lazy(async () => ({
  default: (await import("../charts/EvidenceChart")).EvidenceChart,
}))

const dateTime = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" })
const statusGroups = [["1xx", 1], ["2xx", 0], ["3xx", 1], ["4xx", 2], ["5xx", 3]] as const
const scopeLabels = { active: "Scope active", expired: "Scope expired", not_yet_valid: "Scope not yet valid" }

export function Overview({ data, days, onDaysChange }: {
  data: OverviewResponse
  days: OverviewDays
  onDaysChange: (days: OverviewDays) => void
}) {
  const { search } = useLocation()
  const { assessment, scope, totals, http_response_counts: responses, endpoint_outcomes: outcomes } = data
  const responseTotal = Object.values(responses).reduce((sum, count) => sum + count, 0)
  return <div className="page-stack">
    <section aria-labelledby="summary-title" className="page-heading overview-heading">
      <div>
        <div className="page-kicker"><span className="status-dot" />Local assessment data</div>
        <h2 id="summary-title">Assessment summary</h2>
        <p>{scopeLabels[assessment.scope_status]} · {assessment.assessment_started_at
          ? `Started ${dateTime.format(new Date(assessment.assessment_started_at))} UTC`
          : "Start time unavailable"}</p>
      </div>
      <div className="scope-context">
        <ScopeRevisionBadge revision={scope.pinned.revision} />
        <span className="mono" title={assessment.assessment_id}>Assessment {assessment.assessment_id.slice(0, 8)}</span>
      </div>
    </section>
    <div className="stat-grid">
      <StatCard icon={Globe2} label="Accepted hostnames" value={totals.accepted_hostnames} featured />
      <StatCard icon={Server} label="HTTP observations" value={totals.http_observations} />
      <StatCard icon={CircleSlash2} label="Hostname rejections" value={totals.hostname_rejection_decisions} />
      <StatCard icon={ClipboardList} label="Audit events" value={totals.audit_events} />
    </div>
    {totals.accepted_hostnames === 0 && <p className="chart-empty">No accepted hostname findings have been recorded for this assessment.</p>}
    <div className="overview-grid">
      <PreviewPanel title="Evidence over time" subtitle="Daily counts for this assessment in UTC" actions={
        <div className="filter-select">
          <select aria-label="Evidence date range" value={days} onChange={(event) => {
            const days = Number(event.target.value)
            if (days === 7 || days === 30 || days === 90) onDaysChange(days)
          }}>
            <option value={7}>7 days</option><option value={30}>30 days</option><option value={90}>90 days</option>
          </select>
        </div>
      }>
        <Suspense fallback={<p className="chart-loading" role="status">Loading evidence chart…</p>}>
          <EvidenceChart counts={data.daily_counts} />
        </Suspense>
      </PreviewPanel>
      <PreviewPanel title="HTTP response categories" subtitle="The backend can undercount a category with multiple distinct status codes.">
        {totals.http_observations === 0 && <p className="chart-empty">No HTTP observations have been recorded.</p>}
        <div className="response-list">
          {statusGroups.map(([label, tone]) => <div className="response-row" key={label}>
            <span className={`response-code response-${tone}`}>{label}</span>
            <div className="response-track" aria-hidden><span className={`response-${tone}`} style={{ width: `${responseTotal ? responses[label] / responseTotal * 100 : 0}%` }} /></div>
            <strong>{responses[label]}</strong>
          </div>)}
        </div>
        <div className="evidence-coverage">
          <div><span>Hostnames with observations</span><strong>{totals.hostnames_with_http}</strong></div>
          <div><span>No observation</span><strong>{totals.hostnames_without_http}</strong></div>
        </div>
        <div className="evidence-coverage" role="group" aria-label="Latest reported outcome per hostname and scheme">
          <div><span>Reported reachable</span><strong>{outcomes.reachable}</strong></div>
          <div><span>Reported unreachable</span><strong>{outcomes.unreachable}</strong></div>
          <div><span>Reported failed</span><strong>{outcomes.failed}</strong></div>
        </div>
      </PreviewPanel>
    </div>
    <PreviewPanel title="Recent audit activity" subtitle="Retained audit events for this assessment"
      actions={<Link className="text-link" to={{ pathname: "/audit", search }}>View audit <ArrowUpRight size={14} aria-hidden /></Link>}>
      {data.recent_audit.length > 0 ? <ul className="activity-list">
        {data.recent_audit.map((event) => <li key={event.event_id}>
          <span className="activity-icon"><Activity size={16} aria-hidden /></span>
          <div className="activity-text"><strong>{event.kind.replaceAll("_", " ")}</strong><span>{event.reason.replaceAll("_", " ")}</span></div>
          <ScopeRevisionBadge revision={scope.pinned.revision} />
          <StatusBadge label={event.allowed === null ? "Unrecorded" : event.allowed ? "Allowed" : "Denied"} tone={event.allowed === null ? "neutral" : event.allowed ? "success" : "danger"} />
          <time dateTime={event.occurred_at}>{dateTime.format(new Date(event.occurred_at))} UTC</time>
        </li>)}
      </ul> : <p className="chart-empty">No retained audit events.</p>}
    </PreviewPanel>
  </div>
}
