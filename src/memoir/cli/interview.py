import argparse
import json
import sys
from uuid import UUID, uuid4

import httpx

from memoir.config import Settings
from memoir.domain.interview import InterviewError
from memoir.domain.media import MediaReference, Preview
from memoir.integrations.immich.client import connect
from memoir.integrations.llm.openai import OpenAIModel
from memoir.repositories.interviews import Interviews
from memoir.services.interview import continue_turn


def run_interview(settings: Settings, args: argparse.Namespace) -> int:
    store = Interviews(settings.database)
    if args.action == "start":
        with connect(settings) as photos:
            ref = photos.asset(args.asset).reference
        print(store.start(ref))
        return 0
    session = store.load(args.session)
    if args.action == "show":
        print(session.model_dump_json(indent=2))
        return 0
    if args.action == "assertions":
        print(
            json.dumps(
                [
                    {
                        "id": str(a.id),
                        "revision": len(a.history),
                        "review": a.review,
                        "current_claim": a.current_claim,
                        "extracted_claim": a.claim,
                        "source_turn": str(a.turn_id),
                        "source_speaker": a.speaker,
                        "source_quote": a.quote,
                        "extracted_origin": a.origin,
                    }
                    for a in session.assertions
                ],
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    if args.action in ("confirm", "reject", "correct"):
        assertion = next(
            (a for a in session.assertions if a.id == args.assertion), None
        )
        if assertion is None:
            raise InterviewError("Unknown assertion in this session.")
        revision = args.after
        if revision is None:
            revision = next(
                (
                    event.revision - 1
                    for event in assertion.history
                    if event.request_id == args.request_id
                ),
                len(assertion.history),
            )
        correction = None
        if args.action == "correct":
            if sys.stdin.isatty():
                print(
                    "Enter the corrected wording, then press Ctrl-D to save.",
                    file=sys.stderr,
                )
            correction = sys.stdin.read()
        store.record_review(
            session.id,
            assertion.id,
            args.action,
            correction=correction,
            expected_revision=revision,
            request_id=args.request_id or uuid4(),
        )
        print(f"Saved review revision {revision + 1}.")
        return 0
    if not (
        settings.llm_provider
        and settings.llm_provider.lower() == "openai"
        and settings.llm_model
        and settings.llm_api_key
    ):
        raise InterviewError(
            "Configure the OpenAI provider, model and key for this interview."
        )
    if args.action == "reply":
        request: UUID = args.request_id or uuid4()
        if sys.stdin.isatty():
            print(
                "Enter your recollection, then press Ctrl-D to submit.", file=sys.stderr
            )
        wording = sys.stdin.read()
        after = args.after
        if after is None:
            after = next(
                (turn.sequence - 1 for turn in session.turns if turn.id == request),
                len(session.turns),
            )
        store.submit(session.id, request, after, wording)
    else:
        if not session.turns or session.turns[-1].extractor is not None:
            raise InterviewError(
                "No unfinished turn. Use reply to continue the interview."
            )
        request = session.turns[-1].id

    def preview_for(ref: MediaReference) -> Preview:
        if ref.repository_id != settings.repository_id:
            raise InterviewError(
                "Configure the original Immich installation for this session."
            )
        with connect(settings) as photos:
            return photos.preview(ref.asset_id)

    with httpx.Client(timeout=90, trust_env=False, follow_redirects=False) as client:
        model = OpenAIModel(client, settings.llm_model, settings.llm_api_key)
        turn = continue_turn(
            store,
            session.id,
            request,
            model,
            "openai/" + settings.llm_model,
            preview_for,
        )
    print(turn.assistant_text)
    return 0
