import { Server } from "lucide-react"
import { useState } from "react"
import { DataTable } from "../components/DataTable"
import type { Column } from "../components/DataTable"
import { DateRangeFilter, emptyDateRange, inDateRange } from "../components/DateRangeFilter"
import { DetailDrawer, DetailFields } from "../components/DetailDrawer"
import { EmptyState } from "../components/EmptyState"
import { EvidencePage } from "../components/EvidencePage"
import { FilterDropdown } from "../components/FilterDropdown"
import { ScopeRevisionBadge } from "../components/ScopeRevisionBadge"
import { SearchInput } from "../components/SearchInput"
import { StatusBadge } from "../components/StatusBadge"
import { formatDate, formatTime, outcomeLabels, tlsLabels } from "../data/preview"
import type { HttpObservation, PreviewAssessment } from "../data/preview"

function Outcome({ row }: { row: HttpObservation }) {
  return <StatusBadge label={outcomeLabels[row.outcome]} tone={row.outcome === "reachable" ? "success" : row.outcome === "failed" ? "danger" : "warning"} />
}

export function Observations({ assessment }: { assessment: PreviewAssessment }) {
  const [query, setQuery] = useState("")
  const [scheme, setScheme] = useState("")
  const [outcome, setOutcome] = useState("")
  const [status, setStatus] = useState("")
  const [tls, setTls] = useState("")
  const [dates, setDates] = useState(emptyDateRange)
  const [selected, setSelected] = useState<HttpObservation>()
  const rows = assessment.observations.filter((row) =>
    row.hostname.includes(query.trim().toLowerCase()) && (!scheme || row.scheme === scheme) &&
    (!outcome || row.outcome === outcome) &&
    (!status || (row.status !== null && (status.endsWith("xx") ? String(row.status)[0] === status[0] : String(row.status) === status))) &&
    (!tls || row.tls === tls) && inDateRange(row.time, dates),
  )
  const columns: Column<HttpObservation>[] = [
    { id: "host", label: "Hostname", sortValue: (row) => row.hostname, cell: (row) => <span className="cell-host"><Server size={16} aria-hidden /><span className="mono">{row.hostname}</span></span> },
    { id: "scheme", label: "Scheme / port", cell: (row) => <span className="mono">{row.scheme.toUpperCase()} / {row.scheme === "https" ? 443 : 80}</span> },
    { id: "outcome", label: "Reported outcome", cell: (row) => <Outcome row={row} /> },
    { id: "status", label: "HTTP status", sortValue: (row) => row.status, cell: (row) => <span className="mono">{row.status ?? "—"}</span> },
    { id: "duration", label: "Response time", cell: (row) => row.duration === null ? "—" : `${row.duration} ms` },
    { id: "time", label: "Observed (UTC)", sortValue: (row) => row.time, cell: (row) => formatDate(row.time) },
    { id: "tls", label: "TLS", cell: (row) => tlsLabels[row.tls] },
    { id: "revision", label: "Scope revision", cell: () => <ScopeRevisionBadge revision={assessment.revision} /> },
  ]
  const statusOptions = ["2xx", "3xx", "4xx", "5xx", ...new Set(
    assessment.observations.flatMap(({ status }) => status === null ? [] : [String(status)]),
  )]
  return <EvidencePage heading="HTTP evidence" description="Review imported HTTP responses and reported connection outcomes." title="Observation history"
    toolbar={<>
      <SearchInput label="Search observation hostnames" placeholder="Search hostnames…" value={query} onChange={setQuery} />
      <FilterDropdown label="Scheme" allLabel="All schemes" value={scheme} onChange={setScheme} options={[{ value: "http", label: "HTTP" }, { value: "https", label: "HTTPS" }]} />
      <FilterDropdown label="Reported outcome" allLabel="All outcomes" value={outcome} onChange={setOutcome} options={Object.entries(outcomeLabels).map(([value, label]) => ({ value, label }))} />
      <FilterDropdown label="HTTP status" allLabel="All status codes" value={status} onChange={setStatus} options={statusOptions.map((value) => ({ value, label: value }))} />
      <FilterDropdown label="TLS status" allLabel="All TLS states" value={tls} onChange={setTls} options={Object.entries(tlsLabels).map(([value, label]) => ({ value, label }))} />
      <DateRangeFilter value={dates} onChange={setDates} />
    </>}
    drawer={selected && <DetailDrawer title={selected.hostname} subtitle="Observation details" onClose={() => setSelected(undefined)}>
      <DetailFields fields={[
        ["Observation", selected.id], ["Assessment", assessment.id],
        ["Scope revision", <ScopeRevisionBadge revision={assessment.revision} />], ["Outcome", <Outcome row={selected} />],
        ["HTTP status", selected.status ?? "Not recorded"], ["Scheme", selected.scheme.toUpperCase()],
        ["Response time", selected.duration === null ? "Not recorded" : `${selected.duration} ms`],
        ["TLS", tlsLabels[selected.tls]], ["Source", selected.source],
        ["Observed (UTC)", `${formatDate(selected.time)} · ${formatTime(selected.time)}`],
        ["Reported error", selected.reason ?? "Not recorded"],
      ]} />
    </DetailDrawer>}
  >
    {rows.length ? <DataTable rows={rows} columns={columns} label="HTTP observations" getId={(row) => row.id} getLabel={(row) => `${row.hostname} ${row.status ?? row.outcome}`} onSelect={setSelected} selectedId={selected?.id} filterKey={JSON.stringify([query, scheme, outcome, status, tls, dates])} />
      : <EmptyState title={assessment.observations.length ? "No matching observations" : "No HTTP observations"} description={assessment.observations.length ? "Adjust the search or filters to see more observation records." : "No HTTP evidence has been recorded for this sample assessment."} />}
  </EvidencePage>
}
