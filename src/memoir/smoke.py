"""Explicit live qualification; no transcripts, model text or pictures are written."""

import secrets
import struct
import sys
import zlib
from uuid import uuid4

import httpx

from memoir.config import Settings
from memoir.domain.media import MediaReference, Preview
from memoir.integrations.immich.client import ImmichError, connect
from memoir.integrations.llm import (
    ConversationModel,
    Message,
    Reply,
    ToolDefinition,
    Turn,
)
from memoir.integrations.llm.openai import ModelError, OpenAIModel


def _color_target() -> tuple[str, Preview]:
    colors = {
        "red": b"\xff\x00\x00",
        "green": b"\x00\xff\x00",
        "blue": b"\x00\x00\xff",
        "yellow": b"\xff\xff\x00",
    }
    left, right = secrets.SystemRandom().sample(list(colors), 2)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data))
        )

    row = b"\x00" + colors[left] * 64 + colors[right] * 64
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 128, 128, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(row * 128))
        + chunk(b"IEND", b"")
    )
    return f"{left} {right}", Preview(
        reference=MediaReference(repository_id=uuid4(), asset_id=uuid4()),
        media_type="image/png",
        data=png,
    )


def _ask(model: ConversationModel, turn: Turn) -> Reply:
    reply = model.respond(turn)
    if reply.usage:
        print(
            f"  Tokens: {reply.usage.input_tokens} input, {reply.usage.output_tokens} output"
        )
    else:
        print("  Token usage unavailable")
    return reply


def run_smoke(settings: Settings) -> int:
    stage = "configuration"
    try:
        if not (settings.url and settings.api_key and settings.repository_id):
            raise ModelError("Set IMMICH_URL, IMMICH_API_KEY and IMMICH_REPOSITORY_ID.")
        if (settings.llm_provider or "").lower() != "openai":
            raise ModelError(
                "Set MEMOIR_LLM_PROVIDER=openai for the implemented adapter."
            )
        if not settings.llm_model or not settings.llm_api_key:
            raise ModelError("Set MEMOIR_LLM_MODEL and MEMOIR_LLM_API_KEY.")
        print("PASS configuration")
        with httpx.Client(
            timeout=90, trust_env=False, follow_redirects=False
        ) as client:
            model = OpenAIModel(client, settings.llm_model, settings.llm_api_key)
            stage = "LLM connectivity and synthetic vision"
            expected, target = _color_target()
            reply = _ask(
                model,
                Turn(
                    context=[
                        Message(
                            role="user",
                            images=(target,),
                            text="Name the two solid colors from left to right. Reply with two lowercase color words separated by a space.",
                        )
                    ]
                ),
            )
            print("PASS LLM connectivity")
            if reply.text.strip().lower() != expected:
                raise ModelError(
                    "Synthetic color answer did not match. Check vision capability."
                )
            print("PASS synthetic image understanding")

            stage = "tool calling"
            tool = ToolDefinition(
                name="get_probe_value",
                description="Return the current smoke-test verification value.",
                input_schema={
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                    "required": [],
                },
            )
            turn = Turn(
                context=[
                    Message(
                        role="user",
                        text="Call get_probe_value, then reply with only the value it returns.",
                    )
                ],
                tools=(tool,),
            )
            request = _ask(model, turn)
            if (
                len(request.calls) != 1
                or request.calls[0].name != tool.name
                or request.calls[0].arguments
                or not request.calls[0].id
            ):
                raise ModelError(
                    "Expected one get_probe_value call with empty arguments. Check tool support."
                )
            value = secrets.token_hex(8)
            turn.context.extend(
                [
                    Message(role="assistant", calls=request.calls),
                    Message(role="tool", reply_to_call=request.calls[0].id, text=value),
                ]
            )
            if _ask(model, turn).text.strip() != value:
                raise ModelError(
                    "The model did not return the local tool result. Check tool-message handling."
                )
            print("PASS tool call and correlated result")

            stage = "Immich connectivity"
            with connect(settings) as photos:
                print("PASS Immich connectivity and authentication")
                stage = "Immich photo retrieval"
                found = photos.assets(1)
                if not found:
                    raise ImmichError(
                        "No eligible still photograph found. Check account visibility."
                    )
                preview = photos.preview(found[0].reference.asset_id)
                if preview.reference != found[0].reference:
                    raise ImmichError(
                        "Preview reference mismatch. Verify the Immich adapter."
                    )
            print("PASS Immich photo retrieval")
            stage = "Immich photograph analysis"
            result = _ask(
                model,
                Turn(
                    context=[
                        Message(
                            role="user",
                            images=(preview,),
                            text="Describe one directly visible feature of this image in a short sentence. Avoid names, identities and locations.",
                        )
                    ],
                    output_schema={
                        "type": "object",
                        "properties": {"observation": {"type": "string"}},
                        "required": ["observation"],
                        "additionalProperties": False,
                    },
                ),
            )
            observation = (
                result.structured.get("observation")
                if isinstance(result.structured, dict)
                else None
            )
            if not isinstance(observation, str) or not observation.strip():
                raise ModelError(
                    "Expected a nonempty visual observation. Check structured image output support."
                )
            print("PASS Immich photograph analysis")
    except (ImmichError, ModelError) as exc:
        print(f"FAIL {stage}: {exc}", file=sys.stderr)
        return 1
    return 0
