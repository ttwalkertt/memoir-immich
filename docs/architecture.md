# Architecture

The service runs beside its SQLite file on the author’s Mac or Ubuntu workstation. A client invokes typed operations. Those operations honor the configured Immich account’s access, retrieve data through Immich’s HTTPS API and eventually save interview evidence in a local transaction. Clients and LLM providers can change without replacing the archive.

| Owner | Responsibilities |
| --- | --- |
| Immich | Original assets, identifiers, source metadata and display previews |
| Memoir | Local references, authorization, evidence, review status, revision history and explicit retrieval |
| LLM | Questions, observations, inferences, proposed connections and prose |
| Author | Selection, corrections, confirmation and consent for external inference |

The private design supplied with the original working copy remains authoritative. It includes private conversation links and is preserved outside Git. This document carries the implementation-relevant decisions for public clones.

## Current boundary

The CLI opens the adapter and calls the same typed photo operations a later host could expose. Each connection verifies the stable server version and API key. All still photographs accessible through the configured account are authorized for local use. Listing uses image-filtered metadata search and opaque pagination cursors, returning up to 25 photographs per call. Direct metadata and preview reads accept an accessible asset ID independently of discovery. Preview retrieval verifies the returned metadata identity and image type first. Immich enforces access on every request. Previews stay in memory. External inference requires separate consent. Each reference includes the logical installation UUID independent of URL.

The conversation interface accepts ordered messages with optional photo bytes, tool schemas and an optional output schema. A response can carry text, structured data and correlated tool calls. Future callers must validate model-proposed arguments and outputs against their declared schemas and enforce authorization before execution. The contract itself executes nothing.

## Design reconciliation

The supplied architecture prefers a qualified existing connector, then a version-generated client. It also anticipates metadata search and cursor pagination for discovery. This bootstrap uses a digest-checked, generated HTTP route contract and a small Python adapter. A full generated SDK or existing connector has not been qualified. Account-scoped reads and bounded discovery supersede the private baseline’s per-photo approval requirement. The owner’s revised decision is recorded in [ADR 0003](adr/0003-account-photo-access.md).

The supplied pilot extends through chapter revision, platform qualification and recovery. M1 ends earlier, at a resumed interview backed by durable evidence. Both milestones preserve the same data ownership and privacy boundaries.
