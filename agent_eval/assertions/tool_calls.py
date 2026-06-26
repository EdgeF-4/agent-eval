"""Tool-call assertions: tool_call and tool_sequence."""

from __future__ import annotations

from typing import Any

from ..models import AssertionResult, ToolCall
from .base import EvalContext, make_result


def _arguments_match(expected: dict[str, Any], actual: dict[str, Any], mode: str) -> bool:
    if mode == "exact":
        return expected == actual
    # "subset": every expected key must be present and equal.
    return all(key in actual and actual[key] == value for key, value in expected.items())


def _is_subsequence(needle: list[str], haystack: list[str]) -> bool:
    it = iter(haystack)
    return all(item in it for item in needle)


def assert_tool_call(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    name = spec.get("name")
    present = spec.get("present", True)
    expected_args = spec.get("arguments")
    mode = spec.get("match", "subset")

    candidates: list[ToolCall] = [
        tc for tc in ctx.tool_calls if name is None or tc.name == name
    ]
    if expected_args is not None:
        candidates = [tc for tc in candidates if _arguments_match(expected_args, tc.arguments, mode)]

    found = bool(candidates)
    passed = found if present else not found
    label = name or "<any>"
    if present:
        message = f"tool call '{label}' present" if found else f"expected tool call '{label}' not found"
    else:
        message = (
            f"tool call '{label}' correctly absent" if not found else f"forbidden tool call '{label}' present"
        )
    detail = {"observed": [tc.name for tc in ctx.tool_calls]}
    return make_result(spec, passed, 1.0 if passed else 0.0, message, detail)


def assert_tool_sequence(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    expected = list(spec.get("sequence", []))
    mode = spec.get("mode", "subsequence")
    observed = [tc.name for tc in ctx.tool_calls]
    if mode == "exact":
        passed = observed == expected
    else:
        passed = _is_subsequence(expected, observed)
    message = (
        f"tool sequence satisfied ({mode})"
        if passed
        else f"expected {mode} {expected}, observed {observed}"
    )
    return make_result(spec, passed, 1.0 if passed else 0.0, message, {"observed": observed})
