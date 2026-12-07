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
| `autorecon subdomains`, `hosts`, `ports`, `directories` | Require `--target` and validate its syntax. Execution is unavailable. |
| `autorecon history` | Report that scan history is unavailable. |
| `autorecon report --scan-id scan_42 --format html` | Validate the identifier and format. Report generation is unavailable. Formats are `html`, `markdown`, and `json`. |

Preflight checks syntax, configuration, and paths. Scan execution, history, and reporting are reserved for later phases. Use `autorecon --debug <command>` to show diagnostic categories and code locations when a command fails.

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
