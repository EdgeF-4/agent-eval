"""OpenAI-compatible Chat Completions adapter.

Works against the OpenAI API and any server that speaks the same
``/chat/completions`` contract (many local model servers do), by pointing
``adapter.base_url`` at it.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from ..config import AdapterConfig, Pricing
from ..models import AdapterResponse, ToolCall, Usage
from ._http import post_json
from .base import Adapter, AdapterRequest, resolve_api_key

DEFAULT_BASE_URL = "https://api.openai.com/v1"


class OpenAIAdapter(Adapter):
    type = "openai"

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
        url = f"{base}/chat/completions"
        api_key = resolve_api_key(self.config, required=True)
        headers = {"Authorization": f"Bearer {api_key}"}
        headers.update(self.config.headers)

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": self._messages_from_input(request.input),
            "temperature": self.config.temperature,
        }
        if self.config.max_tokens is not None:
            payload["max_tokens"] = self.config.max_tokens
        if request.seed is not None:
            payload["seed"] = request.seed
        if request.tools:
            payload["tools"] = request.tools
        payload.update(self.config.extra)

        data = self._post(url, payload, headers, self.config.timeout_s)
        return self._parse(data)

    def _parse(self, data: dict[str, Any]) -> AdapterResponse:
        choices = data.get("choices") or []
        message = choices[0].get("message", {}) if choices else {}
        text = message.get("content") or ""

        tool_calls: list[ToolCall] = []
        for raw_call in message.get("tool_calls") or []:
            function = raw_call.get("function", {})
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    arguments = {"_raw": arguments}
            tool_calls.append(ToolCall(name=function.get("name", ""), arguments=arguments or {}))

        usage_raw = data.get("usage") or {}
        usage = Usage(
            prompt_tokens=int(usage_raw.get("prompt_tokens", 0)),
            completion_tokens=int(usage_raw.get("completion_tokens", 0)),
        )
        return AdapterResponse(
            output_text=text or "",
            tool_calls=tool_calls,
            usage=usage,
            model=data.get("model", self.config.model),
            raw=data,
        )
