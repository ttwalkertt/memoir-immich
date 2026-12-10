import json
from contextlib import contextmanager
from uuid import uuid4

import httpx
import pytest

from memoir import smoke
from memoir.cli import main
from memoir.config import Settings


def test_smoke_requires_explicit_photo_transfer():
    with pytest.raises(SystemExit) as exc:
        main(["smoke"])
    assert exc.value.code == 2


@pytest.mark.parametrize("status", [200, 401])
def test_smoke_output_and_transfer_boundary(status, monkeypatch, capsys):
    settings = Settings.model_validate(
        {
            "url": "https://photos.invalid/api",
            "api_key": "private-immich-key",
            "repository_id": uuid4(),
            "llm_provider": "openai",
            "llm_model": "synthetic",
            "llm_api_key": "private-model-key",
        }
    )
    expected, preview = smoke._color_target()
    monkeypatch.setattr(smoke, "_color_target", lambda: (expected, preview))
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        assert request.url == "https://api.openai.com/v1/responses"
        assert "private-immich-key" not in request.headers.values()
        assert str(preview.reference.asset_id) not in request.content.decode()
        assert body["store"] is False
        if status != 200:
            return httpx.Response(status, text="private-model-key private error")
        if len(requests) == 2:
            output = [
                {
                    "type": "function_call",
                    "call_id": "c1",
                    "name": "get_probe_value",
                    "arguments": "{}",
                }
            ]
        else:
            if len(requests) == 1:
                text = expected
            elif len(requests) == 3:
                last = body["input"][-1]
                assert (
                    last["type"] == "function_call_output" and last["call_id"] == "c1"
                )
                text = last["output"]
            else:
                assert body["input"][0]["content"][1]["image_url"].startswith(
                    "data:image/png;base64,"
                )
                text = '{"observation":"private model output"}'
            output = [
                {"type": "message", "content": [{"type": "output_text", "text": text}]}
            ]
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": output,
                "usage": {"input_tokens": 5, "output_tokens": 3},
            },
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        smoke.httpx,
        "Client",
        lambda **opts: real_client(transport=httpx.MockTransport(respond), **opts),
    )

    class Photos:
        def assets(self, limit):
            assert limit == 1
            from memoir.domain.media import Photograph

            return [
                Photograph(
                    reference=preview.reference,
                    filename="private-filename",
                    file_created_at="2000-01-01T00:00:00Z",
                )
            ]

        def preview(self, asset_id):
            assert asset_id == preview.reference.asset_id
            return preview

    @contextmanager
    def connect(settings):
        assert status == 200
        yield Photos()

    monkeypatch.setattr(smoke, "connect", connect)
    assert smoke.run_smoke(settings) == (0 if status == 200 else 1)
    output = capsys.readouterr()
    if status == 200:
        assert len(requests) == 4
        assert "PASS Immich photograph analysis" in output.out
        assert output.out.count("5 input, 3 output") == 4
    else:
        assert len(requests) == 1
        assert "HTTP 401" in output.err and "MEMOIR_LLM_API_KEY" in output.err
    assert "private" not in output.out + output.err
