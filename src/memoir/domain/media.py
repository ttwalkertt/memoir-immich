from datetime import datetime
from uuid import UUID

from pydantic import UUID4, BaseModel


class MediaReference(BaseModel):
    repository_id: UUID
    asset_id: UUID4


class Photograph(BaseModel):
    reference: MediaReference
    filename: str
    file_created_at: datetime


class Preview(BaseModel):
    reference: MediaReference
    media_type: str
    data: bytes
