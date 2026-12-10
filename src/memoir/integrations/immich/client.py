import errno
import socket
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


def _request_error_message(error: httpx.RequestError) -> str:
    # Inspect typed causes without exposing URLs, credentials or upstream text.
    cause: BaseException | None = error
    seen: set[int] = set()
    while cause is not None and id(cause) not in seen:
        seen.add(id(cause))
        if isinstance(cause, ssl.SSLCertVerificationError):
            return (
                "Immich TLS certificate verification failed. Check certificate "
                "trust, hostname and validity; set IMMICH_CA_FILE for a private CA."
            )
        if isinstance(cause, ssl.SSLError):
            return "Immich TLS handshake failed. Check the HTTPS endpoint and TLS configuration."
        if isinstance(cause, socket.gaierror):
            return (
                "Immich DNS lookup failed: the server hostname could not be resolved. "
                "Check IMMICH_URL and local network DNS."
            )
        if isinstance(cause, OSError):
            if cause.errno == errno.ECONNREFUSED:
                return (
                    "Immich connection refused. Check the server, HTTPS port "
                    "and reverse proxy."
                )
            if cause.errno in {errno.ENETUNREACH, errno.EHOSTUNREACH}:
                return "Immich network route unavailable. Check the network or VPN connection."
        cause = cause.__cause__ or cause.__context__
    if isinstance(error, httpx.ConnectTimeout):
        return "Immich connection timed out. Check the server address, network and firewall."
    if isinstance(error, httpx.ReadTimeout):
        return "Immich response timed out. The server did not respond within the time limit."
    if isinstance(error, httpx.TimeoutException):
        return "Immich request timed out. Retry and check server availability."
    return "Immich network request failed. Check the connection and HTTPS endpoint."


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


class AssetPage(BaseModel):
    items: list[Asset]
    next_cursor: str | None = Field(alias="nextCursor", min_length=1)


class SearchResult(BaseModel):
    assets: AssetPage


class Immich:
    def __init__(self, http: httpx.Client, repository_id: UUID):
        self._http = http
        self._repository = repository_id
        self.version = self._check_connection()

    def _request(
        self,
        operation: tuple[str, str],
        asset_id: UUID | None = None,
        params: dict[str, str] | None = None,
        body: dict[str, object] | None = None,
    ) -> httpx.Response:
        method, path = operation
        try:
            response = self._http.request(
                method, path.format(id=asset_id), params=params, json=body
            )
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as exc:
            raise ImmichError(
                f"Immich returned HTTP {exc.response.status_code} during {path}."
            ) from None
        except httpx.RequestError as exc:
            raise ImmichError(_request_error_message(exc)) from None

    def _json[T: BaseModel](
        self,
        model: type[T],
        operation: tuple[str, str],
        asset_id: UUID | None = None,
        *,
        body: dict[str, object] | None = None,
    ) -> T:
        response = self._request(operation, asset_id, body=body)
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

    def _photograph(self, asset: Asset) -> Photograph:
        if asset.kind != "IMAGE":
            raise ImmichError("Expected a still photograph from Immich.")
        return Photograph(
            reference=MediaReference(repository_id=self._repository, asset_id=asset.id),
            filename=asset.filename,
            file_created_at=asset.created,
        )

    def asset(self, asset_id: UUID) -> Photograph:
        asset = self._json(Asset, op.ASSET, asset_id)
        if asset.id != asset_id:
            raise ImmichError("Immich did not return the requested photograph.")
        return self._photograph(asset)

    def assets(self, limit: int = 5) -> list[Photograph]:
        if not 1 <= limit <= 25:
            raise ImmichError("Limit must be between 1 and 25.")
        photos: dict[UUID, Photograph] = {}
        body: dict[str, object] = {"filter": {"type": {"eq": "IMAGE"}}}
        cursors: set[str] = set()
        # Bound even a server that keeps returning empty or overlapping pages.
        for _ in range(25):
            size = min(10, limit - len(photos))
            body["size"] = size
            page = self._json(SearchResult, op.SEARCH, body=body).assets
            if len(page.items) > size:
                raise ImmichError("Immich exceeded the requested page size.")
            for asset in page.items:
                photos[asset.id] = self._photograph(asset)
            if len(photos) == limit or page.next_cursor is None:
                return list(photos.values())
            if page.next_cursor in cursors:
                raise ImmichError("Immich repeated a search cursor.")
            cursors.add(page.next_cursor)
            body["cursor"] = page.next_cursor
        raise ImmichError("Immich discovery reached its page limit.")

    def preview(self, asset_id: UUID) -> Preview:
        ref = self.asset(asset_id).reference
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
        yield Immich(http, settings.repository_id)
