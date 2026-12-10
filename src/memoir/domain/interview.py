from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from memoir.domain.media import MediaReference


class InterviewError(Exception):
    """A safe, actionable interview diagnostic."""


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim: str
    origin: Literal["user_statement", "model_observation", "model_inference"]
    speaker: Literal["user", "assistant"]
    quote: str
    corrects: UUID | None


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assertions: list[Proposal]


class Assertion(Proposal):
    id: UUID
    turn_id: UUID
    review: Literal["proposed"]


class TranscriptTurn(BaseModel):
    id: UUID
    sequence: int
    user_text: str
    submitted_at: str
    assistant_text: str | None
    answered_at: str | None
    interviewer: str | None
    extractor: str | None


class Interview(BaseModel):
    id: UUID
    photograph: MediaReference
    turns: list[TranscriptTurn]
    assertions: list[Assertion]
