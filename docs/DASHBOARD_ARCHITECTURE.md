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

## Proposed backend

- `autorecon/dashboard_api/main.py` will own the FastAPI application factory, local startup settings, HTTP protections, and built frontend assets.
- `routes/` will define only the approved GET operations. `schemas/` will define Pydantic requests and explicit response projections.
- `services/` will assemble assessment views, scope status, and chart metrics. `database/` will hold the read-only connection factory and narrowly scoped SELECT queries.
- `dashboard/` will contain the React, TypeScript, and Vite frontend. No existing CLI modules move. Package dashboard dependencies separately when implementation is approved.

```mermaid
flowchart LR
    Browser["React and Recharts in local browser"] -->|Same-origin GET| API["FastAPI routes on loopback"]
    API --> Services["Pydantic schemas and assessment views"]
    Services --> Reader["SELECT-only repository"]
    Reader -->|SQLite URI mode ro| Database["Existing AutoRecon SQLite file"]
    CLI["Existing AutoRecon CLI and scope repository"] -->|Existing writes| Database
```

Choose and resolve the database path at launch. Open a short read-only connection per query unit, using one read transaction for related overview queries or page counts. Check compatibility through known tables, columns, and keys instead of relying on `user_version`. Fail with a redacted compatibility error when an older database lacks required schema. Existing databases may lack tables from newer writers. Dashboard startup has no initializer, upgrade, or repair path. [Security controls](DASHBOARD_SECURITY.md)

## Presentation queries

| Screen projection | Actual data and join |
|---|---|
| Assessment selector | `scope_assessments` joined to `scope_revisions` on both `scope_id` and `revision`. Recorded start is derived from the retained allowed `assessment_acknowledged` event for that same binding. |
| Overview tiles and charts | Count unique findings in `hostname_findings`, status families in `http_observations.http_status`, and retained decisions in `audit_events` for the assessment and revision. Count distinct `hostname` per `source` from `hostname_observations`. Use `first_seen_at`, `observed_at`, or `occurred_at` for the corresponding UTC series. |
| Hostname detail | Find the accepted hostname in `hostname_findings`, then join provenance and HTTP records on both assessment ID and canonical hostname. Scope context comes from the assessment binding. |
| HTTP detail and TLS filter | Read `http_observations` by assessment. Use `scheme`, `http_status`, and `outcome` directly. Validate only approved metadata keys. Use the same TLS projection for filtering and display. |
| Audit and hostname rejection decisions | Read `audit_events` by assessment ID, scope ID, and pinned revision. A hostname rejection is `kind=hostname_import` and `allowed=0`. The event schema has no target or hostname key. |

The application derives these projections in read transactions. Keep count queries separate from joins that expand provenance or observation rows. [API contract](DASHBOARD_API.md) · [Interface specification](DASHBOARD_DESIGN.md)
