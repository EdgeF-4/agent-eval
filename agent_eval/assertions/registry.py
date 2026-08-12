"""Assertion registry and dispatch.

Maps an assertion ``type`` to its function and evaluates one spec. Unknown
types and assertion-internal exceptions become failing results with a clear
message rather than crashing the whole run. One malformed assertion should not
take down a 200-case suite.
"""

from __future__ import annotations

from typing import Any

from ..models import AssertionResult
from .base import AssertionFn, EvalContext
from .budgets import assert_cost_budget, assert_latency_budget
from .json_schema import assert_is_json, assert_json_schema
from .semantic import assert_semantic_similarity
from .text import assert_contains, assert_exact, assert_not_contains, assert_regex
from .tool_calls import assert_tool_call, assert_tool_sequence

_REGISTRY: dict[str, AssertionFn] = {
    "exact": assert_exact,
    "contains": assert_contains,
    "not_contains": assert_not_contains,
    "regex": assert_regex,
    "is_json": assert_is_json,
    "json_schema": assert_json_schema,
    "semantic_similarity": assert_semantic_similarity,
    "tool_call": assert_tool_call,
    "tool_sequence": assert_tool_sequence,
    "latency_budget": assert_latency_budget,
    "cost_budget": assert_cost_budget,
}


def assertion_types() -> tuple[str, ...]:
    return tuple(_REGISTRY)


def _fail(spec: dict[str, Any], message: str) -> AssertionResult:
    return AssertionResult(
        type=spec.get("type", "?"),
        passed=False,
        score=0.0,
        message=message,
        weight=float(spec.get("weight", 1.0)),
    )


def evaluate_assertion(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    fn = _REGISTRY.get(spec.get("type"))
    if fn is None:
        return _fail(
            spec,
            f"unknown assertion type '{spec.get('type')}'; choose one of "
            f"{assertion_types()}, update the suite, and retry",
        )
    try:
        return fn(spec, ctx)
    except Exception as exc:  # noqa: BLE001 - one bad assertion must not kill the run
        return _fail(
            spec,
            f"assertion raised {type(exc).__name__}: {exc}; fix this assertion "
            "spec in the suite and retry",
        )
