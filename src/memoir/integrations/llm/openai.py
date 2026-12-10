"""OpenAI Responses API adapter for the conversation contract."""

import base64
import json

import httpx
from pydantic import SecretStr, ValidationError

from memoir.integrations.llm import Message, Reply, TokenUsage, ToolCall, Turn


class ModelError(Exception):
    """Operator-safe diagnostic without request or response content."""


def _inputs(context: list[Message]) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for message in context:
        if message.role == "tool":
            items.append(
                {
                    "type": "function_call_output",
                    "call_id": message.reply_to_call,
                    "output": message.text,
                }
            )
            continue
        content: list[dict[str, str]] = []
        if message.role == "assistant" and message.text:
            # Replay durable assistant history as a Responses input message.
            items.append({"role": "assistant", "content": message.text})
        elif message.text:
            content.append({"type": "input_text", "text": message.text})
        for image in message.images:
            data = base64.b64encode(image.data).decode("ascii")
            content.append(
                {
                    "type": "input_image",
                    "detail": "low",
                    "image_url": f"data:{image.media_type};base64,{data}",
                }
            )
        if content:
            items.append({"role": message.role, "content": content})
        for call in message.calls:
            items.append(
                {
                    "type": "function_call",
                    "call_id": call.id,
                    "name": call.name,
                    "arguments": json.dumps(call.arguments),
                }
            )
    return items


class OpenAIModel:
    def __init__(self, client: httpx.Client, model: str, key: SecretStr):
        self.client = client
        self.model = model
        self.key = key

    def respond(self, turn: Turn) -> Reply:
        body: dict[str, object] = {
            "model": self.model,
            "input": _inputs(turn.context),
            "store": False,
            "max_output_tokens": 2048,
        }
        if turn.tools:
            body["tools"] = [
                {
                    "type": "function",
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.input_schema,
                }
                for t in turn.tools
            ]
        if turn.output_schema is not None:
            body["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "result",
                    "strict": True,
                    "schema": turn.output_schema,
                }
            }
        try:
            response = self.client.post(
                "https://api.openai.com/v1/responses",
                headers={"Authorization": "Bearer " + self.key.get_secret_value()},
                json=body,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            hint = {
                400: "Check model support for images, tools and structured output.",
                401: "Check MEMOIR_LLM_API_KEY.",
                403: "Check project and model permissions.",
                404: "Check MEMOIR_LLM_MODEL and project access.",
                429: "Check quota, billing and rate limits.",
            }.get(code, "Check provider availability.")
            raise ModelError(f"OpenAI HTTP {code}. {hint}") from None
        except (httpx.RequestError, UnicodeError):
            raise ModelError(
                "OpenAI request failed. Check HTTPS connectivity, key format and timeout."
            ) from None

        try:
            payload = response.json()
            if payload["status"] != "completed":
                raise ModelError(
                    "Model response incomplete. Check model limits and availability."
                )
            reply = Reply()
            if payload.get("usage") is not None:
                reply.usage = TokenUsage.model_validate(payload["usage"])
            for item in payload["output"]:
                if item["type"] == "function_call":
                    reply.calls += (
                        ToolCall(
                            id=item["call_id"],
                            name=item["name"],
                            arguments=json.loads(item["arguments"]),
                        ),
                    )
                elif item["type"] == "message":
                    for part in item["content"]:
                        if part["type"] == "refusal":
                            raise ModelError(
                                "Model declined the request. Review the selected input locally."
                            )
                        if part["type"] == "output_text":
                            reply.text += part["text"]
            if turn.output_schema is not None:
                reply.structured = json.loads(reply.text)
            return reply
        except (KeyError, TypeError, ValueError, ValidationError):
            raise ModelError(
                "Unexpected OpenAI response format. Check model compatibility."
            ) from None
