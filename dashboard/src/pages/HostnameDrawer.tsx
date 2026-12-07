import { useCallback, useState } from "react"
import { DetailDrawer, DetailFields } from "../components/DetailDrawer"
import { ErrorState } from "../components/ErrorState"
import { Pagination } from "../components/Pagination"
import { ScopeRevisionBadge } from "../components/ScopeRevisionBadge"
import { StatusBadge } from "../components/StatusBadge"
import { useReadOnlyQuery } from "../hooks/useReadOnlyQuery"
import { dashboardClient } from "../services/client"
import type { AssessmentSummary } from "../services/contracts"

const pageSize = 5
const dateTime = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" })
const formatTime = (value: string) => `${dateTime.format(new Date(value))} UTC`
const outcomes = { reachable: "Reported reachable", unreachable: "Reported unreachable", failed: "Reported failed" }

export function HostnameDrawer({ assessment, hostname, refreshVersion, onClose }: {
  assessment: AssessmentSummary
  hostname: string
  refreshVersion: number
  onClose: () => void
}) {
  const [provenancePage, setProvenancePage] = useState(1)
  const [observationPage, setObservationPage] = useState(1)
  const [retries, setRetries] = useState(0)
  const load = useCallback((signal: AbortSignal) => dashboardClient.hostnameDetail(assessment, hostname, {
    provenance_page: provenancePage, observation_page: observationPage, page_size: pageSize,
  }, signal), [assessment, hostname, provenancePage, observationPage])
  const result = useReadOnlyQuery(load, true, refreshVersion + retries)

  function content() {
    if (result.status === "error") return <ErrorState title="Could not load hostname details" description={result.message} onRetry={() => setRetries((value) => value + 1)} actionLabel="Retry" />
    if (result.status !== "ready") return <p role="status" aria-busy="true">Loading hostname details…</p>
    const { hostname: record, provenance, observations, revision, assessment_id } = result.data
    const provenanceOutOfRange = provenance.page > Math.max(1, Math.ceil(provenance.total / provenance.page_size))
    const observationOutOfRange = observations.page > Math.max(1, Math.ceil(observations.total / observations.page_size))
    return <>
      <DetailFields fields={[
        ["First seen", formatTime(record.first_seen_at)], ["Assessment", assessment_id],
        ["Scope revision", <ScopeRevisionBadge revision={revision} />],
        ["Decision", <StatusBadge label="Accepted" tone="success" />],
        ["Sources", record.source_count], ["Provenance records", record.provenance_count],
      ]} />
      <h3>Provenance</h3>
      {provenanceOutOfRange ? <button type="button" className="control-button" onClick={() => setProvenancePage(1)}>First provenance page</button>
        : provenance.total === 0 ? <p className="muted">No provenance records.</p>
        : <ul className="drawer-list">{provenance.items.map((item, index) => <li key={(provenance.page - 1) * provenance.page_size + index}>
          <span>{item.original_hostname ?? "Original spelling unavailable"}</span>
          <small>{item.source ?? "Source unavailable"} · {formatTime(item.observed_at)}</small>
        </li>)}</ul>}
      {!provenanceOutOfRange && provenance.total > pageSize && <Pagination label="Provenance pagination" page={provenance.page}
        size={provenance.page_size} total={provenance.total} maxPage={10000} onChange={setProvenancePage} />}
      <h3>HTTP observations</h3>
      {observationOutOfRange ? <button type="button" className="control-button" onClick={() => setObservationPage(1)}>First observation page</button>
        : observations.total === 0 ? <StatusBadge label="No observation" />
        : <ul className="drawer-list">{observations.items.map((item) => <li key={item.observation_id}>
          <span>{item.scheme.toUpperCase()} · {item.http_status ?? "Status not recorded"}</span>
          <small>{outcomes[item.outcome]} · {formatTime(item.observed_at)}</small>
        </li>)}</ul>}
      {!observationOutOfRange && observations.total > pageSize && <Pagination label="HTTP observation pagination" page={observations.page}
        size={observations.page_size} total={observations.total} maxPage={10000} onChange={setObservationPage} />}
    </>
  }

  return <DetailDrawer title={hostname} subtitle="Hostname details" onClose={onClose}>{content()}</DetailDrawer>
}
