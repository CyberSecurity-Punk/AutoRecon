# AutoRecon Dashboard security design

## Read-only database boundary

Require one existing local regular file selected from trusted startup configuration. Resolve it once, reject network and device paths, and build the SQLite URI from the resolved path rather than from client input. Dashboard connections will open with Python's `uri=True` and SQLite `mode=ro`. Set and verify `PRAGMA query_only=ON` as a second guard and `PRAGMA trusted_schema=OFF` for the reader. The persistent read-only boundary is SQLite's open mode. [SQLite URI options](https://www.sqlite.org/uri.html) · [SQLite PRAGMA reference](https://www.sqlite.org/pragma.html#pragma_query_only)

- Keep only fixed, parameterized SELECT queries in the dashboard repository. Allowlist sort columns, directions, filter enums, and response fields. There is no SQL entry point. Use a restrictive SQLite authorizer in the dashboard reader to deny attachment, write-capable statements, extension loading, and request-driven PRAGMAs after connection setup. Audit viewing and export leave the retained rows intact.
- Validate required tables as ordinary tables and check the required columns and keys on startup. Avoid the writer's initializer, migrations, cleanup, and schema-changing statements. Fail closed rather than falling back to a writable connection or opening a different file.
- Keep connections short and disable accidental filesystem writes through process permissions where practical. The D0 fixture used rollback journaling. The initial dashboard will reject WAL-mode databases until a read-only sidecar policy is verified. It will not switch a database's journal mode. Avoid `immutable=1` on a database the CLI can still change. [SQLite WAL read-only behavior](https://www.sqlite.org/wal.html#read_only_databases)

## Local HTTP boundary

- Bind FastAPI to IPv4 loopback `127.0.0.1` using a local port. Keep frontend assets, the existing SQLite file, and API access local. Public hosting, cloud databases, LAN binding, reverse proxies, forwarded hosts, and tunnels are outside the supported setup.
- Allowlist the loopback host and the configured authority. Reject unexpected Host headers to guard against browser DNS rebinding. Reject foreign Origin headers and cross-site API requests. In production, use same-origin requests with no CORS allowance. In development, prefer a loopback Vite proxy scoped to `/api`. If separate origins are required, allow only the exact loopback frontend origin with read methods and credentials disabled. Bind Vite to loopback as well. [FastAPI Host validation](https://fastapi.tiangolo.com/advanced/middleware/#trustedhostmiddleware) · [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- Expose only the named GET endpoints. Keep reconnaissance services, approval and scope changes, audit cleanup, subprocesses, DNS resolution, and outbound HTTP outside the dashboard. Serve chart code and all assets locally. Exclude external analytics, telemetry, CDNs, external fonts, remote images, and direct navigation to observed targets from the dashboard.
- Return `Cache-Control: no-store` for API data and apply a same-origin content security policy that blocks third-party scripts and connections and prevents framing. Do not open a file, execute SQL, or run a command based on browser-provided paths or data. UUIDs and hostnames are query keys, never filesystem paths.

## Data and rendering boundary

- Resolve the assessment first and preserve its exact pinned scope revision. Reject invalid identifiers and protect all subqueries, counts, and detail views against cross-assessment joins. Scope revision summaries are bounded by the pinned revision. Exclude unbound audit events and other assessments' decisions.
- Treat the pinned revision shown in tables, detail panels, and exports as read-only context. Show absent audit targets and unavailable fields as missing. Audit filters operate on retained event categories and reasons rather than reconstructing rejected input.
- Return typed and allowlisted fields. Omit operator IDs, raw scope and metadata blobs, paths, credentials, secret-bearing fields, raw URLs, resolver details, and raw rejected input. Allowlist audit kinds and reason codes. Treat labels, original hostnames, and metadata as untrusted and render them as text. Free-form titles and server strings are omitted from the initial API projection because persisted text can contain secrets. Parse content type to its media type and discard parameters.
- Log only operational categories. Avoid request queries, raw validation errors, database paths, and evidence values in logs or error responses. Keep local exports user-initiated and protect spreadsheet cells against formula interpretation before implementing CSV export.
- Document that loopback protects against remote access and does not authenticate other users or processes on the workstation. The database and dashboard access are intended for a trusted local workstation.

## D0 verification and remaining tests

A disposable fixture created using the actual AutoRecon initializer was readable through the existing read-only repository. SQLite 3.49.1 rejected CREATE, INSERT, UPDATE, and DELETE with `SQLITE_READONLY`. A write still failed after `query_only` was disabled on the disposable read-only connection. The repository rejected audit cleanup, opening a missing file did not create it, and the fixture database hash was unchanged after the checks.

Application-level verification is due after implementation. Test the authorizer, cross-origin and Host rejection, file path restrictions, assessment isolation, redacted projections, malicious metadata rendering, and database hash stability through startup and every route. Use two assessments with a shared hostname and different pinned revisions. Test under concurrent CLI writes and verify failure behavior for incompatible and WAL-mode fixtures.
