type Decoder<T> = (value: unknown) => T

export const isAssessmentId = (value: string) => /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(value)

function invalid(): never {
  throw new TypeError("Invalid dashboard response")
}

function object<S extends Record<string, Decoder<unknown>>>(shape: S): Decoder<{ [K in keyof S]: ReturnType<S[K]> }> {
  return (value) => {
    if (!value || typeof value !== "object" || Array.isArray(value)) return invalid()
    const input = value as Record<string, unknown>
    return Object.fromEntries(Object.entries(shape).map(([key, decode]) => [key, decode(input[key])])) as { [K in keyof S]: ReturnType<S[K]> }
  }
}

const array = <T>(decode: Decoder<T>): Decoder<T[]> => (value) =>
  Array.isArray(value) ? value.map(decode) : invalid()
const nullable = <T>(decode: Decoder<T>): Decoder<T | null> => (value) =>
  value === null ? null : decode(value)
const string: Decoder<string> = (value) => typeof value === "string" ? value : invalid()
const boolean: Decoder<boolean> = (value) => typeof value === "boolean" ? value : invalid()
const count: Decoder<number> = (value) =>
  typeof value === "number" && Number.isSafeInteger(value) && value >= 0 ? value : invalid()
const positive: Decoder<number> = (value) => count(value) > 0 ? Number(value) : invalid()
const uuid: Decoder<string> = (value) => typeof value === "string" && isAssessmentId(value) ? value : invalid()
const timestamp: Decoder<string> = (value) =>
  typeof value === "string" && /T.*(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value)) ? value : invalid()
const day: Decoder<string> = (value) => {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return invalid()
  const date = new Date(value)
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value ? value : invalid()
}

const context = { assessment_id: uuid, scope_id: uuid, revision: positive }
const scopeStatus: Decoder<"active" | "not_yet_valid" | "expired"> = (value) =>
  value === "active" || value === "not_yet_valid" || value === "expired" ? value : invalid()
const assessment = object({
  ...context,
  approved_at: timestamp,
  expires_at: timestamp,
  scope_status: scopeStatus,
  assessment_started_at: nullable(timestamp),
})

// Decode the fields used by this page. D3 also returns scope history and rules for later views.
export const decodeAssessmentPage = object({
  items: array(assessment), page: positive, page_size: positive, total: count,
})
export const decodeOverview = object({
  ...context,
  assessment,
  scope: object({ pinned: object({ revision: positive, approved_at: timestamp, expires_at: timestamp, reason: string }) }),
  totals: object({
    accepted_hostnames: count, hostname_rejection_decisions: count, http_observations: count,
    hostnames_with_http: count, hostnames_without_http: count, audit_events: count,
  }),
  http_response_counts: object({ "1xx": count, "2xx": count, "3xx": count, "4xx": count, "5xx": count }),
  endpoint_outcomes: object({ reachable: count, unreachable: count, failed: count }),
  hostname_sources: array(object({ source: string, hostname_count: count })),
  daily_counts: array(object({ date: day, hostnames_first_seen: count, http_observations: count, audit_events: count })),
  recent_audit: array(object({ event_id: positive, occurred_at: timestamp, kind: string, allowed: nullable(boolean), reason: string })),
})

export type AssessmentSummary = ReturnType<typeof assessment>
export type OverviewResponse = ReturnType<typeof decodeOverview>
export type OverviewDays = 7 | 30 | 90
