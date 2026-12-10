from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import URL, Connection, create_engine, text
from sqlalchemy.pool import NullPool

from memoir.domain.interview import (
    Assertion,
    Extraction,
    Interview,
    InterviewError,
    TranscriptTurn,
)
from memoir.domain.media import MediaReference
from memoir.repositories.database import database_status


class Interviews:
    def __init__(self, path: Path):
        if database_status(path) != "ready":
            raise InterviewError(
                "Initialize or upgrade the database with memoir db init."
            )
        self.engine = create_engine(
            URL.create("sqlite", database=str(path.resolve())),
            poolclass=NullPool,
            hide_parameters=True,
        )

    @contextmanager
    def transaction(self, *, write: bool) -> Iterator[Connection]:
        with self.engine.connect() as db:
            db.exec_driver_sql("PRAGMA foreign_keys=ON")
            db.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()

    def start(self, photo: MediaReference) -> UUID:
        sid = uuid4()
        with self.transaction(write=True) as db:
            params = {
                "id": uuid4().hex,
                "repository": photo.repository_id.hex,
                "asset": photo.asset_id.hex,
                "session": str(sid),
            }
            db.execute(
                text("""INSERT INTO media_reference(id,repository_id,asset_id)
                VALUES (:id,:repository,:asset) ON CONFLICT(repository_id,asset_id) DO NOTHING"""),
                params,
            )
            db.execute(
                text("""INSERT INTO interview_session(id,media_id)
                SELECT :session,id FROM media_reference WHERE repository_id=:repository AND asset_id=:asset"""),
                params,
            )
        return sid

    def load(self, sid: UUID) -> Interview:
        with self.transaction(write=False) as db:
            params = {"session": str(sid)}
            ref = (
                db.execute(
                    text("""SELECT m.repository_id,m.asset_id FROM media_reference m
                JOIN interview_session s ON s.media_id=m.id WHERE s.id=:session"""),
                    params,
                )
                .mappings()
                .one_or_none()
            )
            if ref is None:
                raise InterviewError("Unknown interview session.")
            turns = db.execute(
                text(
                    "SELECT * FROM interview_turn WHERE session_id=:session ORDER BY sequence"
                ),
                params,
            ).mappings()
            claims = db.execute(
                text("""SELECT a.* FROM interview_assertion a JOIN interview_turn t
                ON t.id=a.turn_id WHERE t.session_id=:session ORDER BY t.sequence,a.rowid"""),
                params,
            ).mappings()
            return Interview(
                id=sid,
                photograph=MediaReference.model_validate(ref),
                turns=[TranscriptTurn.model_validate(t) for t in turns],
                assertions=[Assertion.model_validate(c) for c in claims],
            )

    def submit(
        self, sid: UUID, request: UUID, previous_turns: int, wording: str
    ) -> None:
        if not wording.strip():
            raise InterviewError("Enter a nonempty recollection.")
        params = {
            "session": str(sid),
            "id": str(request),
            "sequence": previous_turns + 1,
            "wording": wording,
        }
        with self.transaction(write=True) as db:
            existing = db.execute(
                text(
                    "SELECT session_id, sequence, user_text FROM interview_turn WHERE id=:id"
                ),
                params,
            ).one_or_none()
            if existing is not None:
                if tuple(existing) != (str(sid), previous_turns + 1, wording):
                    raise InterviewError(
                        "Request ID already used for a different submission."
                    )
                return
            result = db.execute(
                text("""INSERT INTO interview_turn(id,session_id,sequence,user_text)
                SELECT :id,id,:sequence,:wording FROM interview_session WHERE id=:session
                AND :sequence=(SELECT count(*)+1 FROM interview_turn WHERE session_id=:session)
                AND NOT EXISTS (SELECT 1 FROM interview_turn WHERE session_id=:session AND extractor IS NULL)"""),
                params,
            )
            if result.rowcount != 1:
                raise InterviewError(
                    "Session changed or a turn is unfinished. Reload the interview and retry."
                )

    def answer(self, request: UUID, wording: str, model: str) -> None:
        if not wording.strip():
            raise InterviewError(
                "The model returned no interview reply. Retry the pending turn."
            )
        with self.transaction(write=True) as db:
            db.execute(
                text("""UPDATE interview_turn SET assistant_text=:wording, interviewer=:model,
                answered_at=CURRENT_TIMESTAMP WHERE id=:id AND assistant_text IS NULL"""),
                {"wording": wording, "model": model, "id": str(request)},
            )

    def save_extraction(
        self, sid: UUID, request: UUID, extraction: Extraction, model: str
    ) -> None:
        with self.transaction(write=True) as db:
            params = {"id": str(request), "session": str(sid), "model": model}
            row = (
                db.execute(
                    text("""SELECT user_text, assistant_text, extractor, sequence FROM interview_turn
                WHERE id=:id AND session_id=:session"""),
                    params,
                )
                .mappings()
                .one_or_none()
            )
            if row is None or row["assistant_text"] is None:
                raise InterviewError(
                    "Save the interview reply before extracting assertions."
                )
            if row["extractor"] is not None:
                return
            for claim in extraction.assertions:
                source = row[
                    "user_text" if claim.speaker == "user" else "assistant_text"
                ]
                if (
                    not claim.claim.strip()
                    or not claim.quote.strip()
                    or claim.quote not in source
                ):
                    raise InterviewError(
                        "Extracted assertion lacks an exact transcript quote. Retry extraction."
                    )
                if (claim.origin == "user_statement" and claim.speaker != "user") or (
                    claim.origin == "model_observation" and claim.speaker != "assistant"
                ):
                    raise InterviewError(
                        "Assertion origin disagrees with its speaker. Retry extraction."
                    )
                if (
                    claim.corrects
                    and not db.execute(
                        text("""SELECT 1 FROM interview_assertion a
                    JOIN interview_turn t ON t.id=a.turn_id WHERE a.id=:prior AND t.session_id=:session AND t.sequence<:seq"""),
                        {
                            "prior": str(claim.corrects),
                            "session": str(sid),
                            "seq": row["sequence"],
                        },
                    ).scalar()
                ):
                    raise InterviewError(
                        "Correction references an unknown prior assertion. Retry extraction."
                    )
                db.execute(
                    text("""INSERT INTO interview_assertion(id,turn_id,claim,origin,speaker,quote,corrects)
                    VALUES (:new,:id,:claim,:origin,:speaker,:quote,:corrects)"""),
                    {
                        **claim.model_dump(mode="json"),
                        "new": str(uuid4()),
                        "id": str(request),
                    },
                )
            db.execute(
                text("UPDATE interview_turn SET extractor=:model WHERE id=:id"), params
            )
