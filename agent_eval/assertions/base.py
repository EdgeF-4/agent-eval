"""Shared types and helpers for assertions.

An assertion is a pure function ``(spec, ctx) -> AssertionResult``. It reads a
spec dict straight from the suite and the evaluation context (the normalized
response plus measured latency/cost), and returns a scored result. Keeping them
pure makes every assertion trivial to unit-test in isolation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from ..models import AssertionResult, ToolCall, Usage


@dataclass
class EvalContext:
    output_text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    case_input: Any = None
    default_latency_budget_ms: float | None = None
    default_cost_budget_usd: float | None = None


AssertionFn = Callable[[dict[str, Any], EvalContext], AssertionResult]


def make_result(
    spec: dict[str, Any],
    passed: bool,
    score: float,
    message: str,
    detail: dict[str, Any] | None = None,
) -> AssertionResult:
    label = spec.get("description")
    if label:
        message = f"{label}: {message}"
    return AssertionResult(
        type=spec.get("type", ""),
        passed=bool(passed),
        score=float(score),
        message=message,
        weight=float(spec.get("weight", 1.0)),
        detail=detail or {},
    )
