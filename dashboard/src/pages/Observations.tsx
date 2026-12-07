import { Server } from "lucide-react"
import { useCallback, useEffect, useMemo, useState } from "react"
import { ObservationSummary } from "../charts/ObservationSummary"
import { CsvExport } from "../components/CsvExport"
import { DataTable } from "../components/DataTable"
import type { Column } from "../components/DataTable"
import { DateRangeFilter, emptyDateRange, utcDateBounds } from "../components/DateRangeFilter"
import { DetailDrawer, DetailFields } from "../components/DetailDrawer"
import { EmptyState } from "../components/EmptyState"
import { ErrorState } from "../components/ErrorState"
import { EvidencePage } from "../components/EvidencePage"
import { FilterDropdown } from "../components/FilterDropdown"
import { LoadingSkeleton } from "../components/LoadingSkeleton"
import { ScopeRevisionBadge } from "../components/ScopeRevisionBadge"
import { SearchInput } from "../components/SearchInput"
import { StatusBadge } from "../components/StatusBadge"
import { useReadOnlyQuery } from "../hooks/useReadOnlyQuery"
import type { QueryState } from "../hooks/useReadOnlyQuery"
import { dashboardClient, validEvidenceTimeRange } from "../services/client"
import { exportFilters } from "../services/csvExport"
import { httpOutcomes, httpSchemes, isCanonicalHostname, observationSortKeys, statusFamilies, tlsStatuses } from "../services/contracts"
import type { AssessmentSummary, HTTPObservation, ObservationQuery, OverviewDays, OverviewResponse } from "../services/contracts"

const defaultQuery: ObservationQuery = { page: 1, page_size: 25, sort: "observed_at", direction: "desc" }
const outcomeLabels = { reachable: "Reported reachable", unreachable: "Reported unreachable", failed: "Reported failed" }
const tlsLabels = { valid: "Reported valid", invalid: "Reported invalid", unknown: "Not recorded", not_applicable: "Not applicable" }
const dateTime = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "medium", timeZone: "UTC" })
const formatTime = (value: string) => `${dateTime.format(new Date(value))} UTC`
const notRecorded = "Not recorded"
const duration = (value: number | null) => value === null ? notRecorded : `${value} ms`

function Outcome({ value }: { value: HTTPObservation["outcome"] }) {
  return <StatusBadge label={outcomeLabels[value]} tone={value === "reachable" ? "success" : value === "failed" ? "danger" : "warning"} />
}

export function Observations({ assessment, refreshVersion, summary, days, retrySummary }: {
  assessment: AssessmentSummary
  refreshVersion: number
  summary: QueryState<OverviewResponse>
  days: OverviewDays
  retrySummary: () => void
}) {
  const [hostnameInput, setHostnameInput] = useState("")
  const [statusInput, setStatusInput] = useState("")
  const [dates, setDates] = useState(emptyDateRange)
  const [table, setTable] = useState(defaultQuery)
  const [terms, setTerms] = useState<{ hostname?: string; http_status?: number }>({})
  const [selectedId, setSelectedId] = useState<number>()
  const [retries, setRetries] = useState(0)

  const hostname = hostnameInput.trim().toLowerCase().replace(/\.$/, "") || undefined
  const exactStatus = statusInput.trim()
  const http_status = exactStatus ? Number(exactStatus) : undefined
  const { from, to } = utcDateBounds(dates)
  const filterError =
    hostnameInput.trim() && (!hostname || !isCanonicalHostname(hostname)) ? "Enter the exact hostname in ASCII or punycode." :
      exactStatus && !/^[1-5]\d{2}$/.test(exactStatus) ? "Enter an HTTP status code from 100 to 599." :
        !validEvidenceTimeRange(from, to) ? "Choose a valid UTC date range of at most 366 days." : ""
  const pending = hostname !== terms.hostname || http_status !== terms.http_status

  useEffect(() => {
    if (filterError || !pending) return
    const timer = window.setTimeout(() => {
      setTerms({ hostname, http_status })
      setTable((current) => current.page === 1 ? current : { ...current, page: 1 })
    }, 250)
    return () => window.clearTimeout(timer)
  }, [filterError, hostname, http_status, pending])

  const query = useMemo(() => ({ ...table, ...terms, from, to }), [table, terms, from, to])
  const load = useCallback((signal: AbortSignal) => dashboardClient.observations(assessment, query, signal), [assessment, query])
  const result = useReadOnlyQuery(load, !filterError && !pending, refreshVersion + retries)
  const selected = result.status === "ready" ? result.data.items.find((row) => row.observation_id === selectedId) : undefined
  const filtered = Boolean(query.hostname || query.scheme || query.outcome || query.http_status || query.status_family || query.tls_status || query.from || query.to)

  function updateQuery(change: Partial<ObservationQuery>) {
    setSelectedId(undefined)
    setTable((current) => ({ ...current, page: 1, ...change }))
  }

  const columns: Column<HTTPObservation>[] = [
    { id: "hostname", label: "Hostname", sortValue: (row) => row.hostname, cell: (row) => <span className="cell-host"><Server size={16} aria-hidden /><span className="mono">{row.hostname}</span></span> },
    { id: "scheme", label: "Scheme / port", cell: (row) => <span className="mono">{row.scheme.toUpperCase()} / {row.port}</span> },
    { id: "outcome", label: "Reported outcome", cell: (row) => <Outcome value={row.outcome} /> },
    { id: "http_status", label: "HTTP status", sortValue: (row) => row.http_status, cell: (row) => <span className="mono">{row.http_status ?? notRecorded}</span> },
    { id: "duration", label: "Response time", cell: (row) => duration(row.metadata.response_time_ms) },
    { id: "observed_at", label: "Observed (UTC)", sortValue: (row) => row.observed_at, cell: (row) => <time dateTime={row.observed_at}>{formatTime(row.observed_at)}</time> },
    { id: "tls", label: "TLS", cell: (row) => tlsLabels[row.tls_status] },
    { id: "revision", label: "Scope revision", cell: () => <ScopeRevisionBadge revision={assessment.revision} /> },
  ]

  function inventory() {
    if (filterError) return <p className="chart-empty" role="alert">{filterError}</p>
    if (result.status === "error") return <ErrorState title="Could not load HTTP observations" description={result.message}
      onRetry={() => setRetries((version) => version + 1)} actionLabel="Retry observations" />
    if (result.status !== "ready") return <LoadingSkeleton label="Loading HTTP observations…" />
    const { items, total, page, page_size } = result.data
    if (page > Math.max(1, Math.ceil(total / page_size))) return <ErrorState title="This page is no longer available"
      description="Return to the first page to review the current records." onRetry={() => updateQuery({ page: 1 })} actionLabel="First page" />
    if (!items.length) {
      const noMatches = filtered && !(summary.status === "ready" && summary.data.totals.http_observations === 0)
      return <EmptyState title={noMatches ? "No matching observations" : "No HTTP observations"}
        description={noMatches ? "Adjust the filters to see more records." : "This assessment has no recorded HTTP observations."} />
    }
    return <DataTable rows={items} columns={columns} label="HTTP observations" getId={(row) => String(row.observation_id)}
      getLabel={(row) => `${row.hostname} ${row.http_status ?? row.outcome}, observation ${row.observation_id}`}
      onSelect={(row) => setSelectedId(row.observation_id)} selectedId={selectedId === undefined ? undefined : String(selectedId)}
      server={{
        sort: { id: query.sort, direction: query.direction === "asc" ? "ascending" : "descending" },
        onSort: ({ id, direction }) => {
          const sort = observationSortKeys.find((key) => key === id)
          if (sort) updateQuery({ sort, direction: direction === "ascending" ? "asc" : "desc" })
        },
        page, size: page_size, total,
        onPageChange: (page) => updateQuery({ page }),
        onSizeChange: (page_size) => updateQuery({ page_size }),
      }} />
  }

  return <EvidencePage heading="HTTP evidence" description="Review imported HTTP responses and reported connection outcomes."
    title="Observation history" summary={<ObservationSummary summary={summary} days={days} onRetry={retrySummary} />}
    actions={<CsvExport request={{ assessment, dataset: "http-observations", query: exportFilters(query) }}
      enabled={result.status === "ready" && result.data.total > 0} current={!pending && !filterError} />}
    toolbar={<>
      <SearchInput label="Exact hostname" placeholder="Exact hostname" value={hostnameInput} maxLength={254} onChange={(value) => {
        setSelectedId(undefined)
        setHostnameInput(value)
      }} />
      <FilterDropdown label="Scheme" allLabel="All schemes" value={query.scheme ?? ""} onChange={(value) => updateQuery({ scheme: httpSchemes.find((scheme) => scheme === value) })}
        options={httpSchemes.map((value) => ({ value, label: value.toUpperCase() }))} />
      <FilterDropdown label="Reported outcome" allLabel="All outcomes" value={query.outcome ?? ""} onChange={(value) => updateQuery({ outcome: httpOutcomes.find((outcome) => outcome === value) })}
        options={httpOutcomes.map((value) => ({ value, label: outcomeLabels[value] }))} />
      <FilterDropdown label="Status family" allLabel="All status families" value={query.status_family ?? ""}
        onChange={(value) => updateQuery({ status_family: statusFamilies.find((family) => family === value) })}
        options={statusFamilies.map((value) => ({ value, label: value }))} />
      <SearchInput label="Exact HTTP status" placeholder="Exact status (e.g. 503)" value={statusInput} maxLength={3} onChange={(value) => {
        setSelectedId(undefined)
        setStatusInput(value)
      }} />
      <FilterDropdown label="TLS status" allLabel="All TLS states" value={query.tls_status ?? ""} onChange={(value) => updateQuery({ tls_status: tlsStatuses.find((status) => status === value) })}
        options={tlsStatuses.map((value) => ({ value, label: tlsLabels[value] }))} />
      <DateRangeFilter value={dates} onChange={(value) => {
        setDates(value)
        updateQuery({})
      }} />
    </>}
    drawer={selected && <DetailDrawer title={selected.hostname} subtitle="Observation details" onClose={() => setSelectedId(undefined)}>
      <DetailFields fields={[
        ["Observation", selected.observation_id], ["Assessment", assessment.assessment_id],
        ["Scope revision", <ScopeRevisionBadge revision={assessment.revision} />], ["Outcome", <Outcome value={selected.outcome} />],
        ["HTTP status", selected.http_status ?? notRecorded], ["Scheme / port", `${selected.scheme.toUpperCase()} / ${selected.port}`],
        ["Response time", duration(selected.metadata.response_time_ms)],
        ["TLS", tlsLabels[selected.tls_status]], ["TLS expiry (UTC)", selected.metadata.tls_expires_at ? formatTime(selected.metadata.tls_expires_at) : notRecorded],
        ["Final origin", selected.final_origin ?? notRecorded], ["Content type", selected.metadata.content_type ?? notRecorded],
        ["Source", selected.source ?? notRecorded],
        ["Observed (UTC)", formatTime(selected.observed_at)], ["Imported (UTC)", formatTime(selected.imported_at)],
        ["Reported error", selected.error_category?.replaceAll("_", " ") ?? notRecorded],
      ]} />
    </DetailDrawer>}
  >{inventory()}</EvidencePage>
}
