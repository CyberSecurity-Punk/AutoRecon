# AutoRecon Dashboard security design

## Read-only database boundary

The reader uses one existing local regular file selected at launch. It rejects explicit network and device paths and Windows mapped network drives and builds the SQLite URI from the resolved path. Connections use Python's `uri=True` and SQLite `mode=ro`. They verify `PRAGMA query_only=ON` and `PRAGMA trusted_schema=OFF`. SQLite's open mode remains read-only even if `query_only` is disabled. [SQLite URI options](https://www.sqlite.org/uri.html) · [SQLite PRAGMA reference](https://www.sqlite.org/pragma.html#pragma_query_only)

- The repository runs fixed parameterized SELECT queries with allowlisted sort keys and filters. The SQLite authorizer denies attachment, writes, extension loading, and additional PRAGMAs after setup. It permits reads of required columns and a bounded set of SQL functions. Audit reads preserve retained rows.
- Validate required tables as ordinary tables and check the required columns and keys on startup. Avoid the writer's initializer, migrations, cleanup, and schema-changing statements. Fail closed rather than falling back to a writable connection or opening a different file.
- Use short read transactions. The reader rejects a WAL header before SQLite opens the file, and checks journal mode after opening. It supports rollback-journal databases and does not enable `immutable=1`. Keep the configured file on a local volume and avoid external journal-mode changes while the reader is running. [SQLite WAL read-only behavior](https://www.sqlite.org/wal.html#read_only_databases)

## Local HTTP boundary

- The launch module binds FastAPI to IPv4 loopback `127.0.0.1`. Middleware also checks the loopback client address and the exact Host authority including the configured port. Reverse proxy forwarding and HTTP access logging are disabled by the launcher. Public hosting, cloud databases, LAN binding, reverse proxies, and tunnels are outside the supported setup.
- CORS allowance is disabled by default. The middleware rejects foreign Origin headers and cross-site requests. If `--frontend-origin` is set, the service allows only that exact loopback origin for GET with credentials disabled. Interactive documentation and the OpenAPI HTTP route are disabled. [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- Expose only the named GET endpoints. Keep reconnaissance services, approval and scope changes, audit cleanup, subprocesses, DNS resolution, and outbound HTTP outside the dashboard. Serve chart code and all assets locally. Exclude external analytics, telemetry, CDNs, external fonts, remote images, and direct navigation to observed targets from the dashboard.
- The API returns `Cache-Control: no-store` and blocks framing. The built frontend embeds a Content Security Policy that permits local scripts and connections to the single validated loopback API origin. The local preview sends `X-Frame-Options: DENY`. Inline styles are needed by chart and table presentation. Vite development uses its development runtime and loopback listener. UUIDs and hostnames are query keys and are independent of the configured database path.

## Data and rendering boundary

- Resolve the assessment first and preserve its exact pinned scope revision. Reject invalid identifiers and protect all subqueries, counts, and detail views against cross-assessment joins. Scope revision summaries are bounded by the pinned revision. Exclude unbound audit events and other assessments' decisions.
- Treat the pinned revision shown in tables, detail panels, and exports as read-only context. Show absent audit targets and unavailable fields as missing. Audit filters operate on retained event categories and reasons rather than reconstructing rejected input.
- Return typed and allowlisted fields. Omit operator IDs, raw scope and metadata blobs, paths, credentials, secret-bearing fields, raw URLs, resolver details, and raw rejected input. Allowlist audit kinds and reason codes. Treat labels, original hostnames, and metadata as untrusted and render them as text. Free-form titles and server strings are omitted from the initial API projection because persisted text can contain secrets. Parse content type to its media type and discard parameters.
- Log only operational categories. Avoid request queries, raw validation errors, database paths, and evidence values in logs or error responses.
- Document that loopback protects against remote access and does not authenticate other users or processes on the workstation. The database and dashboard access are intended for a trusted local workstation.

## Verification and remaining limits

A disposable fixture created using the actual AutoRecon initializer was readable through the existing read-only repository. SQLite 3.49.1 rejected CREATE, INSERT, UPDATE, and DELETE with `SQLITE_READONLY`. A write still failed after `query_only` was disabled on the disposable read-only connection. The repository rejected audit cleanup, opening a missing file did not create it, and the fixture database hash was unchanged after the checks.

D3 fixture tests exercised the authorizer, rejected writes and attachment, missing files, incompatible schemas, WAL rejection, request guards, and cross-assessment isolation with a shared hostname. The tests also verified that an HTTP observation projects only approved metadata and that unknown audit text is suppressed. A loopback Uvicorn smoke test read health and overview and verified unchanged database bytes.

The local service assumes a trusted workstation. Loopback and browser request checks do not authenticate other local processes. Compatibility was exercised with disposable databases generated by AutoRecon. The dashboard rejects WAL files and existing SQLite files with incompatible schemas. Changing the file or journal mode outside AutoRecon during a read falls outside the supported setup.

## CSV export boundary

Exports start with a user action and use the existing loopback GET endpoints. The browser verifies each page's assessment ID, scope ID, and pinned revision, checks page totals and duplicate identifiers, and rechecks all pages in reverse order. This brackets the final collection read against the normal writer's append-only findings and observations and audit cleanup with non-reused event IDs. The API permits up to 100 records per page and 10,000 pages. Cancellation, paging-limit failures, and detected changes prevent a download. Each GET reads its own transaction, so an explicit snapshot contract is needed to guarantee consistency across out-of-band database edits or file replacement.

The export uses explicit column allowlists. It includes scoped hostname fields and counts, recorded HTTP and TLS status and timing, and retained audit codes. It omits raw and optional HTTP text, origins, source labels, database paths, credentials, and redacted audit values. Missing values remain empty. Timestamps use UTC with the API's recorded precision.

The browser produces UTF-8 CSV with a byte-order mark and quotes cells, doubling embedded quote characters. An apostrophe precedes formula-like text, including prefixes concealed by whitespace, control characters, or Unicode format characters. Leading tabs and line breaks also trigger protection. Numeric and boolean fields keep their recorded values.
