# AutoRecon Dashboard product requirements

## Goal

Give an operator or reviewer a local browser interface for inspecting one existing AutoRecon assessment at a time. The dashboard will show accepted hostname evidence, imported HTTP observations, the pinned scope revision, and retained assessment audit decisions.

## D0 findings

The inspected checkout has no assessment database file under the repository. The actual schema was generated using the current `ScopeReview` initializer in a disposable fixture and inspected with SQLite PRAGMAs. The fixture was then removed. Data availability in a particular operator database remains to be verified. [Schema inventory](DASHBOARD_ARCHITECTURE.md)

| Dashboard area | Existing source | Meaning |
|---|---|---|
| Assessment selector and overview | `scope_assessments`, pinned `scope_revisions`, and scoped aggregate queries | An assessment binding and evidence counts. Approval validity and workflow completion are different concepts. |
| Hostname inventory | `hostname_findings`, `hostname_observations` | Unique accepted hostnames and their supplied provenance. |
| HTTP observations | `http_observations` | Imported, reported outcomes and response metadata, including HTTP error responses. |
| Audit activity | `audit_events` | Retained, redacted events explicitly linked to the assessment and its pinned revision. |
| Scope revision history | `scope_revisions` via the assessment binding | The pinned revision and scope history through that revision. |

## Non-negotiable design rules

| ID | Rule |
|---|---|
| DASH-01 | A hostname with no recorded HTTP observation in the selected assessment displays `No observation`. A reported unreachable outcome requires an actual observation row. |
| DASH-02 | HTTP `403` and `503` are valid reported responses. Preserve their status and outcome in tables, counts, and charts. |
| DASH-03 | Each assessment keeps its original scope revision. Display that revision with every finding, including in row details and exports that contain findings. |
| DASH-04 | Audit records are evidence. The dashboard provides read access only and cannot edit, delete, or run retention cleanup on them. |
| DASH-05 | The dashboard opens the existing SQLite database for reading only. Assessment creation, scanning, authorization approval, scope changes, and database writes are outside the dashboard. |
| DASH-06 | Run the dashboard on localhost with local assets and local data. Public deployment, cloud databases, external analytics, and external data transmission are outside the dashboard. |

## Requirements and acceptance

- Open one operator-configured local SQLite file in read-only mode. Keep assessment creation, approval, imports, cleanup, and all target activity in their existing workflows.
- Provide an assessment selector and four pages for Overview, Hostnames, HTTP Observations, and Audit. Paginate lists, support bounded filters, and identify the pinned scope on every page.
- Display absence of observations distinctly from a supplied unreachable or failed result. Show outcomes as reported evidence and label whether counts represent hostnames, observation rows, or retained audit events.
- Preserve the database unchanged through dashboard startup, reads, filtering, and later local export. Keep browsing, assets, and rendering on the local machine.
- Treat provenance labels and metadata as untrusted. Return only fields needed by the application and keep filesystem paths, operator identifiers, and raw sensitive data out of responses.

## Data gaps

- Assessment bindings store IDs and a pinned revision. They have no explicit name, target, creation time, scan progress, or completion state. The UI can use an ID suffix as its label. A retained acknowledgement event may supply a timestamp, which can become unavailable after cleanup.
- Import batches and their requested base domains are not persisted as entities. Rejections can be counted from retained audit events. Their raw values are intentionally absent.
- HTTP results have standard HTTP/HTTPS ports and a final origin where supplied. Raw URLs, resolved addresses, peer evidence, certificate chains, response bodies, general port findings, device maps, and vulnerability findings are absent.
- Existing audit retention can remove older events. Risk scores, coverage percentages based on an unknown denominator, and live availability are outside the available evidence.

No dashboard schema changes are required for the proposed first release. [API](DASHBOARD_API.md) · [Interface plan](DASHBOARD_DESIGN.md) · [Security](DASHBOARD_SECURITY.md)

## D1 presentation decisions

- The assessment selector uses the existing ID, a nullable recorded start from the retained acknowledgement event, and the pinned revision. Display scope approval state as a separate field. Assessment target and workflow status have no recorded value in the current binding.
- Overview distinguishes accepted hostnames, retained hostname rejection decisions, and individual HTTP observation rows. Counts by source represent imported provenance labels and may overlap when a hostname has multiple sources.
- Hostname findings are inherently accepted. Rejection details belong to retained audit events, which contain reasons and revision references but no rejected target values. The Hostnames page links to that filtered Audit view.
- HTTP details show the final origin, reported TLS values, and allowlisted metadata. The schema provides neither a full final URL nor arbitrary safe headers or a separate detection-method field. Label the evidence as imported.
- Audit review stays pinned to the selected assessment. The applicable revision appears on each finding and audit item.
