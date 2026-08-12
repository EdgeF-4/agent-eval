"""Compare a run against a baseline and flag regressions.

This is the feature a single-run eval library does not give you. A **regression**
is defined precisely: a case that *passed in the baseline and fails now*. New
cases that fail, or cases removed from the suite, are reported separately and do
**not** count as regressions. They are suite changes, not behaviour changes.

The comparison also carries metric deltas (pass rate, mean score, cost,
latency) so you can see slow drift even when nothing crosses the pass/fail line.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import RunResult

REGRESSION = "regression"
FIXED = "fixed"
# This string is a comparison status, not configuration data.
UNCHANGED_PASS = "unchanged_pass"  # nosec B105
UNCHANGED_FAIL = "unchanged_fail"
ADDED = "added"
REMOVED = "removed"


@dataclass
class CaseDelta:
    case_id: str
    status: str
    baseline_passed: bool | None
    current_passed: bool | None
    baseline_score: float | None
    current_score: float | None
    score_delta: float = 0.0
    latency_delta_ms: float = 0.0
    cost_delta_usd: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "status": self.status,
            "baseline_passed": self.baseline_passed,
            "current_passed": self.current_passed,
            "baseline_score": self.baseline_score,
            "current_score": self.current_score,
            "score_delta": self.score_delta,
            "latency_delta_ms": self.latency_delta_ms,
            "cost_delta_usd": self.cost_delta_usd,
        }


@dataclass
class Comparison:
    baseline_id: str
    current_id: str
    suite_name: str
    suite_hash_changed: bool
    case_deltas: list[CaseDelta] = field(default_factory=list)
    pass_rate_delta: float = 0.0
    mean_score_delta: float = 0.0
    total_cost_delta_usd: float = 0.0
    mean_latency_delta_ms: float = 0.0

    def _by_status(self, status: str) -> list[CaseDelta]:
        return [d for d in self.case_deltas if d.status == status]

    @property
    def regressions(self) -> list[CaseDelta]:
        return self._by_status(REGRESSION)

    @property
    def fixes(self) -> list[CaseDelta]:
        return self._by_status(FIXED)

    @property
    def added(self) -> list[CaseDelta]:
        return self._by_status(ADDED)

    @property
    def removed(self) -> list[CaseDelta]:
        return self._by_status(REMOVED)

    @property
    def has_regressions(self) -> bool:
        return bool(self.regressions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline_id": self.baseline_id,
            "current_id": self.current_id,
            "suite_name": self.suite_name,
            "suite_hash_changed": self.suite_hash_changed,
            "summary": {
                "regressions": len(self.regressions),
                "fixes": len(self.fixes),
                "added": len(self.added),
                "removed": len(self.removed),
                "pass_rate_delta": self.pass_rate_delta,
                "mean_score_delta": self.mean_score_delta,
                "total_cost_delta_usd": self.total_cost_delta_usd,
                "mean_latency_delta_ms": self.mean_latency_delta_ms,
            },
            "case_deltas": [d.to_dict() for d in self.case_deltas],
        }


def _classify(baseline_case, current_case) -> str:
    if baseline_case is None:
        return ADDED
    if current_case is None:
        return REMOVED
    if baseline_case.passed and not current_case.passed:
        return REGRESSION
    if not baseline_case.passed and current_case.passed:
        return FIXED
    return UNCHANGED_PASS if current_case.passed else UNCHANGED_FAIL


def compare_runs(baseline: RunResult, current: RunResult) -> Comparison:
    """Compare ``current`` against ``baseline`` and return a structured diff."""
    case_ids: list[str] = []
    seen: set[str] = set()
    for case in list(baseline.cases) + list(current.cases):
        if case.case_id not in seen:
            seen.add(case.case_id)
            case_ids.append(case.case_id)

    deltas: list[CaseDelta] = []
    for case_id in case_ids:
        b = baseline.case(case_id)
        c = current.case(case_id)
        status = _classify(b, c)
        deltas.append(
            CaseDelta(
                case_id=case_id,
                status=status,
                baseline_passed=None if b is None else b.passed,
                current_passed=None if c is None else c.passed,
                baseline_score=None if b is None else b.score,
                current_score=None if c is None else c.score,
                score_delta=(c.score if c else 0.0) - (b.score if b else 0.0),
                latency_delta_ms=(c.latency_ms if c else 0.0) - (b.latency_ms if b else 0.0),
                cost_delta_usd=(c.cost_usd if c else 0.0) - (b.cost_usd if b else 0.0),
            )
        )

    return Comparison(
        baseline_id=baseline.run_id,
        current_id=current.run_id,
        suite_name=current.suite_name,
        suite_hash_changed=baseline.suite_hash != current.suite_hash,
        case_deltas=deltas,
        pass_rate_delta=current.pass_rate - baseline.pass_rate,
        mean_score_delta=current.mean_score - baseline.mean_score,
        total_cost_delta_usd=current.total_cost_usd - baseline.total_cost_usd,
        mean_latency_delta_ms=current.mean_latency_ms - baseline.mean_latency_ms,
    )
