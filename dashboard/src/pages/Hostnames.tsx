import { ArrowUpRight, Globe2 } from "lucide-react"
import { useState } from "react"
import { Link, useLocation } from "react-router-dom"
import { DataTable } from "../components/DataTable"
import type { Column } from "../components/DataTable"
import { DetailDrawer, DetailFields } from "../components/DetailDrawer"
import { EmptyState } from "../components/EmptyState"
import { EvidencePage } from "../components/EvidencePage"
import { FilterDropdown } from "../components/FilterDropdown"
import { ScopeRevisionBadge } from "../components/ScopeRevisionBadge"
import { SearchInput } from "../components/SearchInput"
import { StatusBadge } from "../components/StatusBadge"
import { formatDate, outcomeLabels } from "../data/preview"
import type { HostnameRecord, PreviewAssessment } from "../data/preview"

export function Hostnames({ assessment }: { assessment: PreviewAssessment }) {
  const { search } = useLocation()
  const [query, setQuery] = useState("")
  const [source, setSource] = useState("")
  const [evidence, setEvidence] = useState("")
  const [selected, setSelected] = useState<HostnameRecord>()
  const sources = [...new Set(assessment.hostnames.flatMap((host) => host.sources))]
  const observed = new Set(assessment.observations.map((item) => item.hostname))
  const rows = assessment.hostnames.filter((host) =>
    host.hostname.includes(query.trim().toLowerCase()) &&
    (!source || host.sources.includes(source)) &&
    (!evidence || observed.has(host.hostname) === (evidence === "observed")),
  )
  const columns: Column<HostnameRecord>[] = [
    { id: "hostname", label: "Hostname", sortValue: (row) => row.hostname, cell: (row) => <span className="cell-host"><Globe2 size={16} aria-hidden /><span className="mono">{row.hostname}</span></span> },
    { id: "source", label: "Source", cell: (row) => <span className="source-label">{row.sources.join(", ")}</span> },
    { id: "firstSeen", label: "First seen", sortValue: (row) => row.firstSeen, cell: (row) => formatDate(row.firstSeen) },
    { id: "evidence", label: "HTTP evidence", cell: (row) => <StatusBadge label={observed.has(row.hostname) ? "Has observations" : "No observation"} tone={observed.has(row.hostname) ? "info" : "neutral"} /> },
    { id: "revision", label: "Scope revision", cell: () => <ScopeRevisionBadge revision={assessment.revision} /> },
    { id: "decision", label: "Decision", cell: () => <StatusBadge label="Accepted" tone="success" /> },
  ]
  return <EvidencePage
    heading="Accepted hostnames"
    description="Inspect accepted hostname evidence and its provenance."
    title="Hostname inventory"
    toolbar={<>
      <SearchInput label="Search hostnames" placeholder="Search hostnames…" value={query} onChange={setQuery} />
      <FilterDropdown label="Source" value={source} onChange={setSource} allLabel="All sources" options={sources.map((item) => ({ value: item, label: item }))} />
      <FilterDropdown label="HTTP evidence" value={evidence} onChange={setEvidence} allLabel="All evidence" options={[
        { value: "observed", label: "Has observations" }, { value: "missing", label: "No observation" },
      ]} />
      <Link className="text-link toolbar-link" to={{ pathname: "/audit", search }} state={{ hostnameRejections: true }}>View hostname rejections <ArrowUpRight size={14} aria-hidden /></Link>
    </>}
    drawer={selected && <DetailDrawer title={selected.hostname} subtitle="Hostname details" onClose={() => setSelected(undefined)}>
      <DetailFields fields={[
        ["Original hostname", selected.original], ["Sources", selected.sources.join(", ")],
        ["First seen", formatDate(selected.firstSeen)], ["Assessment", assessment.id],
        ["Scope revision", <ScopeRevisionBadge revision={assessment.revision} />],
        ["Validation", <StatusBadge label="Accepted" tone="success" />],
        ["Provenance sources", selected.sources.length],
      ]} />
      <h3>HTTP observations</h3>
      {observed.has(selected.hostname) ? <ul className="drawer-list">
        {assessment.observations.filter((item) => item.hostname === selected.hostname).map((item) => <li key={item.id}>
          <span>{item.scheme.toUpperCase()} · {item.status ?? "Status not recorded"}</span>
          <small>{outcomeLabels[item.outcome]} · {formatDate(item.time)}</small>
        </li>)}
      </ul> : <StatusBadge label="No observation" />}
    </DetailDrawer>}
  >
    {rows.length > 0 ? <DataTable rows={rows} columns={columns} getId={(row) => row.hostname} getLabel={(row) => row.hostname} label="Hostname inventory" onSelect={setSelected} selectedId={selected?.hostname} filterKey={JSON.stringify([query, source, evidence])} />
      : <EmptyState title={assessment.hostnames.length ? "No matching hostnames" : "No accepted hostnames"} description={assessment.hostnames.length ? "Adjust the search or filters to see more hostname records." : "This sample assessment has no accepted hostname records."} />}
  </EvidencePage>
}
