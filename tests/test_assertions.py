import json

from agent_eval.assertions import assertion_types, evaluate_assertion
from agent_eval.assertions.base import EvalContext
from agent_eval.models import ToolCall, Usage


def ctx(output="", tool_calls=None, latency_ms=0.0, cost_usd=0.0, **kw):
    return EvalContext(
        output_text=output,
        tool_calls=tool_calls or [],
        usage=kw.get("usage", Usage()),
        latency_ms=latency_ms,
        cost_usd=cost_usd,
        default_latency_budget_ms=kw.get("default_latency_budget_ms"),
        default_cost_budget_usd=kw.get("default_cost_budget_usd"),
    )


# ----------------------------------------------------------------- text
def test_exact_match_and_normalization():
    assert evaluate_assertion({"type": "exact", "value": "hello"}, ctx("hello")).passed
    assert not evaluate_assertion({"type": "exact", "value": "hello"}, ctx("Hello")).passed
    spec = {"type": "exact", "value": "hello", "ignore_case": True, "normalize_whitespace": True}
    assert evaluate_assertion(spec, ctx("  HELLO  ")).passed


def test_contains_single_and_list_with_partial_score():
    assert evaluate_assertion({"type": "contains", "value": "fox"}, ctx("the fox")).passed
    res = evaluate_assertion({"type": "contains", "value": ["fox", "dog"]}, ctx("the fox"))
    assert not res.passed
    assert res.score == 0.5
    assert res.detail["missing"] == ["dog"]


def test_contains_ignore_case():
    assert evaluate_assertion({"type": "contains", "value": "FOX", "ignore_case": True}, ctx("a fox")).passed


def test_not_contains():
    assert evaluate_assertion({"type": "not_contains", "value": "error"}, ctx("all good")).passed
    assert not evaluate_assertion({"type": "not_contains", "value": "error"}, ctx("an error here")).passed


def test_regex_search_and_full_match_and_flags():
    assert evaluate_assertion({"type": "regex", "pattern": r"\d{3}"}, ctx("call 911 now")).passed
    assert not evaluate_assertion({"type": "regex", "pattern": r"^\d+$", "full_match": True}, ctx("12a")).passed
    assert evaluate_assertion({"type": "regex", "pattern": "hello", "flags": ["i"]}, ctx("HELLO")).passed


# ----------------------------------------------------------------- json
def test_is_json():
    assert evaluate_assertion({"type": "is_json"}, ctx('{"a": 1}')).passed
    assert not evaluate_assertion({"type": "is_json"}, ctx("not json")).passed


def test_json_schema_valid_and_invalid():
    schema = {"type": "object", "properties": {"status": {"enum": ["ok", "error"]}}, "required": ["status"]}
    assert evaluate_assertion({"type": "json_schema", "schema": schema}, ctx('{"status": "ok"}')).passed
    bad = evaluate_assertion({"type": "json_schema", "schema": schema}, ctx('{"status": "weird"}'))
    assert not bad.passed
    assert bad.detail["errors"]


def test_json_schema_extracts_from_fenced_block():
    schema = {"type": "object", "required": ["id"]}
    text = "Here is the result:\n```json\n{\"id\": 7}\n```\nThanks!"
    assert evaluate_assertion({"type": "json_schema", "schema": schema}, ctx(text)).passed


def test_json_schema_non_json_output_fails_gracefully():
    res = evaluate_assertion({"type": "json_schema", "schema": {"type": "object"}}, ctx("totally not json"))
    assert not res.passed


# ----------------------------------------------------------------- semantic
def test_semantic_similarity_threshold():
    spec = {"type": "semantic_similarity", "value": "i want a refund", "threshold": 0.2}
    res = evaluate_assertion(spec, ctx("please process my refund request"))
    assert res.passed
    assert 0.0 < res.score <= 1.0


def test_semantic_similarity_below_threshold_fails():
    spec = {"type": "semantic_similarity", "value": "weather forecast", "threshold": 0.5}
    assert not evaluate_assertion(spec, ctx("your invoice is attached")).passed


# ----------------------------------------------------------------- tool calls
def test_tool_call_present_with_argument_subset():
    calls = [ToolCall(name="search", arguments={"q": "weather", "lang": "en"})]
    spec = {"type": "tool_call", "name": "search", "arguments": {"q": "weather"}}
    assert evaluate_assertion(spec, ctx(tool_calls=calls)).passed


def test_tool_call_exact_argument_mode():
    calls = [ToolCall(name="search", arguments={"q": "weather", "lang": "en"})]
    spec = {"type": "tool_call", "name": "search", "arguments": {"q": "weather"}, "match": "exact"}
    assert not evaluate_assertion(spec, ctx(tool_calls=calls)).passed


def test_tool_call_absent_expectation():
    spec = {"type": "tool_call", "name": "delete", "present": False}
    assert evaluate_assertion(spec, ctx(tool_calls=[ToolCall(name="search")])).passed
    assert not evaluate_assertion(spec, ctx(tool_calls=[ToolCall(name="delete")])).passed


def test_tool_sequence_subsequence_and_exact():
    calls = [ToolCall(name="a"), ToolCall(name="b"), ToolCall(name="c")]
    assert evaluate_assertion({"type": "tool_sequence", "sequence": ["a", "c"]}, ctx(tool_calls=calls)).passed
    assert not evaluate_assertion(
        {"type": "tool_sequence", "sequence": ["a", "c"], "mode": "exact"}, ctx(tool_calls=calls)
    ).passed


# ----------------------------------------------------------------- budgets
def test_latency_budget_explicit_and_default():
    assert evaluate_assertion({"type": "latency_budget", "max_ms": 500}, ctx(latency_ms=200)).passed
    assert not evaluate_assertion({"type": "latency_budget", "max_ms": 100}, ctx(latency_ms=200)).passed
    assert evaluate_assertion(
        {"type": "latency_budget"}, ctx(latency_ms=50, default_latency_budget_ms=100)
    ).passed


def test_latency_budget_missing_limit_fails():
    assert not evaluate_assertion({"type": "latency_budget"}, ctx(latency_ms=50)).passed


def test_cost_budget():
    assert evaluate_assertion({"type": "cost_budget", "max_usd": 0.01}, ctx(cost_usd=0.005)).passed
    assert not evaluate_assertion({"type": "cost_budget", "max_usd": 0.001}, ctx(cost_usd=0.005)).passed


# ----------------------------------------------------------------- registry behavior
def test_unknown_assertion_type_fails_cleanly():
    res = evaluate_assertion({"type": "telepathy"}, ctx("x"))
    assert not res.passed
    assert "unknown assertion type" in res.message
    assert "update the suite, and retry" in res.message


def test_assertion_internal_error_is_caught():
    # invalid regex pattern raises inside the assertion; registry must catch it.
    res = evaluate_assertion({"type": "regex", "pattern": "("}, ctx("x"))
    assert not res.passed
    assert "raised" in res.message
    assert "fix this assertion spec" in res.message


def test_weight_and_description_passthrough():
    res = evaluate_assertion({"type": "contains", "value": "x", "weight": 2.0, "description": "must mention x"}, ctx("x"))
    assert res.weight == 2.0
    assert res.message.startswith("must mention x:")


def test_assertion_types_listed():
    types = assertion_types()
    assert "json_schema" in types
    assert "tool_call" in types
    assert "cost_budget" in types
