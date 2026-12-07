# Proposed SQLite data model

SQLite persistence is planned for Phase 9. The current workspace provides directory and logging helpers. The database, migrations, and tables below are design proposals.

## Tables and relationships

| Table | Primary key and relationships | Important fields and indexes |
|---|---|---|
| `scans` | `scan_id` | Created, started, and finished timestamps, state, effective settings snapshot with sensitive values excluded, and scope revision. Index creation time for history. |
| `scope_revisions` | `scope_revision_id`, referenced by `scans` | Approval reference, acknowledgement time, validity window, approved activities, and normalized includes and exclusions. Preserve the revision referenced by historical records. |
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
