"""Transport-independent, read-only photograph tools."""

from typing import Protocol
from uuid import UUID

from memoir.domain.media import Photograph, Preview


class PhotoTools(Protocol):
    def assets(self, limit: int = 5) -> list[Photograph]: ...
    def asset(self, asset_id: UUID) -> Photograph: ...
    def preview(self, asset_id: UUID) -> Preview: ...
