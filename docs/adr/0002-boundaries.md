# 0002 — Photo access and inference boundaries

**Status** Accepted for bootstrap. [ADR 0003](0003-account-photo-access.md) supersedes the photo-ID restriction and deferred search decision.

**Context** The eventual host, provider and permission to send real images to external inference remain open.

**Decision** Use provider-neutral message and tool contracts. Restrict the initial HTTPX adapter to version-matched operations, authenticated HTTPS and approved still-photo IDs. Keep previews in memory. Defer search and connector qualification to a requirement that needs them.

**Consequences** The CLI can exercise the same tools as a future host. Installing this package makes no inference calls. Each new server release requires contract review. The deployment operator must supply a scoped key and retain installation identity when the URL changes.
