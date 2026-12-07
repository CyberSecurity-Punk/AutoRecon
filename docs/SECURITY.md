# Security requirements

## Current behavior

Assessment commands are offline syntax and configuration checks. `tools` invokes fixed local version commands with timeouts and a limited child environment. Target text is absent from those command arguments. Configuration display redacts custom text and paths. Debug output shows exception categories and code locations. Application logs are available, but there is currently no authorization or scope audit record.

## Mandatory policy for future target contact

1. **Validity.** Parse and normalize domain names, IPv4 and IPv6 addresses, CIDRs, and applicable URLs. Accept a CIDR only when its prefix and network boundary are valid. Syntax conveys no permission.
2. **Authorization.** Record the explicit acknowledgement, the approval reference, the approved activities, and the authorization window. An acknowledgement records the operator's assertion. Actual permission must exist independently.
3. **Scope.** Require a positive match against an approved scope revision. Apply exclusions before acceptance. Domain matching uses whole labels, with subdomains included only by explicit approval. A range must be fully contained in an approved range. Private or public addressing alone conveys no permission.
4. **Destination changes.** Require a scope decision for resolved IPv4 and IPv6 addresses and for any redirect destination. Unresolved or ambiguous destinations, mixed allowed and excluded answers, and scope changes that cannot be verified must fail closed. The future design must show that the destination assessed is the same destination used. Discoveries, aliases, and redirects confer no additional scope.
5. **Audit.** Record the assessment ID, scope revision, time, decision, and reason. Keep authorization references and evidence access restricted. Exclude credentials, sensitive headers, and URL query strings from routine diagnostics.

An operator can stop work, and a canceled or partial assessment must retain its true coverage state. Resource limits, timeouts, and scope checks are release requirements for any feature that contacts targets. Exploitation, credential brute-forcing, stealth, and evasion are outside the project requirements.

## Decisions required before implementation

- Define who can approve a scope and how approvals, revisions, expiry, and revocation are represented.
- Define exact domain and subdomain rules and how explicitly approved domains relate to dynamic or third-party address ranges.
- Define the policy for IPv4-mapped IPv6, scoped IPv6 addresses, special-use addresses, and mixed DNS answers.
- Define which URL properties are part of scope and how DNS changes and redirects are verified at the boundary.
- Define authorization and audit retention, access, and redaction.

See [testing](TESTING.md) for offline policy acceptance fixtures and the [database design](DATABASE.md) for proposed audit fields.
