import { Activity, ArrowUpRight, CircleSlash2, ClipboardList, Globe2, Radio, Server } from "lucide-react"
import { lazy, Suspense } from "react"
import { Link, useLocation } from "react-router-dom"
import { PreviewPanel } from "../components/PreviewPanel"
import { ScopeRevisionBadge } from "../components/ScopeRevisionBadge"
import { StatCard } from "../components/StatCard"
import { StatusBadge } from "../components/StatusBadge"
import { formatDate, formatTime } from "../data/preview"
import type { PreviewAssessment } from "../data/preview"

const statusGroups = ["2xx", "3xx", "4xx", "5xx"]
const EvidenceChart = lazy(async () => ({
  default: (await import("../charts/EvidenceChart")).EvidenceChart,
}))

export function Overview({ assessment }: { assessment: PreviewAssessment }) {
  const { search } = useLocation()
  const observed = new Set(assessment.observations.map(({ hostname }) => hostname)).size
  const hostnameRejections = assessment.audit.filter(({ decision, kind }) => decision === "Denied" && kind === "Hostname import").length
  const statuses = statusGroups.map((label) => ({
    label,
    count: assessment.observations.filter(({ status }) => status !== null && String(status)[0] === label[0]).length,
  }))
  const responseTotal = statuses.reduce((total, group) => total + group.count, 0)
  const lastEvent = assessment.audit.at(0)
  return <div className="page-stack">
    <section aria-labelledby="summary-title" className="page-heading overview-heading">
      <div><div className="page-kicker"><span className="status-dot" />Sample assessment</div><h2 id="summary-title">Assessment summary</h2>
        <p>Review hostname evidence, reported HTTP activity, and audit decisions.</p>
      </div>
      <div className="scope-context"><ScopeRevisionBadge revision={assessment.revision} /><span className="mono">{assessment.id}</span></div>
    </section>
    <div className="stat-grid">
      <StatCard icon={Globe2} label="Accepted hostnames" value={assessment.hostnames.length} featured />
      <StatCard icon={Server} label="HTTP observations" value={assessment.observations.length} />
      <StatCard icon={CircleSlash2} label="Hostname rejections" value={hostnameRejections} />
      <StatCard icon={ClipboardList} label="Audit events" value={assessment.audit.length} />
    </div>
    <div className="overview-grid">
      <PreviewPanel title="Evidence over time" subtitle="Daily counts from the sample assessment" actions={<span className="panel-tag">7 days · UTC</span>}>
        <Suspense fallback={<p className="chart-loading" role="status">Loading sample chart…</p>}>
          <EvidenceChart assessment={assessment} />
        </Suspense>
      </PreviewPanel>
      <PreviewPanel title="HTTP response categories" subtitle="Reported HTTP status codes">
        <div className="response-list">
          {statuses.map(({ label, count }, index) => <div className="response-row" key={label}>
            <span className={`response-code response-${index}`}>{label}</span>
            <div className="response-track" aria-hidden><span className={`response-${index}`} style={{ width: `${responseTotal ? count / responseTotal * 100 : 0}%` }} /></div>
            <strong>{count}</strong>
          </div>)}
        </div>
        <div className="evidence-coverage">
          <div><span><Radio size={14} aria-hidden />With observations</span><strong>{observed}</strong></div>
          <div><span><CircleSlash2 size={14} aria-hidden />No observation</span><strong>{assessment.hostnames.length - observed}</strong></div>
        </div>
      </PreviewPanel>
    </div>
    <PreviewPanel title="Recent audit activity" subtitle={lastEvent ? `Latest sample event on ${formatDate(lastEvent.time)}` : "No audit records"} actions={
      <Link className="text-link" to={{ pathname: "/audit", search }}>View audit <ArrowUpRight size={15} aria-hidden /></Link>
    }>
      {assessment.audit.length > 0 ? <ul className="activity-list">
        {assessment.audit.slice(0, 3).map((event) => <li key={event.id}>
          <span className="activity-icon"><Activity size={16} aria-hidden /></span>
          <div className="activity-text"><strong>{event.kind}</strong><span>{event.reason}</span></div>
          <ScopeRevisionBadge revision={assessment.revision} />
          <StatusBadge label={event.decision} tone={event.decision === "Allowed" ? "success" : event.decision === "Denied" ? "danger" : "neutral"} />
          <time dateTime={event.time}>{formatTime(event.time)} UTC</time>
        </li>)}
      </ul> : <p className="chart-empty">No retained sample events.</p>}
    </PreviewPanel>
  </div>
}
