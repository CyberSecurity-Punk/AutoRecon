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
| `autorecon/commands/tools.py`, `autorecon/integrations/tool_checker.py` | Look up known executables and query local versions. | Typed availability and version results, including missing, timeout, and failure states. |
| `autorecon/commands/records.py` | Register history and report commands. Validate report arguments. | Validation error or a clear unavailable result. |
| `autorecon/core/logger.py`, `autorecon/core/exceptions.py` | Configure console and file logging and provide shared exception types. | Application log, optional per-assessment log helper, or typed failure. |
| `autorecon/utils/file_manager.py` | Resolve local paths, validate directories, and support creating writable or unique directories. | Valid paths and directories or a storage error. |

## Reserved responsibilities

The `modules`, `models`, `storage`, and `reporting` packages contain initialization files. The following are architectural responsibilities, with no implemented engines or interfaces implied.

| Component | Responsibility |
|---|---|
| Target and scope policy | Normalize typed inputs, evaluate recorded authorization and scope, and provide auditable decisions. |
| Orchestrator and executor | Reserved for assessment lifecycle, interruption, and resource limits in the historical roadmap. |
| Subdomain, live-host, service, and web-path components | Reserved component names in the roadmap. Evidence representing these observations must retain source, time, and coverage context. |
| Result processing | Normalize evidence and deduplicate asset identity while preserving distinct observations. |
| Storage and reporting | Retain historical records and render consistent HTML, Markdown, and JSON views. |

See [API design](API_DESIGN.md) for the current callable interfaces and [security](SECURITY.md) for the requirements of the future policy layer.
