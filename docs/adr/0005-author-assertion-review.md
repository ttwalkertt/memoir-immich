# 0005 — Author review of extracted assertions

**Status** Accepted for M1.

**Decision** Keep extractions and their quoted transcript evidence immutable. Append each local author decision to an assertion-specific revision history. A correction supplies new evidence in the author’s own wording and confirms that wording. Confirm and reject apply to the wording current at the reviewed revision.

**Consequences** Older databases require only a new history table. Session retrieval derives the current review state and wording from its events. The local audit view retains every revision. The model sees the current decisions alongside the original transcript. Model-proposed corrections keep their own review state until the author acts. No review action grants or exercises external inference permission.
