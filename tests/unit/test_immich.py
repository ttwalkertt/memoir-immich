import errno
import json
import socket
import ssl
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
    )


def server(override=None):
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
        pytest.fail(f"Unexpected mock request: {request.method} {path}")

    return httpx.MockTransport(handler)


def asset_record(asset_id, kind="IMAGE"):
    return {
        "id": str(asset_id),
        "type": kind,
        "originalFileName": "example.jpg",
        "fileCreatedAt": "2000-01-01T12:00:00Z",
    }


def test_direct_photo_tools(settings):
    asset_id = uuid4()

    def respond(request):
        if request.url.path == f"/api/assets/{asset_id}":
            assert request.method == "GET"
            return httpx.Response(200, json=asset_record(asset_id))
        if request.url.path == f"/api/assets/{asset_id}/thumbnail":
            assert request.method == "GET"
            assert dict(request.url.params) == {"size": "preview"}
            return httpx.Response(200, content=b"\xff\xd8\xffsynthetic")

    with connect(settings, transport=server(respond)) as photos:
        photo = photos.asset(asset_id)
        assert photo.reference.repository_id == settings.repository_id
        assert photo.reference.asset_id == asset_id
        preview = photos.preview(asset_id)
        assert preview.reference == photo.reference
        assert preview.media_type == "image/jpeg"


def test_bounded_cursor_discovery(settings):
    ids = [uuid4() for _ in range(12)]
    pages = iter(
        [
            (10, None, ids[:10], "opaque/+/="),
            (2, "opaque/+/=", ids[9:11], "last"),
            (1, "last", ids[-1:], "unused"),
        ]
    )

    def respond(request):
        if request.url.path == "/api/search/metadata":
            size, cursor, records, next_cursor = next(pages)
            body = {"size": size, "filter": {"type": {"eq": "IMAGE"}}}
            if cursor:
                body["cursor"] = cursor
            assert request.method == "POST"
            assert json.loads(request.content) == body
            return httpx.Response(
                200,
                json={
                    "assets": {
                        "items": [asset_record(i) for i in records],
                        "nextCursor": next_cursor,
                    }
                },
            )

    with connect(settings, transport=server(respond)) as photos:
        assert [p.reference.asset_id for p in photos.assets(12)] == ids


@pytest.mark.parametrize("limit", [0, 26])
def test_invalid_limit(settings, limit):
    with (
        connect(settings, transport=server()) as photos,
        pytest.raises(ImmichError, match="Limit"),
    ):
        photos.assets(limit)


def search_page(items, cursor=None):
    def respond(request):
        if request.url.path == "/api/search/metadata":
            return httpx.Response(
                200, json={"assets": {"items": items, "nextCursor": cursor}}
            )

    return respond


def test_empty_collection(settings):
    with connect(settings, transport=server(search_page([]))) as photos:
        assert photos.assets() == []


def test_repeated_cursor(settings):
    with (
        connect(settings, transport=server(search_page([], "again"))) as photos,
        pytest.raises(ImmichError, match="cursor"),
    ):
        photos.assets()


def test_search_rejects_non_image(settings):
    with (
        connect(
            settings, transport=server(search_page([asset_record(uuid4(), "VIDEO")]))
        ) as photos,
        pytest.raises(ImmichError, match="still photograph"),
    ):
        photos.assets()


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
            transport=server(lambda r: response if r.url.path.endswith(path) else None),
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


@pytest.mark.parametrize(
    ("cause", "reason"),
    [
        (socket.gaierror(socket.EAI_NONAME, "private detail"), "DNS lookup failed"),
        (ssl.SSLCertVerificationError(1, "private detail"), "certificate verification"),
        (ssl.SSLError(1, "private detail"), "TLS handshake"),
        (
            ConnectionRefusedError(errno.ECONNREFUSED, "private detail"),
            "connection refused",
        ),
        (OSError(errno.ENETUNREACH, "private detail"), "network route unavailable"),
        (OSError(errno.EHOSTUNREACH, "private detail"), "network route unavailable"),
    ],
)
@pytest.mark.parametrize("chain_attribute", ["__cause__", "__context__"])
def test_transport_failure_causes_are_specific_and_redacted(
    settings, cause, reason, chain_attribute
):
    def fail(request):
        wrapped = OSError("private detail")
        setattr(wrapped, chain_attribute, cause)
        raise httpx.ConnectError("private detail; synthetic") from wrapped

    with (
        pytest.raises(ImmichError, match=reason) as error,
        connect(settings, transport=httpx.MockTransport(fail)),
    ):
        pytest.fail("unexpected successful connection")
    assert "private detail" not in str(error.value)
    assert "synthetic" not in str(error.value)
    assert "photos.invalid" not in str(error.value)


@pytest.mark.parametrize(
    ("error_type", "reason"),
    [
        (httpx.ConnectTimeout, "connection timed out"),
        (httpx.ReadTimeout, "response timed out"),
        (httpx.WriteTimeout, "request timed out"),
        (httpx.PoolTimeout, "request timed out"),
    ],
)
def test_timeout_errors_are_specific_and_redacted(settings, error_type, reason):
    def fail(request):
        raise error_type("private detail; synthetic")

    with (
        pytest.raises(ImmichError, match=reason) as error,
        connect(settings, transport=httpx.MockTransport(fail)),
    ):
        pytest.fail("unexpected successful connection")
    assert "private detail" not in str(error.value)
    assert "synthetic" not in str(error.value)


@pytest.mark.parametrize(
    "wrong_id,kind,reason",
    [(True, "IMAGE", "requested photograph"), (False, "VIDEO", "still photograph")],
)
def test_validate_identity_and_type_before_preview(settings, wrong_id, kind, reason):
    asset_id = uuid4()

    def respond(request):
        if request.url.path == f"/api/assets/{asset_id}":
            return httpx.Response(
                200, json=asset_record(uuid4() if wrong_id else asset_id, kind)
            )

    with connect(settings, transport=server(respond)) as photos:
        for read in (photos.asset, photos.preview):
            with pytest.raises(ImmichError, match=reason):
                read(asset_id)


@pytest.mark.parametrize("operation", ["search", "asset", "preview"])
def test_server_denial(settings, operation):
    asset_id = uuid4()

    def respond(request):
        if operation == "preview" and request.url.path == f"/api/assets/{asset_id}":
            return httpx.Response(200, json=asset_record(asset_id))
        target = {
            "search": "/api/search/metadata",
            "asset": f"/api/assets/{asset_id}",
            "preview": f"/api/assets/{asset_id}/thumbnail",
        }[operation]
        if request.url.path == target:
            return httpx.Response(403, content=b"private upstream detail")

    with (
        connect(settings, transport=server(respond)) as photos,
        pytest.raises(ImmichError, match="HTTP 403") as exc,
    ):
        if operation == "search":
            photos.assets()
        elif operation == "asset":
            photos.asset(asset_id)
        else:
            photos.preview(asset_id)
    assert "private" not in str(exc.value)


def test_reject_unrecognized_preview(settings):
    asset_id = uuid4()

    def respond(request):
        if request.url.path == f"/api/assets/{asset_id}":
            return httpx.Response(200, json=asset_record(asset_id))
        if request.url.path.endswith("/thumbnail"):
            return httpx.Response(200, content=b"html")

    with (
        connect(settings, transport=server(respond)) as photos,
        pytest.raises(ImmichError, match="format"),
    ):
        photos.preview(asset_id)
