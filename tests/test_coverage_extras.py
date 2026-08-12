"""Targeted tests for remaining assertion and helper edge branches."""

import pytest

from agent_eval.assertions import evaluate_assertion
from agent_eval.assertions.base import EvalContext
from agent_eval.embedding import similarity
from agent_eval.jsonschema_mini import is_valid


def _ctx(output):
    return EvalContext(output_text=output)


def test_json_schema_balanced_object_fallback():
    schema = {"type": "object", "required": ["id"]}
    value = 'Sure, here it is: {"id": 9} (let me know if you need more).'
    assert evaluate_assertion({"type": "json_schema", "schema": schema}, _ctx(value)).passed


def test_json_schema_invalid_fenced_block_fails():
    value = "```json\n{not valid}\n```"
    result = evaluate_assertion(
        {"type": "json_schema", "schema": {"type": "object"}},
        _ctx(value),
    )
    assert not result.passed


def test_boolean_schemas():
    assert is_valid("anything", True)
    assert not is_valid("anything", False)


def test_char_ngram_handles_short_text():
    assert similarity("ab", "ab", "char_ngram") == pytest.approx(1.0)
