"""Two independent interpreters use the normal CLI and a shared SQLite file."""

import io
import json
import multiprocessing
import sqlite3
from contextlib import contextmanager, redirect_stdout
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from alembic import command
from sqlalchemy import URL, create_engine

from memoir.cli import main
from memoir.config import Settings
from memoir.domain.interview import Extraction, InterviewError
from memoir.domain.media import MediaReference, Photograph
from memoir.integrations.llm import Reply
from memoir.repositories.database import database_status, initialize, migration_config
from memoir.repositories.interviews import Interviews
from memoir.services.interview import continue_turn
from memoir.smoke import _color_target

FIRST = "It was probably in spring, near the old jetty."
SECOND = "Actually it was autumn; I remember the falling leaves."
FIRST_QUESTION = "What do you remember about the jetty?"


def _cli(*args):
    output = io.StringIO()
    with redirect_stdout(output):
        assert main(list(args)) == 0
    return output.getvalue().strip()


def _interview_process(path, ref, session_file, restart):
    """Use only persistent inputs; construct fresh provider and photo doubles."""
    settings = Settings.model_validate(
        {
            "database": path,
            "url": "https://photos.invalid/api",
            "api_key": "synthetic",
            "repository_id": ref.repository_id,
            "llm_provider": "openai",
            "llm_model": "synthetic",
            "llm_api_key": "synthetic",
        }
    )
    _, image = _color_target()
    image.reference = ref

    class Photos:
        def asset(self, asset_id):
            assert asset_id == ref.asset_id
            return Photograph(
                reference=ref,
                filename="fixture.png",
                file_created_at="2000-01-01T00:00:00Z",
            )

        def preview(self, asset_id):
            assert asset_id == ref.asset_id
            return image

    @contextmanager
    def connect(settings):
        yield Photos()

    class Interviewer:
        def respond(self, turn):
            if turn.output_schema:
                data = json.loads(turn.context[-1].text)
                quote = data["current_exchange"]["user"]
                prior = data["prior_assertions"]
                assert quote == (SECOND if restart else FIRST)
                return Reply(
                    structured={
                        "assertions": [
                            {
                                "claim": "Season recalled as autumn"
                                if restart
                                else "Tentative season: spring",
                                "origin": "user_statement",
                                "speaker": "user",
                                "quote": quote,
                                "corrects": prior[0]["id"] if restart else None,
                            }
                        ]
                    }
                )
            assert turn.context[-1].images == (image,)
            if restart:
                assert [(m.role, m.text) for m in turn.context[-3:]] == [
                    ("user", FIRST),
                    ("assistant", FIRST_QUESTION),
                    ("user", SECOND),
                ]
                assert "Tentative season: spring" in turn.context[1].text
                return Reply(text="What else about autumn at the jetty comes to mind?")
            return Reply(text=FIRST_QUESTION)

    with (
        patch("memoir.cli.commands.Settings.load", return_value=settings),
        patch("memoir.cli.interview.OpenAIModel", return_value=Interviewer()),
        patch("memoir.cli.interview.connect", connect),
        patch("sys.stdin", io.StringIO(SECOND if restart else FIRST)),
    ):
        if restart:
            sid = session_file.read_text()
            saved = json.loads(_cli("interview", "show", sid))
            assert saved["turns"][0]["user_text"] == FIRST
            assert saved["assertions"][0]["quote"] == FIRST
        else:
            _cli("db", "init")
            sid = _cli("interview", "start", str(ref.asset_id))
            session_file.write_text(sid)
        answer = _cli("interview", "reply", sid, "--send-context")
        assert ("autumn" in answer) if restart else answer == FIRST_QUESTION


def test_cold_restart_resumes_from_saved_transcript_and_assertions(tmp_path):
    db = tmp_path / "memoir.db"
    session_file = tmp_path / "session-id"
    ref = MediaReference(repository_id=uuid4(), asset_id=uuid4())
    for restart in [False, True]:
        process = multiprocessing.get_context("spawn").Process(
            target=_interview_process, args=(db, ref, session_file, restart)
        )
        process.start()
        process.join(timeout=30)
        if process.is_alive():
            process.kill()
            process.join()
            pytest.fail("Interview process did not exit.")
        assert process.exitcode == 0
    saved = Interviews(db).load(UUID(session_file.read_text()))
    first, correction = saved.assertions
    assert saved.photograph == ref
    assert [t.sequence for t in saved.turns] == [1, 2]
    assert [t.user_text for t in saved.turns] == [FIRST, SECOND]
    assert correction.corrects == first.id
    for claim, turn in zip(saved.assertions, saved.turns, strict=True):
        assert claim.turn_id == turn.id
        assert claim.quote == turn.user_text
        assert claim.origin == "user_statement" and claim.review == "proposed"
        assert turn.extractor == turn.interviewer == "openai/synthetic"
        assert turn.answered_at and turn.submitted_at


def test_upgrade_and_recover_failed_extraction(tmp_path):
    path = tmp_path / "old.sqlite"
    ref = MediaReference(repository_id=uuid4(), asset_id=uuid4())
    media_id = uuid4().hex
    engine = create_engine(URL.create("sqlite", database=str(path)))
    with engine.begin() as db:
        cfg = migration_config()
        cfg.attributes["connection"] = db
        command.upgrade(cfg, "0001_media_reference")
        db.exec_driver_sql(
            "INSERT INTO media_reference VALUES (?,?,?)",
            (media_id, ref.repository_id.hex, ref.asset_id.hex),
        )
    engine.dispose()
    assert database_status(path) == "migration required"
    initialize(path)
    store = Interviews(path)
    sid = store.start(ref)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT media_id FROM interview_session").fetchone() == (
            media_id,
        )
    request = uuid4()
    store.submit(sid, request, 0, FIRST)
    store.submit(sid, request, 0, FIRST)
    with pytest.raises(InterviewError):
        store.submit(sid, request, 0, "changed")
    with pytest.raises(InterviewError):
        store.submit(sid, uuid4(), 1, "another")
    store.answer(request, FIRST_QUESTION, "model-A")
    store.answer(request, "concurrent reply", "other")
    draft = {
        "claim": "possibly spring",
        "quote": "probably in spring",
        "origin": "user_statement",
        "speaker": "user",
        "corrects": None,
    }
    for invalid in [
        dict(draft, quote="invented"),
        dict(draft, corrects=str(uuid4())),
        dict(draft, speaker="assistant"),
    ]:
        with pytest.raises(InterviewError):
            store.save_extraction(
                sid,
                request,
                Extraction.model_validate({"assertions": [draft, invalid]}),
                "model-B",
            )
        pending = store.load(sid)
        assert pending.assertions == []
        assert pending.turns[0].assistant_text == FIRST_QUESTION
        assert pending.turns[0].extractor is None

    class Extractor:
        def respond(self, turn):
            assert turn.output_schema
            return Reply(structured={"assertions": [draft]})

    def no_preview(ref):
        pytest.fail("Extraction retry must use the saved transcript")

    continue_turn(store, sid, request, Extractor(), "model-B", no_preview)
    continue_turn(store, sid, request, None, "unused", no_preview)
    assert len(store.load(sid).assertions) == 1
    with pytest.raises(InterviewError):
        store.submit(sid, uuid4(), 0, SECOND)
