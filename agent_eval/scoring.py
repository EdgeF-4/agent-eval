"""Turn a list of assertion results into a case verdict.

A case **passes** only if every assertion passes — assertions are an AND. The
**score** is the weight-weighted mean of the individual assertion scores, which
gives a softer signal than pass/fail for reports and trend lines (e.g. a case
can drop from 0.95 to 0.6 while still technically passing, which is worth
seeing in a comparison).
"""

from __future__ import annotations

from .models import AssertionResult


def score_case(results: list[AssertionResult]) -> tuple[bool, float]:
    """Return ``(passed, score)`` for one case's assertion results."""
    if not results:
        # A case with no assertions trivially passes with a perfect score.
        return True, 1.0
    passed = all(r.passed for r in results)
    total_weight = sum(r.weight for r in results)
    if total_weight <= 0:
        return passed, 1.0 if passed else 0.0
    score = sum(r.score * r.weight for r in results) / total_weight
    return passed, score
