# 0001 — Ownership and evidence

**Status** Accepted.

**Context** A change of conversation host or model must preserve a lifetime of memoir material.

**Decision** Keep authoritative media in Immich and memoir knowledge in service-owned SQLite with Alembic migrations. Use explicit retrieval. Preserve immutable evidence, origin, review state and corrections. Let the model perform interpretation and composition.

**Consequences** Model context must be reconstructed from durable records. Backups will need separate media and memoir recovery procedures. A scoped external media identity is the only application table needed during bootstrap.
