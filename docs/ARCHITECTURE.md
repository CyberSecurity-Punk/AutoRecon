# AutoRecon architecture

## Implemented components

Both entry points load the same Typer application. The root callback prints the Rich startup screen and prepares local directories when invoked without a subcommand. Commands share configuration resolution and error presentation. Assessment command placeholders perform local validation. The external tool checker is isolated in its own module and invokes local version commands.

```mermaid
flowchart TD
    Entry["autorecon or python -m autorecon"] --> CLI["Typer command registration"]
    CLI --> Startup["Rich startup and application logging"]
    CLI --> Commands["Command handlers"]
    Startup --> Config["YAML and Pydantic settings"]
    Commands --> Config
    Startup --> Paths["Local directory utilities"]
    Commands --> Preflight["Offline syntax and path validation"]
    Preflight --> Paths
    Commands --> HostnameImport["Local hostname file import"]
    HostnameImport --> ScopeReview["Pinned scope review and SQLite evidence"]
    Commands --> HTTPImport["Local HTTP observation import"]
    HTTPImport --> ScopeReview
    Commands --> Tools["Local executable version checks"]
    Commands --> Errors["Exit code and diagnostic presentation"]
```

## Phase 3 policy boundary

Keep CLI presentation, policy, evidence processing, storage, and report rendering in distinct components. Policy owns scope decisions. Typed domain models represent approvals, assets, endpoints, and observations. Evidence processing normalizes and deduplicates observations while preserving provenance. The repository owns persistence and history. Reporting reads a consistent assessment snapshot.

The offline scope review separates policy evaluation from SQLite storage. The storage layer binds each assessment to an immutable scope revision, records decisions, and performs explicit audit cleanup. The policy layer evaluates supplied target, DNS, observed-peer, and redirect evidence. The CLI retains its offline preflight behavior. Reporting and the general assessment repository remain planned.

```mermaid
flowchart TD
    Approval["Engagement approval and scope revision"] --> Policy["Authorization and scope policy"]
    Candidate["Supplied target, DNS, peer or redirect evidence"] --> Policy
    Policy --> Decision["Decision with reason and scope revision"]
    Decision --> Audit["SQLite audit event"]
    Approval --> Archive["SQLite scope revision and assessment binding"]
    Archive --> Policy
```

Evidence comes from the caller or an offline fixture. The review can compare a supplied peer with a caller-selected address from the same scoped answer set, and records the outcome before it returns. The review has no live resolver or network transport. It provides no proxy, pooling, redirect following, or connection-time verification. The original design also reserves resource limits, execution state, and cancellation for later phases. See [module responsibilities](MODULES.md), [security](SECURITY.md), and the [persistence design](DATABASE.md).

## Hostname evidence import

The CLI reads bounded records from a local UTF-8 file. The scope store loads the assessment's immutable revision, evaluates each normalized hostname, and commits accepted observations with audit decisions in one transaction. Dry-run preflight reads the existing scope database in read-only mode. The local tool checker stays separate from import.

HTTP observation import reuses the read-only assessment preflight and file reader. The store checks that a hostname was previously accepted in the same assessment before reviewing its supplied origin and address evidence. Accepted observations and redacted audit decisions commit together. HTTPX remains a separate version check. There is no HTTP transport, request scheduler, or rate-limiting runtime in this importer.
