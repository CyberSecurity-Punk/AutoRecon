# AutoRecon

Phase 1 provides a Python environment check, validated configuration, and local logging. Running `autorecon` reports whether Subfinder, ProjectDiscovery HTTPX, and Nmap are available on `PATH`. The application runs version checks only.

## Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m autorecon
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

## Linux

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m autorecon
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

Use any Python interpreter version 3.12 or later. The three external binaries are optional for the environment check. ProjectDiscovery HTTPX is a separate executable from the Python `httpx` package.

## Configuration

From the repository root, the application reads `config/default.yaml`. An installed copy also has built-in defaults for use from other directories. Set `AUTORECON_CONFIG` or use `--config` to select a different YAML file. Relative settings paths are interpreted from the working directory.

Command-line options take precedence over `AUTORECON_*` environment variables, which take precedence over YAML settings. See `.env.example` for names to export in your shell. Run `python -m autorecon --help` for the available options.

The application writes its log to `logs/autorecon.log` by default. Concurrency, request rate, and wordlist settings are validated configuration fields reserved for later phases.

Version-check flags are documented in the [Subfinder usage reference](https://docs.projectdiscovery.io/opensource/subfinder/usage) and [HTTPX usage reference](https://docs.projectdiscovery.io/opensource/httpx/usage).
