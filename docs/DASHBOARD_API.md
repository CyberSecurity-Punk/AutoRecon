# AutoRecon Dashboard API contract

## Common contract

All application routes use GET on the dashboard's loopback origin. All assessment routes take a canonical UUID. Resolve the requested assessment to `(scope_id, revision)` once in the read transaction. Query findings and HTTP observations by `assessment_id`, with both `assessment_id` and `hostname` for hostname-specific joins. Filter audit rows by assessment ID, scope ID, and pinned revision. Include `assessment_id`, `scope_id`, and `revision` on every assessment-specific response. The caller cannot override the revision or choose a file through the API.

Paginated responses contain `items`, `page`, `page_size`, and `total`. Defaults are page 1 and 25 records. Cap page size at 100 and page at 10,000. Sortable list endpoints accept `sort` from the listed keys and `direction` of `asc` or `desc`. Use stable tie-breakers. Compute the page and count in the same short read transaction. Independent page requests can reflect new CLI imports or audit cleanup. Dates are UTC ISO 8601 strings. Time filters use inclusive `from` and exclusive `to`. Ranges must span at most 366 days. With a single bound, the API sets a 366-day window starting at `from` or ending at `to`. Counts are nonnegative integers. Validate enum filters, ranges, dates, and canonical hostnames with Pydantic. Treat `q` as a literal case-insensitive hostname substring and cap it at 253 characters.

| Endpoint | Filters and ordering | Response |
|---|---|---|
| `GET /api/health` | No parameters. | `{status, database_status, read_only, api_version}`. Status is `ok` or `unavailable`. Database status is `ready`, `not_configured`, `unavailable`, or `incompatible`. Read-only is always true. Return 200 for ready and 503 otherwise with this same safe shape. |
| `GET /api/assessments` | `page`, `page_size`, optional `scope_status`. Sort by scope approval time or expiry and tie-break by assessment ID. Default to approval time descending. | Page of `AssessmentSummary` items. |
| `GET /api/assessments/{assessment_id}/overview` | Optional `days` in `7, 30, 90`, default 30. Applies to daily series. | `Overview` containing assessment, scope, totals, response families, source counts, daily counts, endpoint outcomes, and up to 10 recent audit events. |
| `GET /api/assessments/{assessment_id}/hostnames` | `q`, exact `source`, optional `has_observation`, and `decision` of `accepted` or `rejected`. Sort by canonical `hostname` or `first_seen_at` with hostname as the tie-breaker. Default hostname ascending. | Scoped page of `HostnameSummary` items. The source filter tests whether matching provenance exists and keeps one row per hostname. The rejected filter yields an empty inventory. |
| `GET /api/assessments/{assessment_id}/observations` | Exact canonical `hostname`; optional `scheme` of `http` or `https`; `outcome` of `reachable`, `unreachable`, or `failed`; `status_family` of `1xx` through `5xx`; `http_status` of 100–599; `tls_status` of `valid`, `invalid`, `unknown`, or `not_applicable`; and `from` and `to`. Sort by `observed_at`, `hostname`, or `http_status`, with observation ID as tie-breaker. Default observation time descending, null status sorted last. | Scoped page of `HTTPObservation` items. |
| `GET /api/assessments/{assessment_id}/audit` | Optional allowlisted `kind` and `reason`, `decision` of `allowed`, `denied`, or `unrecorded`, pinned `revision`, and `from` and `to`. Sort by `occurred_at` with event ID as tie-breaker. Default most recent first. | Scoped page of `AuditEvent` items. A revision different from the assessment's pinned revision returns 404. Global cleanup and other unbound events are absent. |
| `GET /api/assessments/{assessment_id}/hostnames/{hostname}` | Exact canonical hostname. Independent `provenance_page` and `observation_page`, shared `page_size`. Provenance newest first with source and original spelling as tie-breakers; HTTP newest first with observation ID as tie-breaker. | Scoped `HostnameSummary` plus a provenance page and an HTTP observations page. |

## Response projections

| Schema | Fields |
|---|---|
| `AssessmentSummary` | `assessment_id`, `scope_id`, `revision`, `approved_at`, `expires_at`, and `scope_status` of `active`, `not_yet_valid`, or `expired`. `assessment_started_at` is nullable and derived only from a retained `assessment_acknowledged` event for the same binding. The current schema provides no `target`, workflow `status`, or `created_at`; their values are null. |
| `ScopeDetails` | Pinned revision's approval and expiry, acknowledgement flag, reason, and validated domain, address-range, exclusion, and approved-origin rules. Prior revision summaries expose revision number, approval and expiry times, and reason. Limit history to 20 revisions up to and including the pinned revision and return the count within that boundary. |
| `Overview` | `assessment` and `scope` objects, `totals` with `accepted_hostnames`, `hostname_rejection_decisions`, `http_observations`, `hostnames_with_http`, `hostnames_without_http`, and `audit_events`; `http_response_counts` keyed by `1xx` through `5xx`; `hostname_sources` of up to 8 `{source, hostname_count}` entries; `endpoint_outcomes` keyed by stored outcome; `daily_counts` entries of `{date, hostnames_first_seen, http_observations, audit_events}`; and `recent_audit` entries. |
| `HostnameSummary` | Canonical `hostname`, `first_seen_at`, distinct `source_count`, `sources_preview` of up to 3 source labels in ascending order, `provenance_count` for all provenance rows, `http_observation_count`, nullable `latest_http_observed_at`, and `validation_decision` of `accepted`. |
| `HostnameProvenance` | `source`, `original_hostname`, and `observed_at`, displayed as reported text. |
| `HostnameDetail` | Scoped `hostname` summary, `provenance` and `observations` pages. `rejection_reason` and `related_audit_events` are null because details contain accepted evidence and the schema has no hostname-to-audit linkage. |
| `HTTPObservation` | `observation_id`, `hostname`, `scheme`, `port`, `outcome`, nullable `http_status`, `error_category`, `final_origin`, `observed_at`, `imported_at`, `source`, and `tls_status`. Nested metadata exposes nullable `content_type` as media type only, `tls_valid`, `tls_expires_at`, and `response_time_ms`. Free-form title and server values are excluded by default. |
| `AuditEvent` | `event_id`, `occurred_at`, `kind`, nullable boolean `allowed`, and `reason`. Map null decisions to `unrecorded` in the UI. The API projects stored kind and reason values outside their allowlists to `unrecognized`. Reason filtering matches exact allowlisted codes. |
| `Error` | `{error: {code, message}}`. Return 404 for unknown assessments or hostnames within them, 422 for invalid input, and 503 for unusable data. Redact user input from validation errors and suppress SQL, paths, and stack traces. |

## Overview semantics

Aggregate counts across the selected assessment independently of pagination. Count unique accepted hostnames and classify each as having at least one imported HTTP observation or having none. For the reported-outcome chart, use the latest row per hostname and scheme, ordered by `observed_at` and then `observation_id`. Label it as endpoint outcomes. Count all retained HTTP rows separately from endpoint outcomes because imports append records.

Response families use non-null HTTP status codes independently of the latest-endpoint counts. The current repository groups by exact HTTP status and assigns each count to its family bucket. Where several distinct codes share a family, one count overwrites the others. The D4 Overview labels this limitation next to the backend's counts. The total HTTP observation count includes all rows. Hostname rejection decisions come from retained, assessment-bound `hostname_import` events with `allowed=0`. Source distribution counts distinct hostnames per stored source label from `hostname_observations`, sorted by count descending, then source ascending. A hostname reported by multiple sources contributes once to each source.

Use the assessment-wide observation count on each hostname, independent of observation filters and pagination, to display `No observation` when that count is zero. Preserve the stored outcome and the exact status of reported HTTP responses, including 403 and 503. Use the pinned revision from the response context when labeling each finding.

Bucket accepted hostnames by `first_seen_at`, HTTP rows by `observed_at`, and retained audit events by `occurred_at`, in UTC. Report zero counts where there are no rows in a bucket. Keep the distinction between days with zero recorded evidence and days with confirmed coverage. The audit feed covers retained events only.

## Filter and display boundaries

- Apply HTTP family and exact status filters together when supplied. A null HTTP status matches neither. Derive `tls_status` from scheme and validated `metadata.tls_valid`: HTTP gives `not_applicable`; HTTPS gives `valid`, `invalid`, or `unknown` for true, false, or missing. Use the same derivation for filtering, page counts, and response rows. Guard malformed metadata before extracting optional fields. Certificate expiry remains a separate reported value.
- The Hostnames endpoint returns accepted inventory rows. The rejection view uses the Audit endpoint with `kind=hostname_import` and `decision=denied`. Audit events carry the assessment and revision, while the current schema stores no event-to-hostname identifier.
- The pinned revision is a fixed context value on every assessment route. The optional audit revision filter can confirm the pinned value. It cannot switch revisions.
- Explicit time windows allow at most 366 days. With only one endpoint provided, the API fills the other endpoint 366 days away. Omitting both leaves history unfiltered and paginated.

## Implementation constraints

The repository binds values as SQL parameters and maps sort keys to fixed fragments. Responses omit database paths, operator IDs, raw JSON blobs, and sensitive request data. Overview, Hostnames, HTTP Observations, and Audit use the assessment list and their respective GET contracts with credential-free loopback requests. They reject responses with a different scope context and discard stale responses on assessment changes. [Read-only and privacy controls](DASHBOARD_SECURITY.md)
