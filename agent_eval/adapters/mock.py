"""Offline fixture/replay adapter.

The mock adapter returns canned responses from a fixtures file. It exists for
two reasons:

* The quickstart and the test suite run with **zero API keys and zero network**
  — ``agent-eval run`` produces a real, scored HTML report out of the box.
* It is a genuine *replay* tool: capture a real run's outputs into a fixtures
  file and re-score them offline whenever you change assertions.

Responses are keyed by case id first, then by the raw input, then by an
optional ``default`` entry.
"""

from __future__ import annotations

import json
import os
from typing import Any

from ..config import AdapterConfig, Pricing
from ..models import AdapterResponse, ToolCall, Usage
from .base import Adapter, AdapterError, AdapterRequest


class MockAdapter(Adapter):
    type = "mock"

    def __init__(
        self,
        config: AdapterConfig,
        pricing: Pricing | None = None,
        *,
        base_dir: str = ".",
        fixtures: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(config, pricing)
        if fixtures is None:
            if not config.fixtures:
                raise AdapterError("mock adapter requires a 'fixtures' path")
            path = config.fixtures
            if not os.path.isabs(path):
                path = os.path.join(base_dir, path)
            with open(path, "r", encoding="utf-8") as fh:
                fixtures = json.load(fh)
        self._responses: dict[str, Any] = dict(fixtures.get("responses", {}))
        self._default: dict[str, Any] | None = fixtures.get("default")

    def _lookup(self, request: AdapterRequest) -> dict[str, Any]:
        if request.case_id and request.case_id in self._responses:
            return self._responses[request.case_id]
        if isinstance(request.input, str) and request.input in self._responses:
            return self._responses[request.input]
        if self._default is not None:
            return self._default
        raise AdapterError(
            f"no mock response for case '{request.case_id}' and no default defined"
        )

    def generate(self, request: AdapterRequest) -> AdapterResponse:
        spec = self._lookup(request)
        tool_calls = [ToolCall.from_dict(tc) for tc in spec.get("tool_calls", [])]
        usage = Usage(
            prompt_tokens=int(spec.get("prompt_tokens", 0)),
            completion_tokens=int(spec.get("completion_tokens", 0)),
        )
        return AdapterResponse(
            output_text=spec.get("output", ""),
            tool_calls=tool_calls,
            usage=usage,
            latency_ms=float(spec.get("latency_ms", 0.0)),
            model=self.config.model or "mock",
            raw=dict(spec),
        )
