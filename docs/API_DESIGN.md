# Internal API design

## Current interfaces

| Interface | Contract |
|---|---|
| `autorecon.main:app` | Public console entry point. `python -m autorecon` calls the same Typer application. |
| `load_settings(config_path=None, *, overrides=None, environ=None) -> Settings` | Load one YAML settings file and merge known environment and CLI fields. Return a frozen Pydantic model. Raise `ConfigurationError` on invalid settings. `environ` permits isolated tests. |
| `command_settings(ctx, ...)` | Translate root and command-local options into arguments for `load_settings`. A command-local option wins when both forms are supplied. |
| `check_tools(timeout=5.0) -> list[ToolResult]` | Return one typed version check per known binary. Preserve missing, timeout, failed, unrecognized, and available outcomes. |
| `validate_directory(path) -> Path` | Resolve a local directory candidate and validate the nearest existing parent without creating files. |
| `configure_logging(logs_dir, level)` and `get_scan_logger(logs_dir, scan_id)` | Configure the AutoRecon logger or the per-assessment logger helper. No CLI assessment run currently calls the per-assessment helper. |

## Configuration and CLI behavior

File selection proceeds from a command-local `--config` to the root `--config`, `AUTORECON_CONFIG`, then an optional `config/default.yaml` in the working directory. Explicit files must be readable local YAML files. Relative paths use the working directory.

Setting precedence proceeds from command-local CLI options to root CLI options, recognized `AUTORECON_*` environment variables, YAML values, then built-in defaults. Overrides are in memory. Custom text and path values are redacted by `config show`. Version output uses package metadata.

Exit code `0` means success, `1` an operational error, `2` invalid arguments or configuration, and `3` a reserved operation that is unavailable. Root `--debug` adds error categories and code locations.

## Planned data contracts

| Contract | Proposed data and properties |
|---|---|
| Target | Original input kept where appropriate, normalized identity, and type. Parsing is an offline operation. |
| Scope revision | Approval reference, validity window, allowed activities, explicit inclusions, and exclusions. |
| Scope decision | Allow or deny with a stable reason and the scope revision evaluated. Denials and indeterminate cases remain distinguishable in the audit record. |
| Observation | Subject identity, source, observed time, evidence reference, and confidence or coverage state. |
| Assessment snapshot | Assessment ID, recorded scope, status, coverage, observations, and errors taken from one consistent view. |

These are requirements for future interfaces. Their names, fields, exception mapping, and serialization are subject to design review. See [security](SECURITY.md) and the [database design](DATABASE.md).
