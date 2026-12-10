# Architecture

The service runs beside its SQLite file on the author’s Mac or Ubuntu workstation. A client invokes typed operations. Those operations enforce photo selection, retrieve data through Immich’s HTTPS API and eventually save interview evidence in a local transaction. Clients and LLM providers can change without replacing the archive.

| Owner | Responsibilities |
| --- | --- |
| Immich | Original assets, identifiers, source metadata and display previews |
| Memoir | Local references, authorization, evidence, review status, revision history and explicit retrieval |
| LLM | Questions, observations, inferences, proposed connections and prose |
| Author | Selection, corrections, confirmation and consent for external inference |

The private design supplied with the original working copy remains authoritative. It includes private conversation links and is preserved outside Git. This document carries the implementation-relevant decisions for public clones.

## Current boundary

The CLI opens the adapter and calls the same typed photo operations a later host could expose. Each connection verifies the stable server version and API key. Listing reads explicit approved IDs in order, bounded to 25 per call. Metadata retrieval verifies the returned identity. Previews stay in memory. Search, albums, originals and unselected assets are outside this increment. Each reference includes the logical installation UUID independent of URL.

The conversation interface accepts ordered messages with optional photo bytes, tool schemas and an optional output schema. A response can carry text, structured data and correlated tool calls. Future callers must validate model-proposed arguments and outputs against their declared schemas and enforce authorization before execution. The contract itself executes nothing.

## Design reconciliation

The supplied architecture prefers a qualified existing connector, then a version-generated client. It also anticipates metadata search and cursor pagination for discovery. This bootstrap uses a digest-checked, generated four-operation HTTP route contract and a small Python adapter. A full generated SDK or existing connector has not been qualified. Manual ID selection exercises the architecture’s fallback and avoids library-wide discovery. Revisit client reuse and filtered search before broadening the API surface.

The supplied pilot extends through chapter revision, platform qualification and recovery. M1 ends earlier, at a resumed interview backed by durable evidence. Both milestones preserve the same data ownership and privacy boundaries.
