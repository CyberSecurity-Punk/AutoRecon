# Phase 8 bounded offline evidence processing

## Starting point

The hostname, HTTP, port, and directory commands shared the local evidence reader. It decoded and collected the entire permitted file before the repository processed its records serially. Each real import used one SQLite transaction for observations and audit decisions. Scope approval, exclusions, and the assessment's pinned revision were checked within the established scope repository. Port and directory dry runs also validated input rows and left the scope database unchanged. The read-only dashboard consumed persisted results.

Phase 8 gives these four imports a common bounded processing stage. It streams local records and optionally runs hostname validation or JSON parsing in worker threads. Each thread handles one record at a time. The caller receives results in input order and keeps the same authorization, scope, duplicate, and persistence paths. Database-dependent checks and all SQLite use stay on the caller thread. The SQLite schema and dashboard interfaces stay the same.

## Limits and configuration

Set these keys in the existing YAML configuration, or use the matching `AUTORECON_` environment variables. Existing import commands and flags still apply. The scan preflight's existing worker settings are separate from the offline import settings.

| YAML key | Environment variable | Default | Hard limit |
| --- | --- | --- | --- |
| `evidence_workers` | `AUTORECON_EVIDENCE_WORKERS` | 1 | 8 |
| `evidence_queue_size` | `AUTORECON_EVIDENCE_QUEUE_SIZE` | 8 | 64 |
| `evidence_record_bytes` | `AUTORECON_EVIDENCE_RECORD_BYTES` | 65,536 bytes | 1 MiB |
| `evidence_batch_records` | `AUTORECON_EVIDENCE_BATCH_RECORDS` | 10,000 records | 10,000 |

The queue includes running tasks and results awaiting consumption. A full queue pauses input until the caller advances. The byte limits bound buffering at the individual record and whole file levels. The original 1 MiB file cap, model validation, and workflow-specific record caps still apply. The effective row cap is the lower of the global setting and the workflow's cap. HTTP, port, and directory imports retain a 1,000-record workflow cap. The caller may still retain bounded duplicate-tracking state for the batch.

To opt into four workers for subsequent evidence imports in the current PowerShell session, set:

```powershell
$env:AUTORECON_EVIDENCE_WORKERS = '4'
$env:AUTORECON_EVIDENCE_QUEUE_SIZE = '8'
```

One worker handles validation inline, avoiding executor and scheduling overhead. The configurable thread pool operates on small, finite local work.

## SQLite and failure handling

- The caller checks the active assessment and pinned revision and writes ordered observations and redacted audit decisions in a single transaction. Worker threads receive no database connection. A final approval-window check remains part of committing a real import.
- Invalid evidence rows keep each workflow's existing rejection behavior. Existing mixed-batch and duplicate behavior remains in effect.
- A file read error, an exceeded input bound, or an unexpected worker failure aborts the batch. Import errors have sanitized messages. A database or audit write failure rolls back preceding observations and audit writes in the transaction.
- When a legacy database needs its existing hostname or HTTP tables initialized, the CLI runs that initialization inside the import transaction. A late input failure rolls it back with the evidence and audit writes.
- Shutdown cancels work that has yet to start and waits for running, bounded validation. Per-record timeouts and forcible interruption of running Python threads are unsupported.
- Hostname and HTTP dry runs retain their preflight behavior. Port and directory dry runs retain read-only validation of records in input order. Workers and the local reader make no network or subprocess calls.

## Reproducible benchmark

Run from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m scripts.benchmark_offline_evidence
```

The benchmark streams 1,000 synthetic directory records into a fresh clone of one local assessment database for each trial. It alternates one and four workers with a queue of eight and reports the median of five timed trials per mode. The timings include reading, parsing, validation, and transactional SQLite persistence. Setup, result verification, and memory tracing take place outside the timed trials. Separate `tracemalloc` passes report peak traced Python allocations. SQLite native memory and operating system cache are outside that measurement. Each run compares the full summary, stored observation order, and audit order.

Measured on Windows with Python 3.12.10, using a 333,512-byte input file.

| Workers | Median time | Peak traced Python allocations |
| --- | --- | --- |
| 1 | 0.1807 s | 52.1 KiB |
| 4 | 0.3415 s | 91.0 KiB |

The four-worker median was about 1.89 times the one-worker median. Summaries, stored observations, and audit events matched in input order. The extra threads were slower and used more traced Python memory in this run. One worker remains the default. Python record parsing and serialized SQLite writes make this workload a poor candidate for a presumed speedup from threads. A larger or more I/O-heavy workload would need its own benchmark before choosing a different default or execution model.

## Verification and scope

On Windows, 291 Python tests passed, up from 262 in Phase 7. The dashboard passed 59 unit tests and three Playwright checks in Edge. Ruff lint and formatting, `pip check`, TypeScript, the production build, CLI help and version, and Git diff checks passed. A four-worker CLI dry run accepted the demo record and preserved the database hash. Pytest emitted a Starlette test-client deprecation warning. Node reported that `FORCE_COLOR` overrides `NO_COLOR` during Playwright.

See the [testing plan](TESTING.md) for the regressions and the [security requirements](SECURITY.md) for the input and audit boundaries.

The benchmark covers a local directory workload. Throughput will vary by input, machine, and storage. The shared pipeline covers supplied evidence. Live scanning, discovery, and process-based parallelism remain outside Phase 8.
