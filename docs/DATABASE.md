# Proposed SQLite data model

Phase 3 uses a local SQLite store for offline scope review. The wider assessment repository, migrations, and reporting storage remain planned for Phase 9 and later.

## Phase 3 scope review storage

| Table | Stored data |
|---|---|
| `scope_revisions` | Scope UUID and revision number form the primary key. Each revision points to its predecessor and records the operator UUID, approval and expiry times, acknowledgement, reason code, and normalized boundaries. |
| `scope_assessments` | Assessment UUID and a required reference to the approved scope revision. Existing bindings stay fixed when a new revision is approved. |
| `audit_events` | Event ID, UTC timestamp, kind, optional scope and assessment references, decision, reason code, and optional cleanup count. Index timestamps for retention. Raw evidence is excluded. |

Approval and revision writes are transactional with their audit events. Retention defaults to 90 days. Explicit cleanup deletes only older audit events, returns the affected count, and writes its audit entry in the deletion transaction. It preserves scope revisions and assessment bindings.

DNS failure, timeout, missing answers, invalid evidence, and an address outside scope have distinct audit reason codes. Peer events distinguish invalid or unapproved destination evidence, a mismatch, and an unverifiable peer. Raw A/AAAA values, selected addresses, observed peer addresses, URLs, and resolver diagnostics are excluded from these events. The event schema is unchanged. If the write fails, the review reports a storage error instead of returning a decision.

## Imported hostname evidence

| Table | Stored data |
|---|---|
| `hostname_findings` | Assessment UUID and normalized hostname form the key. First-seen time is preserved. The assessment provides the pinned scope ID and revision. |
| `hostname_observations` | Assessment, normalized hostname, source label, and original valid hostname form the key. The observation records UTC time and references a finding. |

The two tables are added to existing databases when opened for writes. Repeated observations from the same source with the same original spelling leave the existing row intact. Distinct source labels or valid variants preserve provenance. Each processed record has an audit event. Rejected values have reason codes only. Findings, observations, and row decisions commit together, or roll back together.

## Imported HTTP evidence

`http_observations` appends an observation ID, assessment UUID, hostname, scheme, standard port, reported outcome, optional status and error category, optional final origin, observed and imported times, source label, and bounded metadata. A foreign key requires a previously accepted hostname in the same assessment. The assessment provides the immutable scope revision. The assessment and observation times form the retrieval index. The table is added when a scope database opens for writes.

Reimporting a record appends a historical observation. Existing records are preserved. Import and audit writes share one transaction. Rejected records leave audit reasons only. Full URLs and raw DNS and peer evidence are excluded from both the table and the audit log.

## Imported port evidence

`port_observations` stores the assessment UUID, pinned scope revision, canonical hostname or IP, port, protocol, reported state, UTC observation and import times, source label, and optional evidence reference. A foreign key ties each row to the selected assessment and its pinned revision. The table is added to an existing scope database within the first nonempty real port import transaction.

The observation identity includes the assessment and revision, canonical target, port, protocol, state, observation time, source, and evidence reference. Repeated evidence leaves the previous row and its import timestamp intact. Distinct observations append to the history. Accepted rows and redacted audit decisions commit or roll back together. Dry runs use rollback-journal databases and create neither the table nor any records. See the [Phase 6B format](PHASE_6B_AUDIT.md).

## Imported directory evidence

`directory_observations` stores the assessment UUID, pinned scope revision, canonical hostname or IP address, original and normalized URL and path, optional reported status code, optional reported content length, optional media type, reported classification, UTC observation and import times, source label, and optional evidence reference. A foreign key ties the row to the selected assessment and its pinned revision.

The first nonempty real import adds the table to an existing scope database inside the import transaction. An exact repeat for the same assessment and revision, with the same observation time in UTC, leaves the existing row and import timestamp intact. Distinct evidence appends to the history. Evidence rows and redacted audit decisions commit or roll back together. Dry runs create neither the table nor any records. See the [Phase 7 format](PHASE_7_AUDIT.md).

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
