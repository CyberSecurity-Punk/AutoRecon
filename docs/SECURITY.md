# Security requirements

## Current behavior

Assessment commands are offline syntax and configuration checks. `tools` invokes fixed local version commands with timeouts and a limited child environment. Target text is absent from those command arguments. Configuration display redacts custom text and paths. Debug output shows exception categories and code locations.

## Mandatory policy for future target contact

1. **Validity.** Parse and normalize domain names, IPv4 and IPv6 addresses, CIDRs, and applicable URLs. Accept a CIDR only when its prefix and network boundary are valid. Syntax conveys no permission.
2. **Authorization.** Record the explicit acknowledgement, the approval reference, the approved activities, and the authorization window. An acknowledgement records the operator's assertion. Actual permission must exist independently.
3. **Scope.** Require a positive match against an approved scope revision. Apply exclusions before acceptance. Domain matching uses whole labels, with subdomains included only by explicit approval. A range must be fully contained in an approved range. Private or public addressing alone conveys no permission.
4. **Destination changes.** Require a scope decision for resolved IPv4 and IPv6 addresses and for any redirect destination. Unresolved or ambiguous destinations, mixed allowed and excluded answers, and scope changes that cannot be verified must fail closed. The future design must show that the destination assessed is the same destination used. Discoveries, aliases, and redirects confer no additional scope.
5. **Audit.** Record the assessment ID, scope revision, time, decision, and reason. Keep authorization references and evidence access restricted. Exclude credentials, sensitive headers, and URL query strings from routine diagnostics.

An operator can stop work, and a canceled or partial assessment must retain its true coverage state. Resource limits, timeouts, and scope checks are release requirements for any feature that contacts targets. Exploitation, credential brute-forcing, stealth, and evasion are outside the project requirements.

## Phase 3 design decisions

- The assessment operator confirms permission and acknowledges the approved boundaries. Only the recorded operator may revise the scope. This is a local identity assertion. AutoRecon does not verify a person's identity or legal ownership.
- Keep immutable numbered revisions with a previous revision reference, approval time, explicit acknowledgement, updated boundaries, and a reason. Each assessment keeps its original revision. Use an expiry time and treat the validity window as starting at approval and ending before expiry. Revocation remains a separate design decision.
- Match normalized domain labels, with subdomains explicitly opted in. Address permission is independent of domain approval. Every supplied A and AAAA answer must be valid and covered by an approved address range with exclusions taking precedence. Reject missing, malformed, or partially covered evidence. Reject scoped IPv6 literals and IPv4-mapped IPv6 addresses to avoid address-family ambiguity.
- Assess an observed peer against the same address evidence and approved scope. For a future live transport, validation must apply to the real destination immediately before contact and to the observed peer. An earlier lookup is insufficient to prevent DNS rebinding. The offline implementation makes no claim about live transport enforcement.
- Accept evidence for a redirect only within the same approved HTTP or HTTPS origin. Resolve relative references against the supplied source and consider scheme, hostname, and effective port. Reject cross-origin destinations, unsupported schemes, user information, and excluded hosts or addresses. Web origins use ASCII DNS names or canonical IP literals. Ambiguous hostname forms are rejected. The review does not issue or follow requests.
- Keep authorization, scope revision, target, DNS, peer, redirect, and cleanup events with UTC timestamps and stable reason codes. Store opaque references in audit events. Omit raw URLs, query strings, headers, credentials, and free-form notes. Keep the database in a directory with restricted access.
- Set audit retention to 90 days by default and make it configurable. Expiry makes events eligible for explicit cleanup. Cleanup reports the affected count and records it in the same transaction. Scope revisions and assessment bindings survive audit cleanup.

See [testing](TESTING.md) for offline policy acceptance fixtures and the [database design](DATABASE.md) for stored fields.
