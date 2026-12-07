# AutoRecon project status

Phase 2 is implemented and verified on Windows with Python 3.12.10. The repo uses an editable installation into `.venv` and defines dependency ranges in `pyproject.toml`. Phase 1 was published on `main` as commit `417f4ee`.

Both entry points use the same Typer application. The root command shows a Rich startup screen and prepares local directories. The `tools` command uses the existing version checker. The `config` group uses the existing YAML loader and Pydantic settings. CLI settings take precedence over environment settings and YAML, and custom free-text and path settings are redacted in the configuration table.

The assessment commands perform offline argument validation. `scan --dry-run` returns success after preflight. Scan execution, history, and report generation return exit code 3 for unavailable operations. The package version remains `0.1.0`.

All 64 offline tests passed, with zero failures. Ruff lint and formatting checks and `pip check` passed. Subfinder, ProjectDiscovery HTTPX, and Nmap were missing on this machine. Version-check success and failure paths are covered with mocks.

Recovered the nine Phase 0 documents and preserved phases 0 through 11 in the [roadmap](docs/DEVELOPMENT_ROADMAP.md). Phase 3 now has an offline scope review library with SQLite approval revisions, pinned assessments, DNS and peer evidence checks, redirect review, and explicit audit cleanup. All 100 offline tests passed. The [security requirements](docs/SECURITY.md) record the transport limitations and the remaining revocation decision.

Linux verification and checks with installed external binaries remain pending.
