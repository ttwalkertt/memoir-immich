"""Exercise local author review and resume with a new interpreter and provider."""

import json
import multiprocessing
import os
import subprocess
import sys
from uuid import uuid4

import pytest

from memoir.domain.interview import Extraction, InterviewError
from memoir.domain.media import MediaReference
from memoir.integrations.llm import Reply
from memoir.repositories.database import initialize
from memoir.repositories.interviews import Interviews
from memoir.services.interview import continue_turn
from memoir.smoke import _color_target


def setup_interview(path):
    initialize(path)
    store = Interviews(path)
    ref = MediaReference(repository_id=uuid4(), asset_id=uuid4())
    sid = store.start(ref)
    request = uuid4()
    store.submit(sid, request, 0, "We saw a boat. I remember summer.")
    store.answer(request, "Was the boat blue?", "interview-fixture")
    claims = [
        ("There was a boat.", "user_statement", "user", "a boat"),
        ("The boat was blue.", "model_inference", "assistant", "Was the boat blue?"),
        ("It was summer.", "user_statement", "user", "summer"),
        ("They saw the boat.", "user_statement", "user", "We saw a boat"),
    ]
    store.save_extraction(
        sid,
        request,
        Extraction.model_validate(
            {
                "assertions": [
                    {
                        "claim": claim,
                        "origin": origin,
                        "speaker": speaker,
                        "quote": quote,
                        "corrects": None,
                    }
                    for claim, origin, speaker, quote in claims
                ]
            }
        ),
        "extraction-fixture",
    )
    return store, sid


def resume_reviewed_interview(path, sid):
    store = Interviews(path)
    session = store.load(sid)
    _, image = _color_target()
    image.reference = session.photograph

    class Model:
        def respond(self, turn):
            if turn.output_schema:
                prior = json.loads(turn.context[-1].text)["prior_assertions"]
            else:
                prior = json.loads(turn.context[1].text.split("\n", 1)[1])
                assert session.turns[0].user_text in [m.text for m in turn.context]
                assert turn.context[-1].images == (image,)
            assert [p["review"] for p in prior] == [
                "confirmed",
                "rejected",
                "confirmed",
                "proposed",
            ]
            assert prior[1]["origin"] == "model_inference"
            assert prior[2]["claim"] == "It was late spring."
            assert prior[2]["quote"] == "It was late spring."
            assert prior[2]["origin"] == "author_correction"
            assert prior[2]["review_request_id"] == str(
                session.assertions[2].history[-1].request_id
            )
            if turn.output_schema:
                return Reply(structured={"assertions": []})
            return Reply(
                text=f"What else do you remember? You said: {prior[2]['claim']}"
            )

    request = uuid4()
    store.submit(sid, request, 1, "Tell me what we know.")
    result = continue_turn(
        store, sid, request, Model(), "resumed-fixture", lambda ref: image
    )
    assert result.assistant_text.endswith("It was late spring.")
    assert result.extractor == "resumed-fixture"


def test_author_review_survives_cold_restart(tmp_path):
    path = tmp_path / "memoir.db"
    store, sid = setup_interview(path)
    original = store.load(sid)

    def cli(action, *extra, wording=None):
        command = [
            os.path.join(os.path.dirname(sys.executable), "memoir"),
            "interview",
            action,
            str(sid),
            *map(str, extra),
        ]
        return subprocess.run(
            command,
            input=wording,
            text=True,
            capture_output=True,
            check=True,
            env={**os.environ, "MEMOIR_DB": str(path)},
        ).stdout

    assert all(a["review"] == "proposed" for a in json.loads(cli("assertions")))
    boat, color, season, _ = original.assertions
    cli("confirm", boat.id)
    cli("reject", color.id)
    cli("correct", season.id, wording="It was early spring.")
    key = uuid4()
    for _ in range(2):
        cli("correct", season.id, "--request-id", key, wording="It was late spring.")
    listed = json.loads(cli("assertions"))
    assert listed[2]["revision"] == 2
    assert listed[2]["extracted_claim"] == "It was summer."
    assert listed[2]["source_quote"] == "summer"

    process = multiprocessing.get_context("spawn").Process(
        target=resume_reviewed_interview, args=(path, sid)
    )
    process.start()
    process.join(timeout=30)
    if process.is_alive():
        process.kill()
        process.join()
        pytest.fail("Resumed interview did not exit.")
    assert process.exitcode == 0
    saved = store.load(sid)
    assert saved.turns[0] == original.turns[0]
    assert saved.photograph == original.photograph
    for before, after in zip(original.assertions, saved.assertions, strict=True):
        fields = {"claim", "quote", "turn_id", "speaker", "origin", "id", "corrects"}
        assert after.model_dump(include=fields) == before.model_dump(include=fields)
        assert all(h.reviewed_at for h in after.history)
    assert [h.correction for h in saved.assertions[2].history] == [
        "It was early spring.",
        "It was late spring.",
    ]


def test_conflicting_or_invalid_reviews_are_atomic(tmp_path):
    store, sid = setup_interview(tmp_path / "db")
    session = store.load(sid)
    claim = session.assertions[0].id
    other = store.start(session.photograph)
    key = uuid4()

    def record(sid, decision, correction=None, revision=0, request_id=key):
        store.record_review(
            sid,
            claim,
            decision,
            correction=correction,
            expected_revision=revision,
            request_id=request_id,
        )

    with pytest.raises(InterviewError, match="this session"):
        record(other, "confirm")
    with pytest.raises(InterviewError, match="nonempty"):
        record(sid, "correct", "  ")
    record(sid, "correct", "An older dinghy.")
    with pytest.raises(InterviewError, match="Request ID"):
        record(sid, "correct", "Different text.")
    with pytest.raises(InterviewError, match="changed"):
        record(sid, "reject", request_id=uuid4())
    record(sid, "reject", revision=1, request_id=uuid4())
    current = store.load(sid).assertions[0]
    assert len(current.history) == 2
    assert current.review == "rejected" and current.current_claim == "An older dinghy."


def test_upgrade_keeps_existing_assertion_proposed(tmp_path):
    from alembic import command
    from sqlalchemy import URL, create_engine

    from memoir.repositories.database import migration_config

    path = tmp_path / "existing.sqlite"
    engine = create_engine(URL.create("sqlite", database=str(path)))
    media, repository, asset, sid, turn, claim = (uuid4() for _ in range(6))
    with engine.begin() as db:
        cfg = migration_config()
        cfg.attributes["connection"] = db
        command.upgrade(cfg, "0002_interviews")
        db.exec_driver_sql(
            "INSERT INTO media_reference VALUES (?,?,?)",
            (media.hex, repository.hex, asset.hex),
        )
        db.exec_driver_sql(
            "INSERT INTO interview_session(id,media_id) VALUES (?,?)",
            (str(sid), media.hex),
        )
        db.exec_driver_sql(
            "INSERT INTO interview_turn(id,session_id,sequence,user_text) VALUES (?,?,1,'old wording')",
            (str(turn), str(sid)),
        )
        db.exec_driver_sql(
            """INSERT INTO interview_assertion(id,turn_id,claim,origin,speaker,quote)
                             VALUES (?,?,'old claim','user_statement','user','old wording')""",
            (str(claim), str(turn)),
        )
    engine.dispose()
    initialize(path)
    store = Interviews(path)
    (existing,) = store.load(sid).assertions
    assert (
        existing.id == claim
        and existing.review == "proposed"
        and existing.history == []
    )
    store.record_review(
        sid, claim, "confirm", correction=None, expected_revision=0, request_id=uuid4()
    )
    (current,) = store.load(sid).assertions
    assert current.review == "confirmed" and current.quote == "old wording"
