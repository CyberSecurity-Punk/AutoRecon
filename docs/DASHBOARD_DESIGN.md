# AutoRecon Dashboard design system

## Visual direction

Use the first reference's strong visual hierarchy for overview metrics, the second's table with a right-side detail panel, and the third's compact filtering and audit table. The AutoRecon version uses a flat, dark slate palette, restrained teal selections, light borders, and a text-first audit feed. Keep active selections above decorative elements. Use a simple AutoRecon wordmark and original mark as local assets.

## Application shell and navigation

A persistent `AppSidebar` shows the AutoRecon mark and name, four labeled destinations, and a footer for database connection status and the installed dashboard version. The collapsed rail keeps accessible labels and active states. `Topbar` shows the current page title, `AssessmentSelector`, selected assessment identifier, `ScopeRevisionBadge`, `DatabaseStatus`, and Refresh. Refresh reloads read-only data for the current assessment and preserves the requested view and filters.

```mermaid
flowchart TD
    Select["Select an existing assessment"] --> Overview["Overview and scope history"]
    Select --> Hosts["Hostnames"]
    Select --> HTTP["HTTP Observations"]
    Select --> Audit["Audit"]
    Hosts --> HostDetail["Hostname detail drawer"]
    Hosts -->|View hostname rejections| Audit
    HTTP --> ObservationDetail["Observation detail drawer"]
    Audit --> AuditDetail["Audit event detail drawer"]
```

Use the selected assessment, sort, and page as navigable state. Keep hostname queries and evidence filters in view state. Switching assessments clears prior rows and details before loading the new binding. Discard responses from requests for the previous assessment. On first launch with a ready database, show the selector before loading an assessment. Keep the shell available when the database is unavailable so the user can retry.

## Page specifications

### Overview

- Show accepted hostnames, retained hostname rejection decisions, HTTP observations, reported 2xx, 3xx, 4xx and 5xx responses, and retained audit events as two groups of compact stat cards. Label counts by their units. Show hosts with and without HTTP observations as a coverage pair.
- Show HTTP response categories as a labeled bar chart. Include 1xx when present and preserve 403 and 503 counts. Show accepted hostnames by source in a horizontal bar chart and label overlapping source counts.
- Show accepted hostname first-seen counts and retained audit activity over UTC days. Provide the `7 / 30 / 90 days` control for daily charts. Label missing data and use zero only for empty buckets in a successful query.
- Show the latest retained audit events with timestamp, event type, decision, scope revision, and reason. Display target as `Not recorded` when it is absent. Link to Audit and keep bounded scope history on Overview.
- Display the full assessment ID in the context panel. Use `Target not recorded` and `Assessment status not recorded` for unavailable fields. Show the computed scope approval status separately. Label the retained acknowledgement timestamp `Recorded start`; use `Not recorded` when absent.

### Hostnames

- Show canonical hostname, source labels, first seen, assessment ID, scope revision, validation decision, provenance count, and HTTP evidence state. Use an ID suffix in the table with access to the full value in the detail drawer. Display `Accepted` for rows from the accepted inventory.
- Search by hostname and filter by source or presence of HTTP evidence. Sort by hostname or first seen. Use an `Accepted hostnames` view and a `View hostname rejections` route to Audit with hostname-import and denied filters. Rejected values have no hostname row or raw target to display.
- The detail drawer shows canonical and original spellings, source labels, first seen, individual observation times, assessment ID, and pinned scope revision. Show paged HTTP observations. Individual audit events have no hostname link; provide access to assessment audit activity.

### HTTP Observations

- Show hostname, scheme and port, reported outcome, exact HTTP status, response time, TLS status, observation timestamp, and pinned revision. Filter by hostname, scheme, reported outcome, status family, exact code, reported TLS status, and date range. Sort by observation time, hostname, or HTTP status.
- The detail drawer shows the selected record, reported timing, supplied final origin, allowed response metadata, reported TLS validity and expiry, source, error category, and a link to the hostname's observation history. Label the evidence as imported. A null HTTP status remains missing and the stored outcome is still visible.
- For HTTP display `TLS not applicable`. For HTTPS show `Reported valid`, `Reported invalid`, or `Not recorded` according to supplied evidence. Show supplied expiry separately. Previously accepted hostnames without observations remain visible on Hostnames as `No observation`. Filtered observation results leave that state unchanged.

### Audit

- Show timestamp, kind, decision, target availability, pinned scope revision, and reason. Filter by date, kind, decision, and reason. Show a fixed pinned revision control. Earlier revision summaries remain on Overview in the bounded scope history.
- The detail drawer shows all approved event fields with assessment ID and revision. Show `Target not recorded` for the current audit schema. Use explicit labels `Allowed`, `Denied`, and `Unrecorded`. Viewing and filtering preserve the evidence.

## Design tokens

| Token | Value | Intended use |
|---|---|---|
| Canvas, sidebar | `#0C141C`, `#101B24` | App backdrop and navigation |
| Surface, raised | `#15222D`, `#1B2A36` | Cards, tables, drawer and hover backgrounds |
| Divider, control outline | `#293C4C`, `#607789` | Decorative rules and visible interactive boundaries |
| Text, muted text | `#E7F0F5`, `#A9BBC9` | Headings and body, secondary labels and placeholders |
| Accent and focus | `#5DE2C5` | Active selection, links, focus ring |
| Accent fill and text | `#163D3A`, `#D6FCF2` | Selected row, badge, and navigation state |
| Success | `#A0E8B7` on `#17352A` | Accepted and reported valid states |
| Warning | `#FFD085` on `#3C2D1B` | Expiry warnings and caution states |
| Danger | `#FFB2BA` on `#44262D` | Rejected decisions and failed states |
| Informational | `#B4DBFF` on `#203649` | Scope revision and reported information |
| Neutral | `#B9C7D3` on `#283643` | `No observation` and `Not recorded` |
| Chart series | `#5DE2C5`, `#B4DBFF`, `#FFD085`, `#FFB2BA`, `#B9C7D3` | Named series with a visible legend and values |

Use local system sans-serif for UI text and `ui-monospace, Consolas, monospace` for identifiers. Use tabular numerals in metrics and dates. Suggested type and line-height pairs in pixels are 28/36 for page titles, 18/26 for sections, 14/20 for body and table text, and 13/18 for captions. Start with 4, 8, 12, 16, 24, and 32 px spacing steps. Use 8 px control radius, 12 px panel radius, a 1 px border, 40 px desktop controls, 44 px touch controls, and a 2 px focus ring with a 2 px offset. Use flat surfaces and subtle hover or selected fills.

## Component inventory

| Component | Contract and behavior |
|---|---|
| `AppSidebar` | Product mark, section links, collapsible rail, status, and version. Set `aria-current` on the active link. |
| `Topbar` | Page heading, active assessment, scope badge, database status, and read-only Refresh. |
| `AssessmentSelector` | Keyboard-accessible existing-assessment selector. Shows the ID, available recorded start, scope state, and revision. |
| `ScopeRevisionBadge` | Text label with the pinned revision number from the response context. Use it in rows and drawers. |
| `StatCard` | Label, actual count or unavailable state, and the unit when clarification is needed. |
| `ChartCard` | Title, units, legend, time window where applicable, and accessible data summary. |
| `DataTable` | Semantic table, sortable headers, stable row keys, and labeled details buttons. |
| `SearchInput` | Labeled text search, clear action, and cancellation of superseded requests. |
| `FilterDropdown` | Labeled options with explicit `All` state and visible selection. |
| `DateRangeFilter` | Labeled start and end inputs, UTC indication, and range validation. |
| `DetailDrawer` | Selection context, searchable text where applicable, close action, and focus management. |
| `StatusBadge` | Text plus color or icon. Map only from recorded outcomes and explicitly defined UI states. |
| `EmptyState` | Separate messages for an empty assessment, missing evidence, and zero filtered matches. |
| `ErrorState` | Safe local message, retry action, and retained assessment context when known. |
| `LoadingSkeleton` | Reserves the visible layout while the corresponding region is busy. |
| `Pagination` | Previous and next, current page, result range, and per-page control. Every control has an accessible name. |
| `DatabaseStatus` | Text and icon for ready, unconfigured, unavailable, or incompatible. Suppress filesystem paths. |

## Responsive and accessible behavior

| Width | Layout |
|---|---|
| 1280 px and up | Persistent 224 px sidebar, wide tables, and a 360–416 px right-side detail panel when space allows. |
| 768–1279 px | Collapsible 64 px rail, reduced visible columns, and a right-side overlay drawer. Keep full row values in the detail view. |
| Under 768 px | Compact navigation, stacked summary cards, horizontally scrollable tables, and a full-screen detail view. |

Use one page heading, labeled controls, semantic table headers with `aria-sort`, and keyboard-operable row detail actions. Announce loading, refresh results, and errors without moving focus unnecessarily. For overlay dialogs, move focus inside, preserve the tab sequence within the modal, close on Escape, and restore focus to the invoking control. A docked detail panel stays non-modal. Respect reduced-motion settings. [Modal dialog keyboard guidance](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)

Target WCAG 2.2 AA. Require a contrast ratio of at least 4.5:1 for normal text and 3:1 for visible functional boundaries and focus indicators. Verify the built components, including hover, selected, and focus states. Provide data summaries alongside charts. [WCAG text contrast guidance](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)

Keep loading, unavailable data, filtered zero matches, and evidence not recorded distinct. Handle incompatible or unconfigured local databases with a safe message and Retry. At compact widths, each evidence table shows a horizontal scrolling hint and keeps the labeled scroll region keyboard-focusable. Long hostnames and reason codes wrap in the table and drawer, and details, pagination, and export controls retain touch-sized targets. Overview stat values align across each card row and the chart increases spacing between date labels.

### CSV export

Hostnames, HTTP Observations, and Audit each provide an **Export CSV** button beside the table heading. It downloads every record matching the applied filters in the current sort order, independently of the visible table page. The filename contains the dataset, full assessment ID, and pinned revision. Those identifiers appear in each exported row's context columns.

The control announces progress, enables keyboard cancellation, and restores focus when the download starts or the user cancels. Changing the assessment, dataset, or filters cancels an in-progress export. The browser offers a download after all matching pages pass validation. An import or audit cleanup can change the results and trigger a retry. A snapshot identifier or a single-transaction stream would let an export continue when evidence is changing. [API contract](DASHBOARD_API.md) · [Security](DASHBOARD_SECURITY.md)
