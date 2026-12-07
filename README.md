# AutoRecon

AutoRecon Phase 2 provides a command-line interface for local configuration, tool availability, and assessment preflight. Run `autorecon` for the startup screen or `autorecon --help` for command options.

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
