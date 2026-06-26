"""Anthropic-compatible Messages API adapter.

Note: the Messages API has no ``seed`` parameter, so determinism here comes
from ``temperature: 0`` rather than a seed. ``max_tokens`` is required by the
API and defaults to 1024 if you do not set ``adapter.max_tokens``.
"""

from __future__ import annotations

from typing import Any, Callable

from ..config import AdapterConfig, Pricing
from ..models import AdapterResponse, ToolCall, Usage
from ._http import post_json
from .base import Adapter, AdapterRequest, resolve_api_key

DEFAULT_BASE_URL = "https://api.anthropic.com"
DEFAULT_VERSION = "2023-06-01"
DEFAULT_MAX_TOKENS = 1024


class AnthropicAdapter(Adapter):
    type = "anthropic"

    def __init__(
        self,
        config: AdapterConfig,
        pricing: Pricing | None = None,
        *,
        transport: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(config, pricing)
        self._post = transport or post_json

    def generate(self, request: AdapterRequest) -> AdapterResponse:
        base = (self.config.base_url or DEFAULT_BASE_URL).rstrip("/")
        url = f"{base}/v1/messages"
        api_key = resolve_api_key(self.config, required=True)
        headers = {
            "x-api-key": api_key,
            "anthropic-version": self.config.extra.get("anthropic_version", DEFAULT_VERSION),
        }
        headers.update(self.config.headers)

        extra = dict(self.config.extra)
        extra.pop("anthropic_version", None)
        system = extra.pop("system", None)

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": self._messages_from_input(request.input),
            "max_tokens": self.config.max_tokens or DEFAULT_MAX_TOKENS,
            "temperature": self.config.temperature,
        }
        if system:
            payload["system"] = system
        if request.tools:
            payload["tools"] = request.tools
        payload.update(extra)

        data = self._post(url, payload, headers, self.config.timeout_s)
        return self._parse(data)

    def _parse(self, data: dict[str, Any]) -> AdapterResponse:
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in data.get("content") or []:
            block_type = block.get("type")
            if block_type == "text":
                text_parts.append(block.get("text", ""))
            elif block_type == "tool_use":
                tool_calls.append(
                    ToolCall(name=block.get("name", ""), arguments=dict(block.get("input") or {}))
                )

        usage_raw = data.get("usage") or {}
        usage = Usage(
            prompt_tokens=int(usage_raw.get("input_tokens", 0)),
            completion_tokens=int(usage_raw.get("output_tokens", 0)),
        )
        return AdapterResponse(
            output_text="".join(text_parts),
            tool_calls=tool_calls,
            usage=usage,
            model=data.get("model", self.config.model),
            raw=data,
        )
