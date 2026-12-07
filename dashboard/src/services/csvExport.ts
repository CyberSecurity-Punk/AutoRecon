import { dashboardClient, DashboardApiError } from "./client"
import type { AssessmentSummary, AuditQuery, HostnameQuery, ObservationQuery } from "./contracts"

export type ExportRequest = { assessment: AssessmentSummary } & (
  | { dataset: "hostnames"; query: Omit<HostnameQuery, "page" | "page_size"> }
  | { dataset: "http-observations"; query: Omit<ObservationQuery, "page" | "page_size"> }
  | { dataset: "audit"; query: Omit<AuditQuery, "page" | "page_size"> }
)

type Cell = string | number | boolean | null
type ScopeContext = Pick<AssessmentSummary, "assessment_id" | "scope_id" | "revision">
type Page<T> = ScopeContext & { page: number; page_size: number; total: number; items: T[] }
type Progress = { phase: "Reading" | "Checking"; page: number; pages: number }

const pageSize = 100
const maxPages = 10000
const metadata = ["assessment_id", "scope_revision"]
const formulaPrefix = /^[\s\p{Cc}\p{Cf}]*[=+\-@＝＋－＠]/u
const spreadsheetControl = /^[\p{Z}\p{Cf}\p{Cc}]*[\t\r\n]/u

export function exportFilters<T extends { page: number; page_size: number }>(query: T): Omit<T, "page" | "page_size"> {
  const { page: _page, page_size: _size, ...filters } = query
  return filters
}

export function csvLine(fields: readonly Cell[]) {
  return fields.map((value) => {
    if (value === null) return '""'
    const text = String(value)
    const safe = typeof value === "string" && (formulaPrefix.test(text) || spreadsheetControl.test(text)) ? `'${text}` : text
    return `"${safe.replaceAll('"', '""')}"`
  }).join(",") + "\r\n"
}

function utcTimestamp(value: string | null): string | null {
  if (value === null) return null
  const fraction = /T\d{2}:\d{2}:\d{2}(\.\d+)(?:Z|[+-]\d{2}:\d{2})$/.exec(value)?.[1] ?? ""
  return new Date(value).toISOString().replace(/\.\d{3}Z$/, `${fraction}Z`)
}

class CsvExportError extends Error {}

export function exportErrorMessage(error: unknown) {
  if (error instanceof CsvExportError || error instanceof DashboardApiError) return error.message
  return "The browser could not create the CSV file."
}

type ExportPage<T> = {
  read: (page: number, pageSize: number, signal: AbortSignal) => Promise<Page<T>>
  headers: readonly string[]
  fields: (row: T) => readonly Cell[]
  id: (row: T) => string | number
}

async function collectCsv<T>(
  scope: ScopeContext, dataset: ExportPage<T>, signal: AbortSignal, onProgress: (progress: Progress) => void,
) {
  const changed = () => new CsvExportError("The records changed during export. Retry after imports or audit cleanup finish.")
  async function readPage(page: number) {
    signal.throwIfAborted()
    const result = await dataset.read(page, pageSize, signal)
    signal.throwIfAborted()
    if (result.assessment_id !== scope.assessment_id || result.scope_id !== scope.scope_id || result.revision !== scope.revision) {
      throw new CsvExportError("The export response did not match the selected assessment and pinned revision.")
    }
    if (result.page !== page || result.page_size !== pageSize || !Number.isSafeInteger(result.total) || result.total < 0 ||
        result.items.length !== Math.max(0, Math.min(pageSize, result.total - (page - 1) * pageSize))) throw changed()
    return result
  }

  const first = await readPage(1)
  const { total } = first
  if (total === 0) throw new CsvExportError("No records match the current filters.")
  const pages = Math.ceil(total / pageSize)
  if (pages > maxPages) throw new CsvExportError("These results exceed the API’s paging limit. Narrow the filters and try again.")
  const chunks: string[] = []
  const ids = new Set<string | number>()
  const serialize = (rows: T[]) => rows.map((row) => csvLine([scope.assessment_id, scope.revision, ...dataset.fields(row)])).join("")

  for (let page = 1; page <= pages; page++) {
    onProgress({ phase: "Reading", page, pages })
    const result = page === 1 ? first : await readPage(page)
    if (result.total !== total) throw changed()
    for (const item of result.items) {
      const id = dataset.id(item)
      if (ids.has(id)) throw changed()
      ids.add(id)
    }
    chunks.push(serialize(result.items))
  }
  if (ids.size !== total) throw changed()

  // Verify in reverse so each page is observed on both sides of the final collection read.
  // The normal writer appends evidence and can remove audit events without reusing their IDs.
  if (pages > 1) {
    for (let page = pages; page >= 1; page--) {
      onProgress({ phase: "Checking", page, pages })
      const result = await readPage(page)
      if (result.total !== total || serialize(result.items) !== chunks[page - 1]) throw changed()
    }
  }
  signal.throwIfAborted()
  return { blob: new Blob(["\uFEFF", csvLine([...metadata, ...dataset.headers]), ...chunks], { type: "text/csv;charset=utf-8" }), total }
}

export async function createCsvExport(
  request: ExportRequest, signal: AbortSignal, onProgress: (progress: Progress) => void,
) {
  const { assessment, dataset } = request
  if (dataset === "hostnames") {
    return collectCsv(assessment, {
      read: (page, page_size, current) => dashboardClient.hostnames(assessment, { ...request.query, page, page_size }, current),
      headers: ["hostname", "first_seen_at_utc", "validation_decision", "source_count", "provenance_count",
        "http_observation_count", "latest_http_observed_at_utc"],
      id: (row) => row.hostname,
      fields: (row) => [row.hostname, utcTimestamp(row.first_seen_at), row.validation_decision, row.source_count,
        row.provenance_count, row.http_observation_count, utcTimestamp(row.latest_http_observed_at)],
    }, signal, onProgress)
  }
  if (dataset === "http-observations") {
    return collectCsv(assessment, {
      read: (page, page_size, current) => dashboardClient.observations(assessment, { ...request.query, page, page_size }, current),
      headers: ["observation_id", "hostname", "scheme", "port", "http_status", "outcome", "response_time_ms",
        "tls_status", "tls_expires_at_utc", "observed_at_utc", "imported_at_utc"],
      id: (row) => row.observation_id,
      fields: (row) => [row.observation_id, row.hostname, row.scheme, row.port, row.http_status, row.outcome,
        row.metadata.response_time_ms, row.tls_status, utcTimestamp(row.metadata.tls_expires_at),
        utcTimestamp(row.observed_at), utcTimestamp(row.imported_at)],
    }, signal, onProgress)
  }
  return collectCsv(assessment, {
    read: (page, page_size, current) => dashboardClient.audit(assessment, { ...request.query, page, page_size }, current),
    headers: ["event_id", "occurred_at_utc", "kind", "allowed", "reason"],
    id: (row) => row.event_id,
    fields: (row) => [row.event_id, utcTimestamp(row.occurred_at), row.kind === "unrecognized" ? null : row.kind,
      row.allowed, row.reason === "unrecognized" ? null : row.reason],
  }, signal, onProgress)
}

export function saveCsv(blob: Blob, filename: string) {
  const location = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = location
  link.download = filename
  link.hidden = true
  document.body.append(link)
  try {
    link.click()
  } finally {
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(location), 0)
  }
}
