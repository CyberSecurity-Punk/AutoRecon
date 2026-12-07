import { ArrowUpRight, Globe2 } from "lucide-react"
import { useCallback, useEffect, useState } from "react"
import { Link, useLocation } from "react-router-dom"
import { CsvExport } from "../components/CsvExport"
import { DataTable } from "../components/DataTable"
import type { Column } from "../components/DataTable"
import { EmptyState } from "../components/EmptyState"
import { ErrorState } from "../components/ErrorState"
import { EvidencePage } from "../components/EvidencePage"
import { FilterDropdown } from "../components/FilterDropdown"
import { LoadingSkeleton } from "../components/LoadingSkeleton"
import { ScopeRevisionBadge } from "../components/ScopeRevisionBadge"
import { SearchInput } from "../components/SearchInput"
import { StatusBadge } from "../components/StatusBadge"
import { useReadOnlyQuery } from "../hooks/useReadOnlyQuery"
import { dashboardClient } from "../services/client"
import { exportFilters } from "../services/csvExport"
import { isSourceLabel } from "../services/contracts"
import type { AssessmentSummary, HostnameQuery, HostnameSummary } from "../services/contracts"
import { HostnameDrawer } from "./HostnameDrawer"

const defaultQuery: HostnameQuery = { page: 1, page_size: 25, sort: "hostname", direction: "asc" }
const dateTime = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" })
const hostnameTime = (value: string) => `${dateTime.format(new Date(value))} UTC`

const decisionOptions = [{ value: "accepted", label: "Accepted" }, { value: "rejected", label: "Rejected" }]
const evidenceOptions = [{ value: "observed", label: "Has observations" }, { value: "missing", label: "No observation" }]

export function Hostnames({ assessment, refreshVersion }: { assessment: AssessmentSummary; refreshVersion: number }) {
  const { search: locationSearch } = useLocation()
  const [search, setSearch] = useState("")
  const [source, setSource] = useState("")
  const [query, setQuery] = useState(defaultQuery)
  const [selected, setSelected] = useState<string>()
  const [retries, setRetries] = useState(0)
  const searchTerm = search.trim().toLowerCase() || undefined
  const sourceLabel = source.trim() || undefined
  const invalidSource = sourceLabel !== undefined && !isSourceLabel(sourceLabel)
  const pending = searchTerm !== query.q || sourceLabel !== query.source

  useEffect(() => {
    if (invalidSource || !pending) return
    const timer = window.setTimeout(() => {
      setQuery((current) => ({ ...current, q: searchTerm, source: sourceLabel, page: 1 }))
    }, 250)
    return () => window.clearTimeout(timer)
  }, [invalidSource, pending, searchTerm, sourceLabel])

  const load = useCallback((signal: AbortSignal) => dashboardClient.hostnames(assessment, query, signal), [assessment, query])
  const result = useReadOnlyQuery(load, !invalidSource && !pending, refreshVersion + retries)
  const updateQuery = (change: Partial<HostnameQuery>) => {
    setSelected(undefined)
    setQuery((current) => ({ ...current, page: 1, ...change }))
  }
  const columns: Column<HostnameSummary>[] = [
    { id: "hostname", label: "Hostname", sortValue: (row) => row.hostname, cell: (row) => <span className="cell-host"><Globe2 size={16} aria-hidden /><span className="mono">{row.hostname}</span></span> },
    { id: "source", label: "Sources", cell: (row) => {
      const remaining = row.source_count - row.sources_preview.length
      return <span className="source-label">{row.sources_preview.join(", ") || "None shown"}{remaining > 0 && ` · ${remaining} more`}</span>
    } },
    { id: "first_seen_at", label: "First seen", sortValue: (row) => row.first_seen_at, cell: (row) => <time dateTime={row.first_seen_at}>{hostnameTime(row.first_seen_at)}</time> },
    { id: "evidence", label: "HTTP evidence", cell: (row) => row.http_observation_count > 0
      ? <StatusBadge label="Has observations" tone="info" />
      : <StatusBadge label="No observation" /> },
    { id: "provenance", label: "Provenance records", cell: (row) => row.provenance_count },
    { id: "assessment", label: "Assessment", cell: () => <span className="mono" title={assessment.assessment_id}>{assessment.assessment_id.slice(0, 8)}</span> },
    { id: "revision", label: "Scope revision", cell: () => <ScopeRevisionBadge revision={assessment.revision} /> },
    { id: "decision", label: "Decision", cell: () => <StatusBadge label="Accepted" tone="success" /> },
  ]
  const filtered = query.q || query.source || query.has_observation !== undefined

  function inventory() {
    if (invalidSource) return <p className="chart-empty" role="alert">Enter an exact source label using letters, digits, dots, hyphens, or underscores, starting with a letter or digit.</p>
    if (result.status === "error") return <ErrorState title="Could not load hostnames" description={result.message} onRetry={() => setRetries((version) => version + 1)} actionLabel="Retry" />
    if (result.status !== "ready") return <LoadingSkeleton label="Loading hostname inventory…" />
    const { items, total, page, page_size } = result.data
    const lastPage = Math.max(1, Math.ceil(total / page_size))
    if (page > lastPage) return <ErrorState title="This page is no longer available" description="The inventory changed. Return to the first page to continue." actionLabel="First page" onRetry={() => updateQuery({ page: 1 })} />
    if (query.decision === "rejected") return <EmptyState title="Rejected hostnames are not in the inventory" description="Review retained hostname rejection decisions in Audit." />
    if (items.length === 0) return <EmptyState title={filtered ? "No matching hostnames" : "No accepted hostnames"}
      description={filtered ? "Adjust the search or filters to see more hostname records." : "This assessment has no accepted hostname records."} />
    return <DataTable rows={items} columns={columns} getId={(row) => row.hostname} getLabel={(row) => row.hostname}
      label="Hostname inventory" onSelect={(row) => setSelected(row.hostname)} selectedId={selected}
      server={{
        sort: { id: query.sort, direction: query.direction === "asc" ? "ascending" : "descending" },
        onSort: ({ id, direction }) => {
          if (id === "hostname" || id === "first_seen_at") updateQuery({ sort: id, direction: direction === "ascending" ? "asc" : "desc" })
        },
        page, size: page_size, total,
        onPageChange: (page) => updateQuery({ page }),
        onSizeChange: (page_size) => updateQuery({ page_size }),
      }} />
  }

  return <EvidencePage
    heading="Accepted hostnames" title="Hostname inventory"
    description="Review accepted hostname evidence and the sources that recorded it."
    actions={<CsvExport request={{ assessment, dataset: "hostnames", query: exportFilters(query) }}
      enabled={result.status === "ready" && result.data.total > 0} current={!pending && !invalidSource} />}
    toolbar={<>
      <SearchInput label="Search hostnames" placeholder="Search hostnames…" value={search} maxLength={253} onChange={(value) => {
        setSelected(undefined)
        setSearch(value)
      }} />
      <SearchInput label="Source" placeholder="Exact source label" value={source} maxLength={64} onChange={(value) => {
        setSelected(undefined)
        setSource(value)
      }} />
      <FilterDropdown label="Decision" value={query.decision ?? ""} allLabel="All decisions" options={decisionOptions} onChange={(value) => {
        updateQuery({ decision: value === "accepted" || value === "rejected" ? value : undefined })
      }} />
      <FilterDropdown label="HTTP evidence" value={query.has_observation === undefined ? "" : query.has_observation ? "observed" : "missing"}
        allLabel="All evidence" options={evidenceOptions} onChange={(value) => updateQuery({ has_observation: value ? value === "observed" : undefined })} />
      <Link className="text-link toolbar-link" to={{ pathname: "/audit", search: locationSearch }} state={{ hostnameRejections: true }}>
        View hostname rejections <ArrowUpRight size={14} aria-hidden />
      </Link>
    </>}
    drawer={selected && <HostnameDrawer key={selected} assessment={assessment} hostname={selected} refreshVersion={refreshVersion} onClose={() => setSelected(undefined)} />}
  >{inventory()}</EvidencePage>
}
