"""JSON-output assertions: is_json and json_schema."""

from __future__ import annotations

import json
import re
from typing import Any

from ..jsonschema_mini import validate
from ..models import AssertionResult
from .base import EvalContext, make_result

_FENCE_RE = re.compile(r"```(?:json)?\s*(.+?)```", re.DOTALL)


def _extract_json(text: str) -> Any:
    """Parse ``text`` as JSON, tolerating prose wrapping and code fences."""
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    fenced = _FENCE_RE.search(text)
    if fenced:
        try:
            return json.loads(fenced.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Fall back to the first balanced object/array in the text.
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if 0 <= start < end:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("output is not valid JSON")


def assert_is_json(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    try:
        _extract_json(ctx.output_text)
    except ValueError as exc:
        return make_result(spec, False, 0.0, str(exc), {})
    return make_result(spec, True, 1.0, "output parses as JSON", {})


def assert_json_schema(spec: dict[str, Any], ctx: EvalContext) -> AssertionResult:
    schema = spec.get("schema", {})
    try:
        instance = _extract_json(ctx.output_text)
    except ValueError as exc:
        return make_result(spec, False, 0.0, str(exc), {"errors": [str(exc)]})

    errors = validate(instance, schema)
    passed = not errors
    if passed:
        message = "output matches JSON schema"
    else:
        message = f"{len(errors)} schema violation(s): {errors[0]}"
    return make_result(spec, passed, 1.0 if passed else 0.0, message, {"errors": errors})
