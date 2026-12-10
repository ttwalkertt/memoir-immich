from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field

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


type Decision = Literal["confirm", "reject", "correct"]


class AuthorReview(BaseModel):
    request_id: UUID
    revision: int
    decision: Decision
    correction: str | None
    reviewed_at: str


class Assertion(Proposal):
    id: UUID
    turn_id: UUID
    history: list[AuthorReview] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def review(self) -> Literal["proposed", "confirmed", "rejected"]:
        if not self.history:
            return "proposed"
        return "rejected" if self.history[-1].decision == "reject" else "confirmed"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def current_claim(self) -> str:
        for event in reversed(self.history):
            if event.correction is not None:
                return event.correction
        return self.claim

    def interview_context(self) -> dict[str, object]:
        # Only the current wording is offered as knowledge. Preserve its actual source.
        record = self.model_dump(mode="json", exclude={"history", "current_claim"})
        for event in reversed(self.history):
            if event.correction is not None:
                record.update(
                    claim=event.correction,
                    origin="author_correction",
                    speaker="user",
                    quote=event.correction,
                    review_request_id=str(event.request_id),
                )
                break
        return record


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
