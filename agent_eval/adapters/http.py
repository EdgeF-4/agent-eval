"""Generic local HTTP adapter.

For agents you host yourself behind a JSON endpoint. It POSTs a simple,
documented envelope and parses a forgiving response shape, so wiring up a
custom agent is a matter of matching one request/response contract rather than
writing an adapter.

Request body::

    {"input": <input>, "model": "...", "seed": 7, "temperature": 0,
     "max_tokens": 512, "tools": [...]}   # plus anything in adapter.extra

Response (all fields optional except some form of output text)::

    {"output": "text", "tool_calls": [{"name": "...", "arguments": {...}}],
     "usage": {"prompt_tokens": 12, "completion_tokens": 8}}
"""

from __future__ import annotations

from typing import Any, Callable

from ..config import AdapterConfig, Pricing
from ..models import AdapterResponse, ToolCall, Usage
from ._http import post_json
from .base import Adapter, AdapterError, AdapterRequest, resolve_api_key


def _parse_usage(data: dict[str, Any]) -> Usage:
    usage = data.get("usage") or {}
    prompt = usage.get("prompt_tokens", usage.get("input_tokens", 0))
    completion = usage.get("completion_tokens", usage.get("output_tokens", 0))
    return Usage(prompt_tokens=int(prompt or 0), completion_tokens=int(completion or 0))


class HttpAdapter(Adapter):
    type = "http"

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
        if not self.config.base_url:
            raise AdapterError("http adapter requires 'base_url'")
        headers = dict(self.config.headers)
        api_key = resolve_api_key(self.config, required=False)
        has_auth = any(key.lower() == "authorization" for key in headers)
        if api_key and not has_auth:
            headers["Authorization"] = f"Bearer {api_key}"

        payload: dict[str, Any] = {"input": request.input, "model": self.config.model}
        if request.seed is not None:
            payload["seed"] = request.seed
        if request.tools:
            payload["tools"] = request.tools
        payload["temperature"] = self.config.temperature
        if self.config.max_tokens is not None:
            payload["max_tokens"] = self.config.max_tokens
        payload.update(self.config.extra)

        data = self._post(self.config.base_url, payload, headers, self.config.timeout_s)
        text = data.get("output") or data.get("output_text") or data.get("text") or ""
        tool_calls = [ToolCall.from_dict(tc) for tc in (data.get("tool_calls") or [])]
        return AdapterResponse(
            output_text=text,
            tool_calls=tool_calls,
            usage=_parse_usage(data),
            model=self.config.model,
            raw=data if isinstance(data, dict) else {},
        )
