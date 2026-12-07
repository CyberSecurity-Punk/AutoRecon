# AutoRecon product requirements

## Purpose

AutoRecon is a Python command-line project for authorized security assessments. It aims to make assessment scope explicit, preserve evidence and coverage, and produce reproducible reports. Operators establish permission, engagement leads approve the scope, and reviewers need to verify what the assessment covered.

## Current release

The workspace implements Phases 1 and 2, offline scope review from Phase 3, and local hostname and HTTP evidence import. The installed command and `python -m autorecon` share the same Typer application.

| Entry point | Current behavior |
|---|---|
| `autorecon`, `--help`, `--version`, `version` | Startup and local directory initialization, command help, and package version `0.1.0`. |
| `tools` | Check local executable availability and versions for Subfinder, ProjectDiscovery HTTPX, and Nmap. |
| `config show`, `config validate` | Show redacted effective settings or validate settings and output directory paths. |
| `scan --target example.com --dry-run` | Validate target syntax, settings, and the results path offline. |
| `subdomains --input` | Import local hostname evidence under an existing approved assessment and retain provenance. |
| `hosts --input` | Import supplied HTTP observations for previously accepted hostnames. |
| `scan`, `ports`, `directories` | Validate applicable inputs and report that execution is unavailable. |
| `history`, `report` | Report unavailability. The report command also validates the scan identifier and the HTML, Markdown, or JSON format. |

Configuration precedence is command options, root CLI options, environment, YAML, then built-in defaults. See the [API design](API_DESIGN.md) for the exact loading contract and the [README](../README.md) for usage.

## Product requirements and acceptance

| ID | Requirement | Acceptance |
|---|---|---|
| PR-01 | Support clear help, validation, and stable exit codes. | Implemented in Phase 2. Exit codes and error messages distinguish success, invalid input, operational failure, and unavailable functions. |
| PR-02 | Require explicit authorization and an approved scope before any future interaction with a target. | The offline policy denies missing approval, expired scope, excluded destinations, and invalid evidence. Live enforcement remains pending. |
| PR-03 | Represent domain, IPv4, IPv6, CIDR, service, and web endpoint evidence accurately. | Planned. Observations preserve source and time and can be associated with an approved assessment. |
| PR-04 | Define assessment limits, cancellation, and recovery semantics. | Planned. Coverage records distinguish completed, partial, failed, skipped, interrupted, and canceled work. |
| PR-05 | Store assessment history and provide HTML, Markdown, and JSON exports. | Planned. All formats use a consistent assessment snapshot and distinguish zero findings from missing evidence. |
| PR-06 | Keep development and verification reproducible. | Windows and Python 3.12.10 are verified. Linux and installed external binaries await verification. Offline tests remain the default. |

The [roadmap](DEVELOPMENT_ROADMAP.md) preserves the original phase names. The [security requirements](SECURITY.md) define authorization and scope. The [testing plan](TESTING.md) maps requirements to evidence and acceptance checks.
