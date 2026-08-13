"""Offline fixture/replay adapter.

The mock adapter returns canned responses from a fixtures file. It exists for
two reasons:

* The quickstart and test suite run with **zero network configuration**.
  ``agent-eval run`` produces a real, scored HTML report out of the box.
* It is a genuine *replay* tool: export recorded outputs into a fixture file
  and re-score them offline whenever assertions change.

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
                raise AdapterError(
                    "mock adapter requires a fixtures path; set "
                    "adapter.fixtures to a fixture JSON file and retry"
                )
            path = config.fixtures
            if not os.path.isabs(path):
                path = os.path.join(base_dir, path)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    fixtures = json.load(fh)
            except json.JSONDecodeError as exc:
                raise AdapterError(
                    f"fixture JSON is invalid at line {exc.lineno}, column "
                    f"{exc.colno}; fix the JSON syntax and retry"
                ) from exc
            except UnicodeError as exc:
                raise AdapterError(
                    "fixture file is not valid UTF-8; save it as UTF-8 and retry"
                ) from exc
        if not isinstance(fixtures, dict):
            raise AdapterError(
                "fixture root must be a JSON object; wrap responses in a "
                "'responses' object and retry"
            )
        responses = fixtures.get("responses")
        if not isinstance(responses, dict):
            raise AdapterError(
                "fixture 'responses' must be a JSON object keyed by case id; "
                "fix the fixture file and retry"
            )
        bad_case = next(
            (case_id for case_id, spec in responses.items() if not isinstance(spec, dict)),
            None,
        )
        if bad_case is not None:
            raise AdapterError(
                f"fixture response '{bad_case}' must be a JSON object; fix "
                "that response and retry"
            )
        default = fixtures.get("default")
        if default is not None and not isinstance(default, dict):
            raise AdapterError(
                "fixture 'default' must be a JSON object; fix or remove it and retry"
            )
        self._responses = dict(responses)
        self._default = default

    def _lookup(self, request: AdapterRequest) -> dict[str, Any]:
        if request.case_id and request.case_id in self._responses:
            return self._responses[request.case_id]
        if isinstance(request.input, str) and request.input in self._responses:
            return self._responses[request.input]
        if self._default is not None:
            return self._default
        raise AdapterError(
            f"no fixture response for case '{request.case_id}'; add that case "
            "to responses or define a default response, then retry"
        )

    def generate(self, request: AdapterRequest) -> AdapterResponse:
        spec = self._lookup(request)
        try:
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
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise AdapterError(
                f"fixture response for case '{request.case_id}' has invalid "
                f"fields ({exc}); fix that response and retry"
            ) from exc
