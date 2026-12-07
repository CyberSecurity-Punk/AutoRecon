# Proposed SQLite data model

Phase 3 uses a local SQLite store for offline scope review. The wider assessment repository, migrations, and reporting storage remain planned for Phase 9 and later.

## Phase 3 scope review storage

| Table | Stored data |
|---|---|
| `scope_revisions` | Scope UUID and revision number form the primary key. Each revision points to its predecessor and records the operator UUID, approval and expiry times, acknowledgement, reason code, and normalized boundaries. |
| `scope_assessments` | Assessment UUID and a required reference to the approved scope revision. Existing bindings stay fixed when a new revision is approved. |
| `audit_events` | Event ID, UTC timestamp, kind, optional scope and assessment references, decision, reason code, and optional cleanup count. Index timestamps for retention. Raw evidence is excluded. |

Approval and revision writes are transactional with their audit events. Retention defaults to 90 days. Explicit cleanup deletes only older audit events, returns the affected count, and writes its audit entry in the deletion transaction. It preserves scope revisions and assessment bindings.

## Proposed general assessment tables and relationships

| Table | Primary key and relationships | Important fields and indexes |
|---|---|---|
| `scans` | `scan_id` | Created, started, and finished timestamps, state, effective settings snapshot with sensitive values excluded, and a reference to the existing scope revision key. Index creation time for history. |
| `targets` | `target_id`, foreign key to `scans` | Target type, normalized value, and scope disposition. Unique on scan, type, and normalized value. |
| `subdomains` | `subdomain_id`, foreign key to `targets` | Normalized DNS name. Unique on target and name. |
| `hosts` | `host_id`, foreign key to `scans` | Canonical address and family. Unique on scan, address family, and address. |
| `ports` | `port_id`, foreign key to `hosts` | Transport protocol and port number. Unique on host, protocol, and port number. Port state belongs to observations. |
| `services` | `service_id`, foreign key to `ports` | Normalized service identity. Keep labels that are inferred distinguishable from confirmed labels. |
| `web_endpoints` | `endpoint_id`, foreign key to `scans` | Normalized scheme, authority host, and port. Unique on scan and origin. Different sites on the same IP remain distinct. |
| `discovered_paths` | `path_id`, foreign key to `web_endpoints` | Normalized path without credentials or sensitive query data. Unique on endpoint and path. |
| `observations` | `observation_id`, foreign key to `scans` | Source, observation time, stable source record identifier, classification, and evidence reference. Index by scan and observation time. Use typed foreign-key relationships to subjects when finalizing the schema. |
| `scan_tasks` | `task_id`, foreign key to `scans` | Stable work identifier, status, timestamps, and coverage. Unique on scan and work identifier. Index scan and status. |
| `scan_errors` | `error_id`, foreign keys to `scans` and optionally `scan_tasks` | Safe reason code, diagnostic summary, and time. Index scan and time. |
| `scope_decisions` | `decision_id`, foreign keys to `scans` and `scope_revisions` | Candidate identifier, approval or denial, reason code, and time. Index scan and time. |

## Integrity and reporting

- Preserve observations from different sources or times. Use an idempotency key for repeated imports from the same source.
- Enable foreign-key enforcement on database connections. Commit accepted evidence and its completion marker together so an interruption can be distinguished from a completed empty result.
- Keep completed, partial, skipped, failed, interrupted, and canceled states distinguishable. Retain coverage and evidence through restarts.
- Use SQLite as the proposed authoritative record. Produce per-stage JSON and report exports from a consistent snapshot. An exported artifact should carry the assessment ID and schema version.
- Decide identifier types, migration policy, retention, sensitive evidence storage, and concurrency behavior before finalizing the schema.

An illustrative assessment `scan_example_01` can reference scope revision `scope_01`, target `example.com`, and an endpoint `https://example.com:443`. A path observation for `/help` belongs to that endpoint. These are schema examples.

See [API design](API_DESIGN.md) for planned evidence contracts and [security](SECURITY.md) for audit requirements.
