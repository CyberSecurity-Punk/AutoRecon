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

## Pending

- [ ] Reconcile the scaffold against the Phase 0 specifications when those files are available.
- [ ] Verify version checks with installed Subfinder, ProjectDiscovery HTTPX, and Nmap binaries.
- [ ] Verify installation and the test suite on Linux.
- [ ] Review Phase 2 before beginning Phase 3.
