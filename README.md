# AutoRecon

AutoRecon Phase 2 provides a command-line interface for local configuration, tool availability, and assessment preflight. Run `autorecon` for the startup screen or `autorecon --help` for command options.

## Local assessment dashboard

The dashboard displays Overview, Hostnames, HTTP Observations, and Audit for an existing local assessment database. It makes read-only requests on IPv4 loopback. Assessment approvals, evidence imports, and audit retention stay in the existing AutoRecon workflows.

### Install and build

Use Python 3.12 or later, Node.js 20.19+ on the 20.x line or Node.js 22.12+, and npm. Select an existing compatible AutoRecon SQLite database in rollback-journal mode. The dashboard distribution includes neither an assessment database nor sample results.

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dashboard]"
npm.cmd --prefix dashboard ci
npm.cmd --prefix dashboard run build
```

On Linux use `python3.12 -m venv .venv`, `.venv/bin/python`, and `npm` for the same steps. Install `-r requirements.txt` if you also need the Python test and lint tools.

### Start both local processes

For the built dashboard, start the API and frontend in separate terminals from the repository root. Replace the database path with your existing file.

```powershell
.\.venv\Scripts\python.exe -m autorecon.dashboard_api --database "C:\path\to\assessment.sqlite3" --frontend-origin http://127.0.0.1:4173
```

```powershell
npm.cmd --prefix dashboard run preview
```

Open [the local dashboard](http://127.0.0.1:4173) and select an assessment. For development, use `npm.cmd --prefix dashboard run dev`, configure the API's frontend origin as `http://127.0.0.1:4172`, and open that address.

The API defaults to `http://127.0.0.1:8765`. If you pass a different `--port`, set `$env:VITE_API_BASE_URL = "http://127.0.0.1:<port>"` in the frontend terminal before running Vite or rebuilding. The production bundle embeds that loopback address in its browser policy.

### Troubleshoot startup

| Symptom | Check |
|---|---|
| Backend unavailable | Open `http://127.0.0.1:8765/api/health` or substitute the configured port. Check the backend terminal and retry from the browser. |
| Missing or unreadable database | Start the API with an existing readable local file and an absolute `--database` path. |
| Incompatible database | Choose an AutoRecon assessment database with the required schema and rollback journaling. The dashboard rejects malformed and WAL-mode files without repairing or converting them. |
| Origin or CORS error | Open the exact IPv4 loopback origin passed with `--frontend-origin`. Match the scheme, host, and port. |
| Port already in use | Stop the process you own or choose a free port. Update the frontend API address or backend origin to match the changed port. |
| Frontend build fails | Check the Node.js version and rerun `npm ci` from `dashboard` to install the locked dependencies. |

The dashboard is intended for a trusted local workstation. Scope bindings and audit evidence are read-only. CSV export checks assessment and revision on every page and stops when it detects changes. See the [dashboard security design](docs/DASHBOARD_SECURITY.md) and [release checklist](docs/DASHBOARD_TASKS.md#d9-release-checklist).

## Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m autorecon --help
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

## Linux

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m autorecon --help
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

Use any Python interpreter version 3.12 or later. The three external binaries are optional for the environment check. ProjectDiscovery HTTPX is a separate executable from the Python `httpx` package.

## Commands

| Command | Phase 2 behavior |
|---|---|
| `autorecon` | Show the startup banner, initialize application logging, and prepare the results directory. |
| `autorecon --version` or `autorecon version` | Display the installed version. |
| `autorecon tools` | Show availability and versions of Subfinder, ProjectDiscovery HTTPX, and Nmap using local version checks. |
| `autorecon config show` | Show effective settings, with custom text and paths redacted. |
| `autorecon config validate` | Validate settings and directory paths without creating files. |
| `autorecon scan --target example.com --dry-run` | Check target syntax and effective settings offline. Supports `--config`, `--output`, `--workers`, and `--timeout`. |
| `autorecon scan --target example.com` | Run preflight and report that scan execution is unavailable. |
| `autorecon subdomains` | Import a local hostname file into an existing approved assessment. With only `--target`, perform syntax validation. |
| `autorecon hosts` | Import local HTTP observations for previously accepted hostnames. With only `--target`, perform syntax validation. |
| `autorecon ports`, `directories` | Require `--target` and validate its syntax. Execution is unavailable. |
| `autorecon history` | Report that scan history is unavailable. |
| `autorecon report --scan-id scan_42 --format html` | Validate the identifier and format. Report generation is unavailable. Formats are `html`, `markdown`, and `json`. |

Preflight checks syntax, configuration, and paths. Scan execution, history, and reporting are reserved for later phases. Use `autorecon --debug <command>` to show diagnostic categories and code locations when a command fails.

The Python scope review API evaluates supplied DNS, peer, and redirect evidence offline. It supports neither live target transports nor proxy or pooled connections. Connection-time verification and DNS rebinding protection remain unverified. [Security requirements](docs/SECURITY.md) · [Scope review API](docs/API_DESIGN.md)

## Importing hostname evidence

Use a UTF-8 file with one hostname per line and a database containing an existing approved assessment. The assessment is created through the `ScopeReview` API and stays pinned to its recorded scope revision.

```shell
autorecon subdomains --target example.test --scope-db assessment.sqlite3 --assessment-id ASSESSMENT_UUID --authorized --input hostnames.txt --source inventory --dry-run
```

The dry run checks authorization, the base domain, and local file paths. Run the command without `--dry-run` to save evidence and see counts for input records, newly accepted hostnames, rejections, and duplicates. A hostname must be a strict subdomain of the base and covered by the assessment scope. The import processes supplied records offline. Subfinder remains available only through the existing local version check.

Set `hostname_max_accepted` in YAML, export `AUTORECON_HOSTNAME_MAX_ACCEPTED`, or pass `--max-accepted` to change the default cap of 1,000 new hostnames per import. The file limit is 1 MiB or 10,000 non-empty rows. Retrieve saved observations through `ScopeReview.hostname_observations(assessment_id)`.

## Importing HTTP observations

Use a UTF-8 JSON Lines file with one supplied observation per line. The hostname must already be accepted in the same assessment. The pinned scope must explicitly approve the web origin and any supplied address evidence. Use the actual observation time, which must fall within the assessment's approval window.

```shell
autorecon hosts --target example.test --scope-db assessment.sqlite3 --assessment-id ASSESSMENT_UUID --authorized --input observations.jsonl --source inventory --dry-run
```

For a reported response, supply `hostname`, `scheme`, `outcome` set to `reachable`, `observed_at`, `http_status`, `dns_answers`, `expected_ip`, and `observed_peer`. Supply an `error_category` for an `unreachable` or `failed` observation. Optional `metadata` can hold title, server, content type, TLS status or expiry, and response time. See the [API design](docs/API_DESIGN.md) for classification details.

The dry run checks the assessment and local paths without reading or storing observations. Remove `--dry-run` to import up to 1 MiB and 1,000 records. Retrieve saved evidence through `ScopeReview.http_observations(assessment_id)`. These are reported outcomes. HTTP requests and live peer verification are unavailable.

| Exit code | Meaning |
|---|---|
| `0` | Command completed successfully. |
| `1` | Operational error. |
| `2` | Invalid arguments or configuration. |
| `3` | The requested operation is unavailable in this phase. |

## Configuration

From the repository root, the application reads `config/default.yaml`. An installed copy also has built-in defaults for use from other directories. Set `AUTORECON_CONFIG` or use `--config` to select a readable local `.yaml` or `.yml` file. Relative paths are interpreted from the working directory.

Command-line options take precedence over `AUTORECON_*` environment variables, which take precedence over YAML settings. When both a command and the root accept the same option, the command's value takes precedence. Overrides apply only to the current invocation. See `.env.example` for environment variable names.

The startup command writes its log to `logs/autorecon.log` by default. Concurrency, request rate, and wordlist settings have no execution effect during preflight.

Version-check flags are documented in the [Subfinder usage reference](https://docs.projectdiscovery.io/opensource/subfinder/usage) and [HTTPX usage reference](https://docs.projectdiscovery.io/opensource/httpx/usage).
