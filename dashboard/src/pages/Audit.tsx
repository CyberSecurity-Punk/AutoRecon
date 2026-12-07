import { ListChecks } from "lucide-react"
import { useState } from "react"
import { useLocation } from "react-router-dom"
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
import { formatDate, formatTime } from "../data/preview"
import type { AuditEvent, PreviewAssessment } from "../data/preview"

function Decision({ value }: { value: AuditEvent["decision"] }) {
  return <StatusBadge label={value} tone={value === "Allowed" ? "success" : value === "Denied" ? "danger" : "neutral"} />
}

export function Audit({ assessment }: { assessment: PreviewAssessment }) {
  const { state } = useLocation()
  const [query, setQuery] = useState("")
  const [kind, setKind] = useState(state?.hostnameRejections === true ? "Hostname import" : "")
  const [decision, setDecision] = useState(state?.hostnameRejections === true ? "Denied" : "")
  const [dates, setDates] = useState(emptyDateRange)
  const [selected, setSelected] = useState<AuditEvent>()
  const rows = assessment.audit.filter((event) =>
    event.reason.toLowerCase().includes(query.trim().toLowerCase()) &&
    (!kind || event.kind === kind) && (!decision || event.decision === decision) &&
    inDateRange(event.time, dates),
  )
  const columns: Column<AuditEvent>[] = [
    { id: "timestamp", label: "Timestamp (UTC)", sortValue: (row) => row.time, cell: (row) => <span className="mono">{formatDate(row.time)} · {formatTime(row.time)}</span> },
    { id: "kind", label: "Event type", cell: (row) => <span className="cell-host"><ListChecks size={16} aria-hidden />{row.kind}</span> },
    { id: "decision", label: "Decision", cell: (row) => <Decision value={row.decision} /> },
    { id: "target", label: "Target", cell: () => <span className="muted">Not recorded</span> },
    { id: "revision", label: "Scope revision", cell: () => <ScopeRevisionBadge revision={assessment.revision} /> },
    { id: "reason", label: "Reason", cell: (row) => row.reason },
  ]
  return <EvidencePage heading="Audit activity" description="Review retained decisions for the selected assessment and its pinned scope." title="Audit records"
    toolbar={<>
      <SearchInput label="Search audit reasons" placeholder="Search reasons…" value={query} onChange={setQuery} />
      <FilterDropdown label="Event type" allLabel="All event types" value={kind} onChange={setKind} options={["Hostname import", "HTTP import", "Authorization"].map((value) => ({ value, label: value }))} />
      <FilterDropdown label="Decision" allLabel="All decisions" value={decision} onChange={setDecision} options={["Allowed", "Denied", "Unrecorded"].map((value) => ({ value, label: value }))} />
      <DateRangeFilter value={dates} onChange={setDates} />
      <ScopeRevisionBadge revision={assessment.revision} />
    </>}
    drawer={selected && <DetailDrawer title={selected.kind} subtitle="Audit event details" onClose={() => setSelected(undefined)}>
      <DetailFields fields={[
        ["Event", selected.id], ["Assessment", assessment.id],
        ["Scope revision", <ScopeRevisionBadge revision={assessment.revision} />],
        ["Decision", <Decision value={selected.decision} />],
        ["Timestamp (UTC)", `${formatDate(selected.time)} · ${formatTime(selected.time)}`],
        ["Target", "Not recorded"], ["Reason", selected.reason],
      ]} />
    </DetailDrawer>}
  >
    {rows.length ? <DataTable rows={rows} columns={columns} label="Audit records" getId={(row) => row.id} getLabel={(row) => `${row.kind} ${row.id}`} onSelect={setSelected} selectedId={selected?.id} filterKey={JSON.stringify([query, kind, decision, dates])} />
      : <EmptyState title={assessment.audit.length ? "No matching audit records" : "No retained audit records"} description={assessment.audit.length ? "Adjust the search or filters to see more audit decisions." : "This sample assessment has no retained audit records."} />}
  </EvidencePage>
}
