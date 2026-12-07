import type { AssessmentSummary, AuditEvent, HostnameDetail, HostnameSummary, HTTPObservation, OverviewResponse } from "../services/contracts"

const approved_at = "2026-06-01T00:00:00Z"
const expires_at = "2026-08-01T00:00:00Z"
export const firstAssessment: AssessmentSummary = {
  assessment_id: "11111111-0000-4000-8000-000000000001",
  scope_id: "00000000-0000-4000-8000-000000000001", revision: 2,
  approved_at, expires_at, scope_status: "active", assessment_started_at: approved_at,
}
export const secondAssessment: AssessmentSummary = {
  ...firstAssessment, assessment_id: "22222222-0000-4000-8000-000000000002", revision: 7,
}

export function assessmentPage(items = [firstAssessment, secondAssessment]) {
  return { items, page: 1, page_size: 100, total: items.length }
}

export function overviewFixture(assessment = firstAssessment): OverviewResponse {
  return {
    assessment_id: assessment.assessment_id, scope_id: assessment.scope_id, revision: assessment.revision,
    assessment,
    scope: { pinned: { revision: assessment.revision, approved_at, expires_at, reason: "initial_approval" } },
    totals: { accepted_hostnames: 18, hostname_rejection_decisions: 3, http_observations: 3, hostnames_with_http: 2, hostnames_without_http: 16, audit_events: 1 },
    http_response_counts: { "1xx": 0, "2xx": 0, "3xx": 0, "4xx": 1, "5xx": 1 },
    endpoint_outcomes: { reachable: 2, unreachable: 1, failed: 0 },
    hostname_sources: [{ source: "fixture", hostname_count: 18 }],
    daily_counts: [{ date: "2026-06-01", hostnames_first_seen: 18, http_observations: 3, audit_events: 1 }],
    recent_audit: [{ event_id: 1, occurred_at: approved_at, kind: "hostname_import", allowed: false, reason: "outside_parent_domain" }],
  }
}

export function hostnameRow(hostname = "api.example.test", count = 0): HostnameSummary {
  return { hostname, first_seen_at: approved_at, sources_preview: ["inventory"], source_count: 1,
    provenance_count: 1, http_observation_count: count, latest_http_observed_at: count ? approved_at : null,
    validation_decision: "accepted" }
}

export function hostnamePage(assessment = firstAssessment, items = [hostnameRow()], page = 1, page_size = 25, total = items.length) {
  return { assessment_id: assessment.assessment_id, scope_id: assessment.scope_id, revision: assessment.revision,
    items, page, page_size, total }
}

export function hostnameDetail(assessment = firstAssessment, row = hostnameRow()): HostnameDetail {
  const reports: HostnameDetail["observations"]["items"] = [
    { observation_id: 1, hostname: row.hostname, scheme: "https", outcome: "reachable", http_status: 403, observed_at: approved_at },
    { observation_id: 2, hostname: row.hostname, scheme: "https", outcome: "reachable", http_status: 503, observed_at: approved_at },
    { observation_id: 3, hostname: row.hostname, scheme: "http", outcome: "unreachable", http_status: null, observed_at: approved_at },
  ]
  const observations = reports.slice(0, row.http_observation_count)
  return { assessment_id: assessment.assessment_id, scope_id: assessment.scope_id, revision: assessment.revision,
    hostname: row, provenance: { page: 1, page_size: 5, total: 1,
      items: [{ source: "inventory", original_hostname: "API.Example.Test.", observed_at: approved_at }] },
    observations: { page: 1, page_size: 5, total: observations.length, items: observations } }
}

export function observationRow(overrides: Partial<HTTPObservation> = {}): HTTPObservation {
  return {
    observation_id: 1, hostname: "api.example.test", scheme: "https", port: 443, outcome: "reachable", http_status: 403,
    error_category: null, final_origin: "https://api.example.test:443", source: "inventory", tls_status: "unknown",
    observed_at: approved_at, imported_at: approved_at,
    metadata: { content_type: "text/html", response_time_ms: 12.5, tls_valid: null, tls_expires_at: null },
    ...overrides,
  }
}

export function observationPage(assessment = firstAssessment, items = [observationRow()], page = 1, page_size = 25, total = items.length) {
  return { assessment_id: assessment.assessment_id, scope_id: assessment.scope_id, revision: assessment.revision,
    items, page, page_size, total }
}

export function auditEvent(overrides: Partial<AuditEvent> = {}): AuditEvent {
  return { event_id: 1, occurred_at: approved_at, kind: "hostname_import", allowed: false, reason: "outside_parent_domain", ...overrides }
}

export function auditPage(assessment = firstAssessment, items = [auditEvent()], page = 1, page_size = 25, total = items.length) {
  return { assessment_id: assessment.assessment_id, scope_id: assessment.scope_id, revision: assessment.revision,
    items, page, page_size, total }
}
