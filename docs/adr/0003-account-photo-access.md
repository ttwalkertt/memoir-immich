# 0003 — Account-scoped photo access

**Status** Accepted. Supersedes the photo-selection restriction and search deferral in ADR 0002 and the corresponding instruction in the private design baseline.

**Context** The author has authorized local use of every still photograph accessible through the configured Immich account. Permission to send private material to an external inference provider requires a separate decision.

**Decision** Use the same scoped API key and verified HTTPS connection for discovery, metadata and previews. Immich controls access on each read, including locked content. Direct reads accept a known asset ID independently of search. Validate the returned ID and still-image type before fetching a preview.

**Consequences** Listing invokes the read-only `POST /api/search/metadata` operation with `filter.type.eq` set to `IMAGE`. It requests up to 10 metadata records per page, follows `assets.nextCursor`, and returns at most the requested 1–25 distinct photographs. A page budget and repeated-cursor check prevent unbounded traversal. Discovery downloads no previews and invokes no model. The installation UUID continues to identify the media source across URL changes. [Immich 3.4.2 OpenAPI contract](https://github.com/immich-app/immich/blob/v3.4.2/open-api/immich-openapi-specs.json)
