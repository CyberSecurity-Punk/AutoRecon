# Phase 6 port scanning audit

Baseline commit `a7a3b63`. Phase 6 is partial. The command supports an assessment-bound offline dry run. TCP execution and persistence remain open.

## Existing interfaces

| Area | Verified behavior |
| --- | --- |
| CLI | `ports --target` shares the Typer command group, settings loader, and error handling. It checks hostname, IP, or strict CIDR syntax and returns exit code `3` when valid. Invalid syntax returns `2`. |
| Dry run and configuration | `ports --dry-run` validates target syntax, settings, and pinned scope. `scan --dry-run` validates general syntax and settings. `config show` displays redacted effective settings. Worker, per-host concurrency, rate, and timeout settings have no TCP execution behind them. |
| Authorization | The port dry run requires explicit acknowledgement and an existing assessment with an active approval window. It uses the assessment's pinned revision to evaluate domains, IPs, CIDRs, and exclusions. |
| SQLite and audit | The active schema stores revision bindings, audit events, hostname evidence, and supplied HTTP observations. The proposed `ports`, `scans`, and task tables have no implementation. Supplied HTTP evidence does not establish TCP port state. |
| External tools | The separate `tools` command invokes Nmap with a fixed local version-check argument. Target input is absent from the invocation. |
| Dashboard | The GET-only loopback API reads existing evidence from restricted read-only SQLite connections. There is no port-results route or dashboard page. |

See the [PRD](PRD.md), [engineering rules](RULES.md), [architecture](ARCHITECTURE.md), and [database design](DATABASE.md).

## Open requirements and security limits

- Port lists, individual port and range validation, TCP state detection, and scan result inspection are unavailable.
- The offline policy and audit can evaluate supplied evidence. Connection-time destination and peer enforcement, DNS rebinding protection, timeout limits, concurrency, rate controls, cancellation, and progress are unimplemented for TCP.
- No TCP observations or scan configuration are written to SQLite. Existing evidence transaction and rollback tests cover hostname and HTTP imports only. Phase 6 persistence, rollback, and audit acceptance cases remain open.
- The repository asserts operator identity locally and uses an approval expiry. Early revocation is an open policy decision.

See the [security requirements](SECURITY.md) and [testing plan](TESTING.md).

## Verified offline commands

```powershell
autorecon ports --help
autorecon ports --target 192.0.2.0/24
autorecon scan --target example.test --dry-run
autorecon config show
```

The `ports` preflight returns `3` for the example CIDR. New regression cases verify that a hostname, IPv4 address, IPv6 CIDR, and an invalid CIDR trigger no DNS lookup, TCP connection, subprocess launch, or file creation. The existing general dry-run test now also guards DNS and socket calls. These tests cover offline behavior only.

To check a target against an actual assessment, replace `YOUR_ASSESSMENT_UUID` with its UUID and use the path to its database.

```powershell
autorecon ports --target 192.0.2.0/25 --scope-db assessment.sqlite3 --assessment-id YOUR_ASSESSMENT_UUID --authorized --dry-run
```

A successful check reports the pinned revision. Tests cover excluded and out-of-scope targets, missing acknowledgement, expired and unknown assessments, and unchanged database bytes. The dry run performs no DNS lookup and records no observations or audit events.

## Verification results

On Windows, 165 Python tests passed, including the localhost dashboard integration. All 59 Vitest tests and three Playwright viewport tests in Edge passed. Ruff lint and formatting, `pip check`, TypeScript, and the production build passed. CLI verification accepted an in-scope hostname, rejected an out-of-scope IP, and preserved the demo database hash. Pytest emitted one Starlette test-client deprecation warning. Playwright's Node processes warned that `FORCE_COLOR` overrides `NO_COLOR`.
