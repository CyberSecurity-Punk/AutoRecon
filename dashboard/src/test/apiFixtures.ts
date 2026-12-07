import type { AssessmentSummary, OverviewResponse } from "../services/contracts"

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
