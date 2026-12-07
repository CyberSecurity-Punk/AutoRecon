export type HttpOutcome = "reachable" | "unreachable" | "failed"

export interface HostnameRecord {
  hostname: string
  original: string
  sources: string[]
  firstSeen: string
}

export interface HttpObservation {
  id: string
  hostname: string
  scheme: "http" | "https"
  outcome: HttpOutcome
  status: number | null
  time: string
  duration: number | null
  tls: "valid" | "invalid" | "unknown" | "not_applicable"
  source: string
  reason?: string
}

export interface AuditEvent {
  id: string
  kind: "Hostname import" | "HTTP import" | "Authorization"
  decision: "Allowed" | "Denied" | "Unrecorded"
  time: string
  reason: string
}

export interface PreviewAssessment {
  id: string
  name: string
  revision: number
  hostnames: HostnameRecord[]
  observations: HttpObservation[]
  audit: AuditEvent[]
}

export const outcomeLabels: Record<HttpOutcome, string> = {
  reachable: "Reported reachable",
  unreachable: "Reported unreachable",
  failed: "Failed",
}

export const tlsLabels: Record<HttpObservation["tls"], string> = {
  valid: "Reported valid",
  invalid: "Reported invalid",
  unknown: "Not recorded",
  not_applicable: "TLS not applicable",
}

const date = (day: number, time = "10:00") => `2026-12-${String(day).padStart(2, "0")}T${time}:00Z`

const primaryHostnames: HostnameRecord[] = [
  { hostname: "api.example.test", original: "API.example.test.", sources: ["Inventory", "Review notes"], firstSeen: date(1) },
  { hostname: "assets.example.test", original: "assets.example.test", sources: ["Inventory"], firstSeen: date(2) },
  { hostname: "auth.example.test", original: "Auth.example.test.", sources: ["Inventory"], firstSeen: date(2) },
  { hostname: "cdn.example.test", original: "cdn.example.test", sources: ["Inventory"], firstSeen: date(3) },
  { hostname: "docs.example.test", original: "docs.example.test", sources: ["Review notes"], firstSeen: date(4) },
  { hostname: "portal.example.test", original: "portal.example.test", sources: ["Inventory"], firstSeen: date(5) },
  { hostname: "staging.example.test", original: "staging.example.test", sources: ["Review notes"], firstSeen: date(6) },
  { hostname: "status.example.test", original: "status.example.test", sources: ["Inventory"], firstSeen: date(6) },
  { hostname: "www.example.test", original: "www.example.test", sources: ["Inventory"], firstSeen: date(7) },
]

const primaryObservations: HttpObservation[] = [
  { id: "http-08", hostname: "www.example.test", scheme: "https", outcome: "reachable", status: 200, time: date(7, "10:11"), duration: 118, tls: "valid", source: "Inventory" },
  { id: "http-07", hostname: "status.example.test", scheme: "https", outcome: "unreachable", status: null, time: date(7, "10:10"), duration: null, tls: "unknown", source: "Inventory", reason: "Connection refused" },
  { id: "http-06", hostname: "portal.example.test", scheme: "http", outcome: "reachable", status: 302, time: date(6, "13:01"), duration: 76, tls: "not_applicable", source: "Inventory" },
  { id: "http-05", hostname: "auth.example.test", scheme: "https", outcome: "reachable", status: 403, time: date(6, "12:01"), duration: 142, tls: "valid", source: "Inventory" },
  { id: "http-04", hostname: "api.example.test", scheme: "https", outcome: "reachable", status: 503, time: date(5, "12:01"), duration: 204, tls: "valid", source: "Review notes" },
  { id: "http-03", hostname: "cdn.example.test", scheme: "https", outcome: "reachable", status: 200, time: date(4), duration: 89, tls: "valid", source: "Inventory" },
  { id: "http-02", hostname: "docs.example.test", scheme: "https", outcome: "failed", status: null, time: date(4, "09:48"), duration: null, tls: "invalid", source: "Review notes", reason: "Reported TLS error" },
  { id: "http-01", hostname: "api.example.test", scheme: "https", outcome: "reachable", status: 200, time: date(2), duration: 130, tls: "valid", source: "Inventory" },
]

export const previewAssessments: PreviewAssessment[] = [
  {
    id: "sample-01",
    name: "Example workspace",
    revision: 3,
    hostnames: primaryHostnames,
    observations: primaryObservations,
    audit: [
      { id: "audit-06", kind: "HTTP import", decision: "Allowed", time: date(7, "10:18"), reason: "Reported response accepted" },
      { id: "audit-05", kind: "Hostname import", decision: "Denied", time: date(7, "09:52"), reason: "Hostname outside pinned scope" },
      { id: "audit-04", kind: "Hostname import", decision: "Allowed", time: date(6, "16:08"), reason: "Hostname accepted" },
      { id: "audit-03", kind: "HTTP import", decision: "Denied", time: date(6, "15:16"), reason: "Peer evidence did not match" },
      { id: "audit-02", kind: "Hostname import", decision: "Allowed", time: date(2), reason: "Hostname accepted" },
      { id: "audit-01", kind: "Authorization", decision: "Allowed", time: date(1, "09:00"), reason: "Assessment acknowledged" },
    ],
  },
  {
    id: "sample-02",
    name: "Archived sample",
    revision: 1,
    hostnames: [{ hostname: "archive.example.test", original: "archive.example.test", sources: ["Inventory"], firstSeen: date(3) }],
    observations: [],
    audit: [{ id: "archive-audit-01", kind: "Hostname import", decision: "Allowed", time: date(3), reason: "Hostname accepted" }],
  },
]

const dateFormatter = new Intl.DateTimeFormat("en-GB", {
  month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
})
const timeFormatter = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "UTC",
})
export const formatDate = (value: string) => dateFormatter.format(new Date(value))
export const formatTime = (value: string) => timeFormatter.format(new Date(value))
