"""Budget assertions: latency_budget and cost_budget.

Each falls back to the suite-wide default budget (``defaults.latency_budget_ms``
/ ``defaults.cost_budget_usd``) when the assertion does not set its own limit,
so you can express "nothing in this suite may exceed N ms" in one place.
"""

from __future__ import annotations

from typing import Any

from ..models import AssertionResult
from .base import EvalContext, make_result


def assert_latency_budget(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    max_ms = spec.get("max_ms", ctx.default_latency_budget_ms)
    if max_ms is None:
        return make_result(
            spec, False, 0.0, "latency_budget needs 'max_ms' or defaults.latency_budget_ms", {}
        )
    passed = ctx.latency_ms <= max_ms
    comparator = "<=" if passed else ">"
    message = f"latency {ctx.latency_ms:.0f}ms {comparator} budget {max_ms:.0f}ms"
    return make_result(
        spec, passed, 1.0 if passed else 0.0, message, {"latency_ms": ctx.latency_ms, "max_ms": max_ms}
    )


def assert_cost_budget(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    max_usd = spec.get("max_usd", ctx.default_cost_budget_usd)
    if max_usd is None:
        return make_result(
            spec, False, 0.0, "cost_budget needs 'max_usd' or defaults.cost_budget_usd", {}
        )
    passed = ctx.cost_usd <= max_usd
    comparator = "<=" if passed else ">"
    message = f"cost ${ctx.cost_usd:.4f} {comparator} budget ${max_usd:.4f}"
    return make_result(
        spec, passed, 1.0 if passed else 0.0, message, {"cost_usd": ctx.cost_usd, "max_usd": max_usd}
    )
