from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from memoir.config import Settings
from memoir.integrations.immich.client import ImmichError, connect


@pytest.fixture
def settings():
    return Settings(
        url="https://photos.invalid/api",
        repository_id=uuid4(),
        api_key=SecretStr("synthetic"),
        asset_ids=(uuid4(), uuid4()),
    )


def server(settings, override=None):
    def handler(request):
        assert request.headers["x-api-key"] == "synthetic"
        assert request.url.host == "photos.invalid"
        path = request.url.path
        if override:
            response = override(request)
            if response is not None:
                return response
        if path == "/api/server/version":
            assert request.method == "GET"
            return httpx.Response(
                200, json={"major": 3, "minor": 4, "patch": 2, "prerelease": None}
            )
        if path == "/api/auth/validateToken":
            assert request.method == "POST"
            return httpx.Response(200, json={"authStatus": True})
        asset_id = settings.asset_ids[0]
        assert request.method == "GET"
        if path == f"/api/assets/{asset_id}/thumbnail":
            assert dict(request.url.params) == {"size": "preview"}
            return httpx.Response(200, content=b"\xff\xd8\xffsynthetic")
        assert path == f"/api/assets/{asset_id}"
        return httpx.Response(
            200,
            json={
                "id": str(asset_id),
                "type": "IMAGE",
                "originalFileName": "example.jpg",
                "fileCreatedAt": "2000-01-01T12:00:00Z",
            },
        )

    return httpx.MockTransport(handler)


def test_photo_tools(settings):
    with connect(settings, transport=server(settings)) as photos:
        (photo,) = photos.assets(1)
        assert photo.reference.repository_id == settings.repository_id
        assert photo.reference.asset_id == settings.asset_ids[0]
        assert photos.preview(photo.reference.asset_id).media_type == "image/jpeg"
        for method in (photos.asset, photos.preview):
            with pytest.raises(ImmichError, match="approved"):
                method(uuid4())
        with pytest.raises(ImmichError, match="Limit"):
            photos.assets(0)


@pytest.mark.parametrize(
    ("path", "response", "reason"),
    [
        (
            "version",
            httpx.Response(200, json={"major": 4, "minor": 0, "patch": 0}),
            "Unsupported",
        ),
        ("version", httpx.Response(200, content=b"html"), "structure"),
        (
            "validateToken",
            httpx.Response(200, json={"authStatus": False}),
            "authentication",
        ),
        (
            "validateToken",
            httpx.Response(401, content=b"sensitive upstream error"),
            "HTTP 401",
        ),
        (
            "version",
            httpx.Response(302, headers={"location": "https://redirect.invalid"}),
            "HTTP 302",
        ),
    ],
)
def test_connection_errors(settings, path, response, reason):
    with (
        pytest.raises(ImmichError, match=reason) as error,
        connect(
            settings,
            transport=server(
                settings, lambda r: response if r.url.path.endswith(path) else None
            ),
        ),
    ):
        pytest.fail("unexpected successful connection")
    assert "sensitive" not in str(error.value)


def test_network_error(settings):
    def offline(request):
        raise httpx.ConnectError("secret error")

    with (
        pytest.raises(ImmichError, match="network"),
        connect(settings, transport=httpx.MockTransport(offline)),
    ):
        pytest.fail("unexpected successful connection")


def test_reject_wrong_asset_or_preview(settings):
    response = {
        "id": str(uuid4()),
        "originalFileName": "wrong",
        "type": "IMAGE",
        "fileCreatedAt": "2020-01-01T00:00:00Z",
    }
    with connect(
        settings,
        transport=server(
            settings,
            lambda r: (
                httpx.Response(200, json=response) if "/assets/" in r.url.path else None
            ),
        ),
    ) as photos:
        with pytest.raises(ImmichError, match="requested photograph"):
            photos.asset(settings.asset_ids[0])
        with pytest.raises(ImmichError, match="format"):
            photos.preview(settings.asset_ids[0])
