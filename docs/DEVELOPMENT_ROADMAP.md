# AutoRecon development roadmap

The original roadmap consists of 12 phases numbered 0 through 11. Phase names preserve the original plan. A planned milestone identifies a requirement, and its status records whether the workspace implements it.

| Phase | Original milestone | Workspace status |
|---|---|---|
| 0 | Documentation and architecture | Recovered from the original briefs and current workspace. Open decisions are recorded. |
| 1 | Environment and project setup | Implemented. Published as commit `417f4ee`. |
| 2 | CLI and configuration | Implemented in the workspace and tested on Windows. |
| 3 | Target validation and authorization | Planned. Offline syntax checks exist from Phase 2. Authorization and scope policy remain pending. |
| 4 | Subdomain enumeration | Planned. A command placeholder and local tool version check exist. |
| 5 | Live host detection | Planned. A command placeholder and local tool version check exist. |
| 6 | Port scanning | Planned. A command placeholder and local tool version check exist. |
| 7 | Directory discovery | Planned. A command placeholder validates an HTTP or HTTPS URL locally. |
| 8 | Multithreaded execution | Planned. Worker and rate settings are validated configuration. |
| 9 | Database and scan history | Planned. SQLite, durable history, and resume behavior remain pending. |
| 10 | Reporting system | Planned. CLI report arguments are validated. HTML, Markdown, and JSON export remain pending. |
| 11 | Testing and GitHub release | Planned. Offline tests already accompany implemented phases. |

Documentation recovery ends with Phase 0 reconciliation. Beginning Phase 3 requires a separate request. The [security requirements](SECURITY.md) and [testing plan](TESTING.md) record the open policy decisions and acceptance checks.
