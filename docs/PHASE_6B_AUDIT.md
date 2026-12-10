# Phase 6B offline port evidence audit

The existing Phase 6 command validates target syntax and pinned scope offline. Phase 6B adds the import of externally supplied TCP port observations. Stored states reflect what the source reported. AutoRecon does not resolve hostnames, contact targets, run scanners, or independently verify reported observations.

## CLI usage

Run the dry run first. Use an existing local scope database and replace the example UUID with the selected assessment's ID.

```powershell
autorecon ports import --scope-db assessment.sqlite3 --assessment-id 8a1ae76d-d032-4d9c-953b-538163e0470b --authorized --input ports.jsonl --dry-run
```

Use the same command without `--dry-run` to persist accepted evidence. Add `--target app.example.test` to restrict the import to one in-scope hostname or IP address. The supplied command target and record target must match after normalization. Without `--target`, each record can identify a different target within the same pinned assessment scope.

The summary includes the assessment ID, pinned revision, record counts, valid source labels, counts by reported state, duplicates, and rejection reasons. State counts describe new unique observations. Source labels can include duplicate observations. A dry run reports the validations and duplicate checks without updating the database. A real import persists unique valid records alongside its audit decisions. Exit code `0` indicates a batch with no rejected records. Exit code `2` indicates invalid input or one or more rejected records. For mixed batches, exit code `2` still permits the valid rows and audit decisions to commit. Exit code `1` indicates an authorization or storage failure.

## JSON Lines version 1

Supply UTF-8 text with one JSON object on each nonempty line. The importer reads at most 1 MiB and 1,000 records. Each record is limited to 16,384 characters. Every field except `evidence_ref` is required. Unknown and duplicate fields are rejected.

| Field | Accepted value |
| --- | --- |
| `schema_version` | JSON integer `1` |
| `assessment_id` | A UUID matching the selected assessment |
| `scope_revision` | A positive integer matching the assessment's pinned revision |
| `target` | One hostname, IPv4 address, or IPv6 address allowed by the pinned scope |
| `port` | JSON integer from `1` through `65535` |
| `protocol` | The lowercase string `tcp` |
| `state` | One of `open`, `closed`, `filtered`, or `unknown` |
| `observed_at` | A timezone-qualified ISO date-time within the approval window and no later than import time |
| `source` | A label of 1–64 ASCII letters, digits, dots, hyphens, or underscores, starting with a letter or digit |
| `evidence_ref` | An optional opaque identifier using the same label syntax as `source` |

The example below is one line of an input file. Use the selected assessment's UUID and pinned revision, an allowed target, and the actual observation time.

```json
{"schema_version":1,"assessment_id":"8a1ae76d-d032-4d9c-953b-538163e0470b","scope_revision":1,"target":"app.example.test","port":443,"protocol":"tcp","state":"open","observed_at":"2026-12-10T09:15:00+05:30","source":"inventory","evidence_ref":"ticket-123"}
```

## Validation, persistence, and provenance

- The importer requires explicit acknowledgement and an active approval. A record naming another assessment or revision is rejected. Target validation uses the existing policy and applies its exclusions.
- Hostnames and IP addresses are canonicalized. Timestamps are stored as UTC. A duplicate matches the canonical target, port, protocol, reported state, observation time, source, and evidence reference in the same assessment and revision. Duplicates are counted separately. Distinct observations preserve their own history.
- A nonempty real import initializes the additive `port_observations` table if needed. It writes accepted observations and redacted audit decisions in one transaction. A transaction failure rolls back the batch. Rejected input appears only as an audit reason code tied to the selected assessment.
- A reference labels external evidence. The importer stores the identifier without dereferencing it. Keep credentials, URLs, local file paths, and free-form notes outside this input format.
- A dry run opens a rollback-journal scope database read-only and leaves its bytes unchanged. SQLite WAL databases are rejected in dry-run mode to avoid creating sidecar files. The existing dashboard and its read-only API remain unchanged.

See [testing](TESTING.md), [security](SECURITY.md), and the [database design](DATABASE.md#imported-port-evidence).

## Verification

On Windows, 199 Python tests passed, including the Edge localhost integration. The dashboard passed all 59 Vitest tests and all three Playwright viewport checks. Ruff lint and formatting, `pip check`, TypeScript, the production build, and CLI help and version checks passed. Pytest emitted one Starlette test-client deprecation warning. Node reported that `FORCE_COLOR` overrides `NO_COLOR` during Playwright.
