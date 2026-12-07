# Module responsibilities

## Implemented modules

| Location | Input and responsibility | Output or failure |
|---|---|---|
| `autorecon/main.py`, `autorecon/__main__.py`, `autorecon/cli.py` | Connect the installed command and module invocation to Typer. Route root options and command requests. | Startup display, help, version, or a command result. |
| `autorecon/banner.py` | Render the version, Python version, and command summaries with Rich. | Startup presentation that works in plain terminals. |
| `autorecon/config.py` | Read local YAML, apply known environment and CLI settings, and validate with Pydantic. | Frozen `Settings` or `ConfigurationError`. |
| `autorecon/commands/_common.py` | Resolve CLI overrides and present application errors. | Effective settings, actionable error output, or a defined exit code. |
| `autorecon/commands/config.py` | Inspect effective settings or validate configuration and directory paths. | Redacted settings table or validation result. |
| `autorecon/commands/preflight.py` | Validate target syntax locally and check scan settings and the output path. | Successful dry run, invalid input, or unavailable operation. |
| `autorecon/commands/subdomains.py`, `autorecon/modules/subdomains/service.py` | Check the options for an existing assessment and read a bounded local hostname file. | Read-only preflight, import counts, or a validation error. |
| `autorecon/commands/hosts.py`, `autorecon/modules/hosts/service.py`, `autorecon/models/http_observations.py` | Review supplied HTTP records for approved hostnames and validate typed metadata and address evidence. | Read-only preflight, reported outcome counts, or redacted rejection reasons. |
| `autorecon/commands/tools.py`, `autorecon/integrations/tool_checker.py` | Look up known executables and query local versions. | Typed availability and version results, including missing, timeout, and failure states. |
| `autorecon/commands/records.py` | Register history and report commands. Validate report arguments. | Validation error or a clear unavailable result. |
| `autorecon/core/logger.py`, `autorecon/core/exceptions.py` | Configure console and file logging and provide shared exception types. | Application log, optional per-assessment log helper, or typed failure. |
| `autorecon/core/scope.py` | Normalize boundaries and evaluate supplied target, DNS, peer, and redirect evidence offline. | Decision with a stable reason. |
| `autorecon/storage/scope_review.py` | Persist versioned approvals, assessment bindings, redacted audit events, and scoped hostname and HTTP observations. | Immutable revisions, decisions, evidence, counts, or audit history. |
| `autorecon/utils/file_manager.py` | Resolve local paths, validate directories, and support creating writable or unique directories. | Valid paths and directories or a storage error. |

## Reserved responsibilities

The following are outstanding architectural responsibilities.

| Component | Responsibility |
|---|---|
| Live destination enforcement | Apply the scope policy at an actual connection boundary. The offline review cannot establish live enforcement. |
| Orchestrator and executor | Reserved for assessment lifecycle, interruption, and resource limits in the historical roadmap. |
| Automated subdomain discovery, live-host probing, service scanning, and web-path discovery | Reserved component names in the roadmap. Evidence representing these observations must retain source, time, and coverage context. |
| Result processing | Normalize evidence and deduplicate asset identity while preserving distinct observations. |
| Storage and reporting | Retain historical records and render consistent HTML, Markdown, and JSON views. |

See [API design](API_DESIGN.md) for the current callable interfaces and [security](SECURITY.md) for the requirements of the future policy layer.
