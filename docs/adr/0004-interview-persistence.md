# 0004 — Durable interview evidence and resumable extraction

**Status** Accepted for the single-photograph M1 interview.

**Decision** Keep one immutable photo reference per session. Commit the submitted message before inference, the model reply before extraction, and the validated assertion batch with its completion marker. Identify evidence by turn UUID, speaker and exact quotation. Store origin, proposed review state and generating model independently. Permit a proposed correction to reference an earlier assertion in the same session.

**Consequences** A fresh process can reconstruct the interview using SQLite and the logical Immich reference. Earlier evidence survives an extraction failure or conflicting recollection. Expected sequence and request IDs guard retries. SQLite transactions finish before network calls. Concurrent processing may repeat provider work, but only one reply and extraction are retained for each turn.
