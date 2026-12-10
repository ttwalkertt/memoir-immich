# Memoir records

The first Alembic revision creates one application table, `media_reference`. Its primary key is a local UUID, and the pair of logical repository UUID and Immich asset UUID is unique. Database initialization creates an empty schema. Read-only CLI operations return references without inserting rows. A metadata timestamp describes the file and may record when a photograph was scanned.

## Implemented interview records

Revision `0002_interviews` adds a session linked to one existing or newly created media reference. Each ordered turn stores the original user wording, submission time, assistant wording, reply time and the generating model. The pair of turn UUID and speaker identifies a single source message. The turn UUID also serves as the stable submission request ID. Times are UTC.

Each extracted assertion stores its own UUID, the turn UUID, claim, origin, speaker, exact evidence quote and proposed review state. The source photograph is reachable through the session. The turn records which provider/model performed extraction, including successful extractions with zero claims. A proposed correction points to an earlier assertion in the same session. Both versions and both evidence quotes remain retrievable.

Revision `0003_assertion_reviews` adds one append-only table. Each event links to its extracted assertion and records the single author's decision, optional exact replacement wording, UTC timestamp, request UUID and assertion revision. The extraction's original claim, origin, quote and source turn remain available. The latest decision determines review state; the latest correction supplies current wording. With no events the extracted wording remains proposed. A model-proposed correction and an explicit author decision have separate provenance.

## Broader conceptual model

| Record | Links and meaning |
| --- | --- |
| Project | Owns the interview, memoir entities, selections and narrative versions |
| Media reference | Links a selected photograph to its source. Later add project membership, availability and dated metadata snapshots |
| Person, place, event | Loosely typed entities linked from recollections. Allow aliases, ambiguous identity and later reversible merges |
| Interview session | Tracks purpose, selected photo references, ordering and a durable resume point |
| Interview message | Immutable speaker, wording, sequence, time and photo selection in a session |
| Recollection | A remembered account grounded in one or more messages. Can mention several people, places or events |
| Assertion | A specific claim with subject, predicate, value or entity, provenance and review state |
| Relationship | Typed connection among entities, photos or accounts, with supporting evidence and independent review |
| Evidence | Message and quoted span, source photograph, metadata snapshot or versioned external source |
| Narrative document | Story notes and immutable chapter revisions with source links per paragraph and author/model provenance |

Keep origin separate from review. A direct user statement, imported metadata, model observation and model inference are different origins. Proposed, user-confirmed, disputed, superseded and rejected are review states. Confirmation records the author's acceptance of the account. Store conflicting claims side by side with links. Preserve original evidence and link corrections to superseded claims.

Retain original date wording with optional bounds and precision. Unknown participants and approximate dates are valid. A missing or reimported photograph leaves memoir evidence intact. Require review before remapping a reference. Interview writes use short transactions and sequence checks. Cross-session synthesis and narrative revisions are future increments.
