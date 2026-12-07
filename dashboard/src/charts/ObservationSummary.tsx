import { lazy, Suspense } from "react"
import { ErrorState } from "../components/ErrorState"
import { LoadingSkeleton } from "../components/LoadingSkeleton"
import { PreviewPanel } from "../components/PreviewPanel"
import type { QueryState } from "../hooks/useReadOnlyQuery"
import type { OverviewDays, OverviewResponse } from "../services/contracts"

const EvidenceChart = lazy(async () => ({
  default: (await import("./EvidenceChart")).EvidenceChart,
}))

const outcomes = [
  ["reachable", "Reported reachable", 0],
  ["unreachable", "Reported unreachable", 2],
  ["failed", "Reported failed", 3],
] as const

export function ObservationSummary({ summary, days, onRetry }: {
  summary: QueryState<OverviewResponse>
  days: OverviewDays
  onRetry: () => void
}) {
  if (summary.status === "error") return <PreviewPanel title="Observation charts">
    <ErrorState title="Could not load observation charts" description={summary.message} onRetry={onRetry} actionLabel="Retry charts" />
  </PreviewPanel>
  if (summary.status !== "ready") return <PreviewPanel title="Observation charts">
    <div className="observation-chart-state"><LoadingSkeleton label="Loading observation charts…" /></div>
  </PreviewPanel>

  const { daily_counts, endpoint_outcomes, totals } = summary.data
  const endpointTotal = Object.values(endpoint_outcomes).reduce((sum, count) => sum + count, 0)
  return <section className="page-stack" aria-label="Assessment-wide observation charts">
    <div className="overview-grid">
      <PreviewPanel title="Observations over time" subtitle={`Stored HTTP observations over ${days} UTC days. Assessment-wide.`}>
        <Suspense fallback={<p className="chart-loading" role="status">Loading observation chart…</p>}>
          <EvidenceChart counts={daily_counts} httpOnly />
        </Suspense>
      </PreviewPanel>
      <PreviewPanel title="Latest endpoint outcomes" subtitle="One latest recorded outcome per hostname and scheme. Assessment-wide.">
        {endpointTotal === 0 ? <p className="chart-empty">No endpoint outcomes recorded.</p> : <ul className="response-list">
          {outcomes.map(([key, label, tone]) => <li key={key} className="response-row observation-outcome-row">
            <span>{label}</span>
            <div className="response-track" aria-hidden><span className={`response-${tone}`} style={{ width: `${endpoint_outcomes[key] / endpointTotal * 100}%` }} /></div>
            <strong>{endpoint_outcomes[key]}</strong>
          </li>)}
        </ul>}
        <div className="evidence-coverage">
          <div><span>Stored HTTP observations</span><strong>{totals.http_observations}</strong></div>
          <div><span>Hostnames with no observation</span><strong>{totals.hostnames_without_http}</strong></div>
        </div>
      </PreviewPanel>
    </div>
    <p className="muted">The status-family aggregate can undercount families with multiple distinct status codes. Use the table to review exact recorded codes.</p>
  </section>
}
