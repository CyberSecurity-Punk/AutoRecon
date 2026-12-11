# Phase 7 offline directory evidence audit

`directories import` validates and records externally supplied web-path observations. The CLI uses the same scope repository, local input limits, and batch conventions as [Phase 6B](PHASE_6B_AUDIT.md). Imported evidence describes a source's report. The command does not contact targets or perform automated live directory discovery.

## CLI usage

Use an existing local scope database and replace the example UUID with the selected assessment's ID.

```powershell
autorecon directories import --target app.example.test --scope-db assessment.sqlite3 --assessment-id 8a1ae76d-d032-4d9c-953b-538163e0470b --authorized --input directories.jsonl --dry-run
```

Use the same command without `--dry-run` to save valid unique observations. The optional `--target` limits the batch to an exact hostname, IP address, or HTTP(S) origin within scope. With the option omitted, each record can supply a different approved origin. The original `autorecon directories --target URL` remains a syntax-only preflight.

The summary reports record counts, duplicates, reasons for rejected records, source labels, and classifications of new observations. Exit code `0` indicates no rejected records, `1` indicates an authorization, scope preflight, or storage error, and `2` indicates invalid input or rejected records. A mixed real batch returns `2` after committing its valid unique rows and audit decisions.

## JSON Lines version 1

Supply UTF-8 text with one JSON object on each nonempty line. The importer reads at most 1 MiB and 1,000 records, with a maximum of 16,384 characters per record. Unknown and duplicate fields are rejected.

| Field | Accepted value |
| --- | --- |
| `schema_version` | JSON integer `1` |
| `assessment_id` | UUID of the selected assessment |
| `scope_revision` | Positive SQLite integer matching that assessment's pinned revision |
| `target_url` | Approved absolute HTTP or HTTPS URL up to 2,048 characters, with a valid hostname or IP and an effective port from `1` through `65535`. The URL may include the supplied path. |
| `path` | Absolute URL path that starts with `/` and is at most 2,048 characters |
| `reported_status_code` | Optional JSON integer from `100` through `599` |
| `reported_content_length` | Optional JSON integer from `0` through `9223372036854775807` |
| `content_type` | Optional bare media type up to 128 characters, such as `application/json` |
| `observed_at` | ISO date-time with seconds and a timezone, within the approval window and no later than import time |
| `source` | Label of 1–64 ASCII letters, digits, dots, hyphens, or underscores, starting with a letter or digit |
| `evidence_ref` | Optional opaque identifier using the same label syntax as `source` |

Use the actual observation time and a target approved by the pinned revision.

```json
{"schema_version":1,"assessment_id":"8a1ae76d-d032-4d9c-953b-538163e0470b","scope_revision":1,"target_url":"https://app.example.test","path":"/docs/","reported_status_code":200,"reported_content_length":1240,"content_type":"text/html","observed_at":"2026-12-11T09:15:00+05:30","source":"inventory","evidence_ref":"ticket-123"}
```

## URL and path handling

- The importer checks the hostname or address and the exact scheme, hostname, and effective port against the pinned scope. Exclusions take precedence. The approval must be active, and each record must name the selected assessment and its pinned revision.
- Preserve the original URL and path. Store a validated URL with the canonical scheme, host, and effective port. Uppercase the hex digits in valid percent escapes without decoding the stored path. A path included in the URL must match the separate path field after escape digit normalization.
- Require a leading slash and preserve a valid trailing slash. Reject repeated separators, literal and encoded dot segments, malformed escapes, invalid escaped UTF-8, escaped separators and percent signs, control characters, and backslashes. Also reject decoded characters that normalize to ambiguous delimiters.
- Reject URL credentials, query strings, and fragments. The importer neither strips them nor retains their values. References are short labels and are never dereferenced.

## Reported classifications

| Supplied status | Classification |
| --- | --- |
| `2xx` | `reported_found` |
| `3xx` | `reported_redirect` |
| `403` | `reported_forbidden` |
| `404` or `410` | `reported_not_found` |
| Other `4xx` or `5xx` | `reported_error` |
| `1xx` or omitted | `unknown` |

These classifications summarize the supplied status. An omitted status leaves the outcome unknown. Redirect classification does not establish the destination or its availability.

## Persistence and limitations

A nonempty real import creates the additive `directory_observations` table if needed and writes valid unique records and redacted audit decisions in one transaction. The first write and any preceding writes in a failed batch roll back together. Repeated observations preserve their first import timestamp. Distinct observations retain their provenance and history. Dry runs open a rollback-journal scope database read-only and leave its bytes and audit entries unchanged. SQLite WAL mode is refused for dry runs to avoid creating sidecar files.

The local CLI is the import interface. The dashboard does not display directory observations. Its existing audit view shows new event kinds as unrecognized. Any future dashboard reporting should preserve assessment isolation, redact sensitive paths and metadata where needed, and keep the API read-only. A future independently verified observation would need its own evidence source and authorization controls.

See the [testing plan](TESTING.md), [security requirements](SECURITY.md), and [SQLite model](DATABASE.md#imported-directory-evidence).

## Verification

On Windows, 262 Python tests passed, including 63 directory import cases and the localhost dashboard integration. The dashboard passed 59 unit tests and three Playwright viewport checks in Edge. Ruff lint and formatting, `pip check`, TypeScript, the production build, CLI help and version, and Git diff checks passed. The installed CLI also accepted a disposable sample in dry-run mode and left the database hash unchanged. Pytest reported one Starlette test-client deprecation warning. Node reported that `FORCE_COLOR` overrides `NO_COLOR` during Playwright.
