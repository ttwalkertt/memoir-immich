"""Provider-neutral turn contract. The caller supplies authorized images and context."""

from typing import Literal, Protocol

from pydantic import BaseModel, JsonValue

from memoir.domain.media import Preview


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, JsonValue]


class Message(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    text: str = ""
    images: tuple[Preview, ...] = ()
    calls: tuple[ToolCall, ...] = ()
    reply_to_call: str | None = None


class ToolDefinition(BaseModel):
    name: str
    description: str
    input_schema: dict[str, JsonValue]


class Turn(BaseModel):
    context: list[Message]
    tools: tuple[ToolDefinition, ...] = ()
    output_schema: dict[str, JsonValue] | None = None


class TokenUsage(BaseModel):
    input_tokens: int
    output_tokens: int


class Reply(BaseModel):
    usage: TokenUsage | None = None
    text: str = ""
    calls: tuple[ToolCall, ...] = ()
    structured: JsonValue = None


class ConversationModel(Protocol):
    def respond(self, turn: Turn) -> Reply: ...
