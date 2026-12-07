# AutoRecon Dashboard architecture

## Inspected implementation

`autorecon.storage.scope_review.ScopeReview` is the current SQLite repository. Normal construction resolves a local path and executes idempotent `CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS` statements. Its `read_only=True` path skips initialization, opens the configured file with SQLite URI `mode=ro`, and denies its write transactions. Connections are short-lived, use row objects, and enable foreign keys. Import and audit writes run together in an explicit write transaction. There is no versioned migration runner or schema version set by the application.

The Typer application lives in `autorecon/cli.py`. The import commands take an explicit `--scope-db` path and existing assessment UUID. The startup command prepares local logs and results. Settings use YAML plus environment and CLI overrides, with no database default for the dashboard to inherit. The dashboard will use its own startup settings and repository projection. Reuse pure validated models where appropriate while keeping web startup independent of the writer and CLI.

## Actual SQLite schema

Verified against SQLite 3.49.1 using the current initializer, one disposable assessment, and `table_info`, `foreign_key_list`, `index_list`, and `index_info`. The fixture used rollback journaling (`delete`) and `user_version=0`.

| Table | Columns and primary key | Foreign keys and relationships | Scope and sensitivity |
|---|---|---|---|
| `scope_revisions` | PK `(scope_id, revision)`. Text `scope_id, operator_id, approved_at, expires_at, reason, rules`. Integers `revision, previous_revision, acknowledged`. `previous_revision` is nullable for the first revision. `rules` is serialized JSON. | `(scope_id, previous_revision)` references `scope_revisions(scope_id, revision)`. One scope has multiple revisions. | Shared across assessments that reference it. High sensitivity because boundary rules and operator identity are private. |
| `scope_assessments` | PK `assessment_id` (text). Other columns `scope_id` (text), `revision` (integer). | `(scope_id, revision)` references the exact `scope_revisions` key. One assessment points to one revision. | Assessment-specific and directly pinned. Identifiers and ownership context are sensitive. |
| `hostname_findings` | Text `assessment_id, hostname, first_seen_at`. PK `(assessment_id, hostname)`. | `assessment_id` references `scope_assessments`. One row per accepted canonical hostname within an assessment. | Assessment-specific, with revision inherited through the binding. Hostnames can reveal internal infrastructure. |
| `hostname_observations` | Text `assessment_id, hostname, source, original_hostname, observed_at`. PK `(assessment_id, hostname, source, original_hostname)`. | `(assessment_id, hostname)` references `hostname_findings`. Multiple provenance rows can refer to one finding. | Assessment-specific, with inherited revision. Source labels and original spellings are potentially sensitive. |
| `http_observations` | PK `observation_id` (integer). Text `assessment_id, hostname, scheme, outcome, error_category, final_origin, observed_at, imported_at, source, metadata`. Integers `port, http_status`. Status, error category, and final origin are nullable. `metadata` is JSON. | `(assessment_id, hostname)` references `hostname_findings`. Multiple reported observations can refer to a hostname. Checks constrain scheme, port, and outcome. | Assessment-specific, with inherited revision. Hostnames, origins, provenance, and reported metadata can be sensitive; metadata is untrusted. |
| `audit_events` | PK `event_id` (integer, autoincrement). Text `occurred_at, kind, scope_id, assessment_id, reason`. Integers `revision, allowed, removed_count`. Scope and assessment references, allowed status, and cleanup count are nullable. | `assessment_id` references `scope_assessments`. `(scope_id, revision)` references `scope_revisions`. Some events are scope-level or global. | Mixed scope. Expose only explicitly assessment-bound events linked to the pinned revision. Decisions and timing may be sensitive even with raw evidence excluded. |

Four uniqueness indexes support the text and composite primary keys. The integer keys in `audit_events` and `http_observations` use SQLite rowids. Explicit secondary indexes are `audit_events_occurred_at(occurred_at)` and `http_observations_assessment_time(assessment_id, observed_at, observation_id)`. There is no assessment-specific audit index. Measure bounded audit queries on representative files before considering any future writer-side schema change. `sqlite_sequence` is an internal bookkeeping table outside the dashboard data model.

## D3 backend

- `autorecon/dashboard_api/main.py` owns the FastAPI factory, loopback launcher, HTTP guards, and redacted error handling. `config.py` validates launch settings.
- `routes.py` registers the seven GET operations. `schemas.py` defines the Pydantic query and response contracts.
- `database.py` opens and verifies select-only SQLite snapshots. `repository.py` owns scoped SELECTs, projections, and overview aggregations.
```mermaid
flowchart LR
    Browser["React dashboard in local browser"] -->|Assessment and evidence GETs| API["FastAPI routes on loopback"]
    API --> Services["Pydantic schemas and assessment views"]
    Services --> Reader["SELECT-only repository"]
    Reader -->|SQLite URI mode ro| Database["Existing AutoRecon SQLite file"]
    CLI["Existing AutoRecon CLI and scope repository"] -->|Existing writes| Database
```

The launch configuration pins a local database path. Startup checks readiness and each query opens a short read-only transaction in its own worker thread. Page counts and overview queries share that transaction. Compatibility checks use known tables, columns, and primary keys instead of `user_version`. Startup has no initializer, upgrade, or repair path. [Security controls](DASHBOARD_SECURITY.md)

## D4 Overview integration

`dashboard/src/services/` owns the loopback API address, GET requests, timeouts, user-safe errors, and runtime decoders. Every overview payload must match the selected assessment ID, scope ID, and pinned revision.

The `overviewAssessment` URL parameter preserves the selection across navigation and reload. A selection change cancels the previous request and hides its metrics while new data loads. Refresh reloads the assessment list and the selected overview. Evidence charts use the API's 7, 30, or 90 UTC day buckets. The selector uses short assessment IDs because the current API provides no assessment names or targets.

## D5 Hostnames integration

Overview and Hostnames share the actual assessment list and the `overviewAssessment` selection. Hostnames fetches accepted records by assessment ID and uses the API's scoped pagination, sorting, hostname search, exact source, decision, and observation-presence filters. Text filters are debounced. Filter and sort changes return the inventory to page one. Assessment changes clear the inventory view state and close the drawer.

The detail drawer loads provenance and reported HTTP evidence from the hostname detail route. The two sections paginate independently. Both responses are checked against the selected assessment ID, scope ID, and pinned revision before rendering. The Hostnames page explains that rejected imports live in audit evidence.

## D6 HTTP Observations integration

HTTP Observations shares the local assessment selector with Overview and Hostnames. The table and drawer use scoped pages from the existing observations route. They show stored outcomes, HTTP statuses, and the API's allowlisted timing and TLS fields. Exact hostname and status filters are debounced. Assessment changes clear the table, filters, and detail selection.

The daily chart uses `overview.daily_counts[].http_observations` for the UTC window selected in Overview. The outcome chart uses `overview.endpoint_outcomes`, which counts the latest reported outcome per hostname and scheme across the assessment. Neither chart uses table pagination or table filters. The observations page omits a status-family chart because the existing aggregate can undercount families with several distinct codes. It also omits a scheme distribution because the API has no assessment-wide count by scheme.

The date filter converts the selected start day to inclusive UTC midnight and the selected through day to exclusive midnight on the next day. The API fills a single missing bound with a 366-day window. Chart and table requests each have their own loading, error, and retry states.

## D7 Audit integration

All four dashboard pages share the same assessment selector. Audit loads pages from `GET /api/assessments/{assessment_id}/audit` and validates the assessment ID, scope ID, and pinned revision before rendering. Event type, decision, exact reason code, and UTC date range are server filters. Timestamp sorting and pagination use the same query. The scope revision shown beside the filters is fixed to the assessment's binding.

The audit drawer uses the selected row and its response context. A null decision is shown as `Unrecorded`. The API projects unknown stored kind and reason values as `unrecognized`, including empty stored values outside the allowlists. Target is shown as `Not recorded` in the drawer because the schema has no target field. The page exposes only retained, assessment-bound events. The Hostnames rejection link opens Audit with `hostname_import` and `denied` selected for the same assessment.

## Local launch

From the repository root on Windows, install the dashboard extra and start the backend with an existing assessment database.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dashboard]"
.\.venv\Scripts\python.exe -m autorecon.dashboard_api --database C:\path\to\assessment.sqlite3 --frontend-origin http://127.0.0.1:4172
```

In a second terminal, start the frontend and open `http://127.0.0.1:4172`.

```powershell
Set-Location dashboard
npm.cmd ci
npm.cmd run dev
```

The default API listener is `127.0.0.1:8765`. For a different backend port, pass `--port` to the backend and set `VITE_API_BASE_URL` to the matching `http://127.0.0.1:<port>` before starting Vite or building the bundle. For the production preview, run `npm.cmd run build` and `npm.cmd run preview`, and start the backend with the exact preview origin `http://127.0.0.1:4173`. The API can start without a database selection and reports that state through `/api/health`.

## Presentation queries

| Screen projection | Actual data and join |
|---|---|
| Assessment selector | `scope_assessments` joined to `scope_revisions` on both `scope_id` and `revision`. Recorded start is derived from the retained allowed `assessment_acknowledged` event for that same binding. |
| Overview tiles and charts | Count unique findings in `hostname_findings`, status families in `http_observations.http_status`, and retained decisions in `audit_events` for the assessment and revision. Count distinct `hostname` per `source` from `hostname_observations`. Use `first_seen_at`, `observed_at`, or `occurred_at` for the corresponding UTC series. |
| Hostname detail | Find the accepted hostname in `hostname_findings`, then join provenance and HTTP records on both assessment ID and canonical hostname. Scope context comes from the assessment binding. |
| HTTP detail and TLS filter | Read `http_observations` by assessment. Use `scheme`, `http_status`, and `outcome` directly. Validate only approved metadata keys. Use the same TLS projection for filtering and display. |
| Audit and hostname rejection decisions | Read `audit_events` by assessment ID, scope ID, and pinned revision. A hostname rejection is `kind=hostname_import` and `allowed=0`. The event schema has no target or hostname key. |

The application derives these projections in read transactions. Keep count queries separate from joins that expand provenance or observation rows. [API contract](DASHBOARD_API.md) · [Interface specification](DASHBOARD_DESIGN.md)
