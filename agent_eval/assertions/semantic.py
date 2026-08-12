"""Similarity assertion: semantic_similarity (lexical cosine by default)."""

from __future__ import annotations

from typing import Any

from ..embedding import similarity
from ..models import AssertionResult
from .base import EvalContext, make_result


def assert_semantic_similarity(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    expected = spec.get("value", "")
    threshold = float(spec.get("threshold", 0.8))
    method = spec.get("embedder", "lexical")
    score = similarity(ctx.output_text, expected, method)
    passed = score >= threshold
    comparator = ">=" if passed else "<"
    message = f"similarity {score:.3f} {comparator} threshold {threshold:.3f} ({method})"
    return make_result(
        spec,
        passed,
        score,
        message,
        {"similarity": score, "threshold": threshold, "method": method},
    )
