# AutoRecon tasks

## Phase 1

- [x] Create the Python 3.12 virtual environment, package structure, and Git repository.
- [x] Declare and install runtime and development dependencies.
- [x] Implement YAML settings, environment overrides, and application initialization.
- [x] Add application and assessment logging, custom exceptions, and directory utilities.
- [x] Add local executable version checks and a terminal availability table.
- [x] Document Windows and Linux setup and ignore local logs, results, and secrets.
- [x] Verify the Windows entry points, run Ruff, and pass the 23 offline tests.

## Phase 2

- [x] Add the Typer command group, Rich startup banner, help, version, and local tool status.
- [x] Integrate configuration selection and overrides with redacted display and validation.
- [x] Validate offline assessment inputs, dry runs, and report arguments.
- [x] Document exit codes and command availability.
- [x] Verify both Windows entry points, run Ruff and `pip check`, and pass the offline suite.

## Phase 3

- [x] Record the authorization, DNS evidence, redirect, and audit design decisions.
- [x] Store immutable operator-approved revisions and bind assessments to a revision.
- [x] Review target, DNS, peer, and redirect evidence offline and verify audit retention.
- [x] Distinguish offline DNS failure and timeout from empty evidence. Check selected addresses against peer observations and verify audit-write failure.
- [ ] Establish live connection-time enforcement and verify it independently of the offline evidence checks.

## Phase 4

- [x] Add scoped local hostname import with provenance, deduplication, transactional audit, and offline CLI checks.
- [ ] Automated passive discovery remains pending.

## Phase 5

See the [implementation audit](docs/PHASE_5_AUDIT.md) for the offline coverage and open live requirements.

- [x] Import supplied HTTP observations under the pinned scope and require earlier hostname acceptance.
- [x] Verify supplied address evidence and commit observations with redacted audit decisions.
- [ ] Live probing and transport enforcement remain pending.

## Pending

- [ ] Reconcile the scaffold against the Phase 0 specifications when those files are available.
- [ ] Verify version checks with installed Subfinder, ProjectDiscovery HTTPX, and Nmap binaries.
- [ ] Verify installation and the test suite on Linux.
- [ ] Review Phase 3 before beginning Phase 4.
