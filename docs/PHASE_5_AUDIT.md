# Phase 5 implementation audit

Baseline commit `0aa4499`. Phase 5 is partial. The existing `hosts` command imports supplied HTTP observations for previously accepted hostnames.

## Implemented

| Area | Current behavior |
| --- | --- |
| Authorization | The CLI requires explicit acknowledgement and an existing assessment for evidence import. The repository checks the approval window and uses the original pinned scope revision. |
| Hostnames | The hostname importer stores scoped records and deduplicates repeated provenance. The HTTP importer requires a previously accepted hostname from the same assessment. |
| Evidence policy | The importer accepts HTTP on port 80 and HTTPS on port 443. For a reported response, it checks supplied IPv4 and IPv6 answers, rejects mixed in-scope and out-of-scope evidence, and validates the reported peer against the selected address. A supplied final URL must pass same-origin policy. |
| Storage | SQLite appends three observed outcomes: reachable, unreachable, and failed. Rows retain the assessment and endpoint, status, observed and imported times, source, and bounded metadata. Evidence and redacted audit decisions commit together. Stored URL information is limited to the origin. |
| Dashboard | Overview, Hostnames, HTTP Observations, Audit, and CSV export use the existing read-only loopback API. The dashboard represents “No observation” as absence of a stored row. Each CSV page is checked against the selected assessment and revision. |

See the [architecture](ARCHITECTURE.md), [database design](DATABASE.md), and [dashboard API contract](DASHBOARD_API.md).

## Partial or missing

- Scope decisions validate caller-supplied evidence. Actual DNS resolution, connected-peer verification, rebinding protection, redirect handling, TLS verification, and HTTP response limits have no live implementation or test coverage.
- Worker and timeout settings exist for CLI preflight. The `hosts` workflow has no request scheduler, global or per-host rate limits, task queue, cancellation, or live progress display.
- Reimporting the same HTTP record appends another observation. Hostname provenance deduplication applies to hostname evidence. The schema has no durable task completion or cancellation record.
- The project has no automated subdomain discovery. The Phase 4 hostname importer reads local evidence, and the Subfinder and HTTPX integrations are limited to local version checks.

## Security and integrity gaps

- Approval identity is a local assertion. Early revocation before expiry remains an open project decision.
- Audit append and revision immutability are repository guarantees within a trusted local file model. A process with direct write access to the SQLite file can alter evidence. Explicit retention cleanup removes older audit entries.
- Reported TLS results, statuses, and timing depend on the quality of the caller's evidence. Printable title and server fields can carry sensitive text into SQLite. The dashboard excludes those fields from its response projection.
- CSV verification spans multiple requests. Concurrent writes or external file replacement can invalidate an export, and there is no shared read snapshot across requests.

See the [security requirements](SECURITY.md) and [dashboard security assumptions](DASHBOARD_SECURITY.md).

## Verification coverage

- Existing offline tests cover acknowledgement, expiry, revision pinning, accepted-hostname boundaries, mixed address evidence, peer mismatch, redirects, reported HTTP status, redaction, transaction rollback, and CLI dry runs with network and subprocess calls blocked.
- A fresh-interpreter regression test checks that importing the HTTP evidence service and CLI command does not open sockets, resolve names, or launch a process.
- Existing localhost browser verification exercises assessment switching, responsive layouts, filtered CSV exports, and an unchanged SQLite file.
- The live acceptance cases in the brief remain open, including live DNS and peer checks, TLS failures, redirect behavior, timeouts, response limits, rate limits, and cancellation. Offline policy tests and localhost dashboard tests verify their own workflows.

## Existing CLI usage

Use an existing approved assessment and replace `ASSESSMENT_UUID` with its ID. This validates a local import without writing observations.

```powershell
autorecon hosts --target example.test --scope-db assessment.sqlite3 --assessment-id ASSESSMENT_UUID --authorized --input observations.jsonl --dry-run
```
