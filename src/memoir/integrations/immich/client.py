import ssl
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Literal
from uuid import UUID

import httpx
from pydantic import UUID4, BaseModel, Field, StrictBool, StrictInt, ValidationError

from memoir.config import Settings
from memoir.domain.media import MediaReference, Photograph, Preview
from memoir.integrations.immich import operations as op


class ImmichError(Exception):
    """Safe user-facing integration failure."""


class Version(BaseModel):
    major: StrictInt
    minor: StrictInt
    patch: StrictInt
    prerelease: StrictInt | None = None


class Authentication(BaseModel):
    authStatus: StrictBool


class Asset(BaseModel):
    id: UUID4
    kind: str = Field(alias="type")
    filename: str = Field(alias="originalFileName")
    created: datetime = Field(alias="fileCreatedAt")


class Immich:
    def __init__(self, http: httpx.Client, repository_id: UUID, ids: tuple[UUID, ...]):
        self._http = http
        self._repository = repository_id
        self._ids = tuple(dict.fromkeys(ids))
        self.version = self._check_connection()

    def _request(
        self,
        operation: tuple[str, str],
        asset_id: UUID | None = None,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        method, path = operation
        try:
            response = self._http.request(
                method, path.format(id=asset_id), params=params
            )
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as exc:
            raise ImmichError(
                f"Immich returned HTTP {exc.response.status_code} during {path}."
            ) from None
        except httpx.RequestError:
            raise ImmichError(
                "Immich connection failed. Check network, URL and TLS trust."
            ) from None

    def _json[T: BaseModel](
        self, model: type[T], operation: tuple[str, str], asset_id: UUID | None = None
    ) -> T:
        response = self._request(operation, asset_id)
        try:
            return model.model_validate_json(response.content)
        except ValidationError:
            raise ImmichError("Unexpected Immich response structure.") from None

    def _check_connection(self) -> str:
        v = self._json(Version, op.VERSION)
        version = f"{v.major}.{v.minor}.{v.patch}"
        if version != "3.4.2" or v.prerelease is not None:
            raise ImmichError(
                f"Unsupported Immich {version} (prerelease={v.prerelease}). Expected stable 3.4.2."
            )
        if not self._json(Authentication, op.AUTH).authStatus:
            raise ImmichError("Immich rejected authentication.")
        return version

    def _reference(self, asset_id: UUID) -> MediaReference:
        if asset_id not in self._ids:
            raise ImmichError("Asset is outside the approved set.")
        return MediaReference(repository_id=self._repository, asset_id=asset_id)

    def asset(self, asset_id: UUID) -> Photograph:
        ref = self._reference(asset_id)
        asset = self._json(Asset, op.ASSET, asset_id)
        if asset.id != asset_id or asset.kind != "IMAGE":
            raise ImmichError("Immich did not return the requested photograph.")
        return Photograph(
            reference=ref, filename=asset.filename, file_created_at=asset.created
        )

    def assets(self, limit: int = 5) -> list[Photograph]:
        if not 1 <= limit <= 25:
            raise ImmichError("Limit must be between 1 and 25.")
        return [self.asset(i) for i in self._ids[:limit]]

    def preview(self, asset_id: UUID) -> Preview:
        ref = self._reference(asset_id)
        response = self._request(op.PREVIEW, asset_id, {"size": "preview"})
        data = response.content
        mime: Literal["image/jpeg", "image/png", "image/webp"]
        if data.startswith(b"\xff\xd8\xff"):
            mime = "image/jpeg"
        elif data.startswith(b"\x89PNG\r\n\x1a\n"):
            mime = "image/png"
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            mime = "image/webp"
        else:
            raise ImmichError("Unexpected preview image format.")
        return Preview(reference=ref, media_type=mime, data=data)


@contextmanager
def connect(
    settings: Settings, *, transport: httpx.BaseTransport | None = None
) -> Iterator[Immich]:
    if not (settings.url and settings.api_key and settings.repository_id):
        raise ImmichError(
            "Configure IMMICH_URL, IMMICH_API_KEY and IMMICH_REPOSITORY_ID."
        )
    context = ssl.create_default_context()
    if settings.ca_file:
        try:
            context.load_verify_locations(cafile=str(settings.ca_file))
        except OSError:
            raise ImmichError("Unable to load IMMICH_CA_FILE.") from None
    with httpx.Client(
        base_url=str(settings.url).rstrip("/") + "/",
        verify=context,
        headers={"x-api-key": settings.api_key.get_secret_value()},
        trust_env=False,
        follow_redirects=False,
        timeout=15,
        transport=transport,
    ) as http:
        yield Immich(http, settings.repository_id, settings.asset_ids)
