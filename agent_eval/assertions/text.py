"""Text assertions: exact, contains, not_contains, regex."""

from __future__ import annotations

import re
from typing import Any

from ..models import AssertionResult
from .base import EvalContext, make_result

_FLAG_MAP = {
    "i": re.IGNORECASE,
    "m": re.MULTILINE,
    "s": re.DOTALL,
    "x": re.VERBOSE,
}


def _normalize(text: str, spec: dict[str, Any]) -> str:
    if spec.get("ignore_case"):
        text = text.lower()
    if spec.get("normalize_whitespace") or spec.get("normalize"):
        text = " ".join(text.split())
    elif spec.get("strip"):
        text = text.strip()
    return text


def assert_exact(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    expected = spec.get("value", "")
    actual = ctx.output_text
    norm_expected = _normalize(expected, spec)
    norm_actual = _normalize(actual, spec)
    passed = norm_actual == norm_expected
    message = "exact match" if passed else "output does not equal expected value"
    return make_result(spec, passed, 1.0 if passed else 0.0, message, {"expected": expected, "actual": actual})


def assert_contains(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    value = spec.get("value", "")
    needles = value if isinstance(value, list) else [value]
    ignore_case = spec.get("ignore_case", False)
    haystack = ctx.output_text.lower() if ignore_case else ctx.output_text
    missing = [n for n in needles if (n.lower() if ignore_case else n) not in haystack]
    passed = not missing
    score = (len(needles) - len(missing)) / len(needles) if needles else 1.0
    message = "contains all expected substrings" if passed else f"missing substrings: {missing}"
    return make_result(spec, passed, score, message, {"missing": missing})


def assert_not_contains(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    value = spec.get("value", "")
    needles = value if isinstance(value, list) else [value]
    ignore_case = spec.get("ignore_case", False)
    haystack = ctx.output_text.lower() if ignore_case else ctx.output_text
    present = [n for n in needles if (n.lower() if ignore_case else n) in haystack]
    passed = not present
    message = "no forbidden substrings present" if passed else f"forbidden substrings present: {present}"
    return make_result(spec, passed, 1.0 if passed else 0.0, message, {"present": present})


def assert_regex(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    pattern = spec.get("pattern", "")
    flags = 0
    for flag in spec.get("flags", []):
        flags |= _FLAG_MAP.get(flag, 0)
    compiled = re.compile(pattern, flags)
    matcher = compiled.fullmatch if spec.get("full_match") else compiled.search
    match = matcher(ctx.output_text)
    passed = match is not None
    message = f"matched pattern {pattern!r}" if passed else f"no match for pattern {pattern!r}"
    detail = {"pattern": pattern, "match": match.group(0) if match else None}
    return make_result(spec, passed, 1.0 if passed else 0.0, message, detail)
