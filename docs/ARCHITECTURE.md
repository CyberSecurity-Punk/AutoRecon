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
    Commands --> Tools["Local executable version checks"]
    Commands --> Errors["Exit code and diagnostic presentation"]
```

## Planned responsibilities

Keep CLI presentation, policy, evidence processing, storage, and report rendering in distinct components. Policy owns scope decisions. Typed domain models represent approvals, assets, endpoints, and observations. Evidence processing normalizes and deduplicates observations while preserving provenance. The repository owns persistence and history. Reporting reads a consistent assessment snapshot.

The following diagram shows the intended relationship between policy and stored evidence. It describes a decision and reporting boundary. These components remain unimplemented.

```mermaid
flowchart TD
    Approval["Engagement approval and scope revision"] --> Policy["Authorization and scope policy"]
    Candidate["Candidate target or supplied observation"] --> Policy
    Policy --> Decision["Decision with reason and scope revision"]
    Decision --> Audit["Scope audit record"]
    Decision -->|Accepted evidence| Evidence["Evidence normalization"]
    Evidence --> Repository["Assessment repository"]
    Audit --> Repository
    Repository --> Snapshot["Consistent assessment snapshot"]
    Snapshot --> Reports["HTML, Markdown and JSON reports"]
```

The original design also reserves an orchestration layer, resource limits, execution state, and cancellation for later phases. The current application has no assessment scheduler or network execution path. See [module responsibilities](MODULES.md), [security](SECURITY.md), and the [persistence design](DATABASE.md).
