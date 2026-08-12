"""Run a suite against an adapter and produce a scored :class:`RunResult`.

The runner is deliberately small and side-effect-free. It does not touch the
store or network, and it reads the clock only through injectable callables.
That keeps a run reproducible and easy to test.

Per case it: derives a deterministic seed, calls the adapter, measures latency,
computes cost from token usage and configured pricing, evaluates every
assertion, and records the verdict. An adapter failure on one case is captured
as a failing case with an ``error``. It never aborts the whole run.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from .adapters.base import Adapter, AdapterRequest
from .assertions import EvalContext, evaluate_assertion
from .config import Config
from .models import CaseResult, RunResult
from .scoring import score_case
from .seeding import seed_for_case
from .suite import Suite


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _default_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    return f"{stamp}-{uuid.uuid4().hex[:8]}"


def _tools_for_case(config: Config, case) -> list[dict[str, Any]] | None:
    tools = case.adapter_overrides.get("tools")
    if tools is None:
        tools = config.adapter.extra.get("tools")
    return tools


def run_case(config: Config, suite: Suite, adapter: Adapter, case, *, monotonic=time.monotonic) -> CaseResult:
    """Run and score a single case."""
    seed = case.seed if case.seed is not None else seed_for_case(config.seed, case.id)
    request = AdapterRequest(
        input=case.input,
        case_id=case.id,
        seed=seed,
        tools=_tools_for_case(config, case),
    )

    start = monotonic()
    try:
        response = adapter.generate(request)
    except Exception as exc:  # noqa: BLE001 - record, don't abort the run
        elapsed_ms = (monotonic() - start) * 1000.0
        return CaseResult(
            case_id=case.id,
            passed=False,
            score=0.0,
            assertions=[],
            error=(
                f"{type(exc).__name__}: {exc}; fix the fixture entry for case "
                f"'{case.id}' and retry"
            ),
            latency_ms=elapsed_ms,
            description=case.description,
            tags=list(case.tags),
        )

    elapsed_ms = (monotonic() - start) * 1000.0
    latency_ms = response.latency_ms if response.latency_ms > 0 else elapsed_ms
    cost_usd = config.pricing.cost_for(response.usage.prompt_tokens, response.usage.completion_tokens)

    ctx = EvalContext(
        output_text=response.output_text,
        tool_calls=response.tool_calls,
        usage=response.usage,
        latency_ms=latency_ms,
        cost_usd=cost_usd,
        case_input=case.input,
        default_latency_budget_ms=config.defaults.latency_budget_ms,
        default_cost_budget_usd=config.defaults.cost_budget_usd,
    )
    results = [evaluate_assertion(spec, ctx) for spec in case.assertions]
    passed, score = score_case(results)

    return CaseResult(
        case_id=case.id,
        passed=passed,
        score=score,
        assertions=results,
        output_text=response.output_text,
        tool_calls=list(response.tool_calls),
        usage=response.usage,
        latency_ms=latency_ms,
        cost_usd=cost_usd,
        description=case.description,
        tags=list(case.tags),
    )


def run_suite(
    config: Config,
    suite: Suite,
    adapter: Adapter,
    *,
    label: str | None = None,
    now: Callable[[], str] = _utc_now_iso,
    id_factory: Callable[[], str] = _default_run_id,
    monotonic: Callable[[], float] = time.monotonic,
    on_case: Callable[[CaseResult], None] | None = None,
) -> RunResult:
    """Run every case in ``suite`` and return a complete :class:`RunResult`."""
    started_at = now()
    cases: list[CaseResult] = []
    for case in suite.cases:
        result = run_case(config, suite, adapter, case, monotonic=monotonic)
        cases.append(result)
        if on_case is not None:
            on_case(result)
    finished_at = now()

    return RunResult(
        run_id=id_factory(),
        suite_name=suite.name,
        suite_version=suite.version,
        suite_hash=suite.content_hash,
        adapter=config.adapter.type,
        model=config.adapter.model or adapter.config.model,
        seed=config.seed,
        started_at=started_at,
        finished_at=finished_at,
        cases=cases,
        label=label,
    )
