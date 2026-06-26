"""Targeted tests for the less-travelled validation branches."""

from agent_eval.config import validate_config
from agent_eval.suite import validate_suite


def _cfg(**overrides):
    base = {
        "version": 1,
        "suite": "suite.json",
        "adapter": {"type": "mock", "fixtures": "r.json"},
    }
    base.update(overrides)
    return base


def _has(errors, needle):
    return any(needle in e for e in errors)


# ----------------------------------------------------------------- config
def test_pricing_must_be_object():
    assert not validate_config(_cfg(pricing=[1, 2])).ok


def test_pricing_value_must_be_number():
    report = validate_config(_cfg(pricing={"input_per_1k_usd": "free"}))
    assert _has(report.errors, "pricing.input_per_1k_usd")


def test_defaults_must_be_object():
    assert not validate_config(_cfg(defaults="none")).ok


def test_defaults_value_must_be_number_or_null():
    report = validate_config(_cfg(defaults={"latency_budget_ms": "fast"}))
    assert _has(report.errors, "defaults.latency_budget_ms")
    # null is allowed
    assert validate_config(_cfg(defaults={"latency_budget_ms": None})).ok


def test_store_must_be_string():
    assert _has(validate_config(_cfg(store=5)).errors, "store")


def test_report_must_be_object_and_string_fields():
    assert _has(validate_config(_cfg(report="r.html")).errors, "report")
    assert _has(validate_config(_cfg(report={"output": 1})).errors, "report.output")


def test_version_bool_rejected():
    assert _has(validate_config(_cfg(version=True)).errors, "version")


def test_adapter_numeric_field_types():
    report = validate_config(
        _cfg(adapter={"type": "mock", "fixtures": "r.json", "temperature": "hot"})
    )
    assert _has(report.errors, "adapter.temperature")
    report = validate_config(
        _cfg(adapter={"type": "mock", "fixtures": "r.json", "max_tokens": 1.5})
    )
    assert _has(report.errors, "adapter.max_tokens")
    report = validate_config(
        _cfg(adapter={"type": "mock", "fixtures": "r.json", "timeout_s": "soon"})
    )
    assert _has(report.errors, "adapter.timeout_s")
    report = validate_config(
        _cfg(adapter={"type": "mock", "fixtures": "r.json", "headers": []})
    )
    assert _has(report.errors, "adapter.headers")


# ----------------------------------------------------------------- suite
def _suite(cases):
    return {"name": "s", "version": "1", "cases": cases}


def test_case_must_be_object():
    assert _has(validate_suite(_suite(["not-a-dict"])), "must be an object")


def test_case_tags_must_be_list():
    errors = validate_suite(
        _suite([{"id": "a", "input": "x", "assert": [{"type": "contains", "value": "y"}], "tags": "billing"}])
    )
    assert _has(errors, "tags")


def test_case_seed_must_be_int():
    errors = validate_suite(
        _suite([{"id": "a", "input": "x", "assert": [{"type": "contains", "value": "y"}], "seed": "7"}])
    )
    assert _has(errors, "seed")


def test_suite_version_bool_rejected():
    errors = validate_suite({"name": "s", "version": True, "cases": [{"id": "a", "input": "x", "assert": []}]})
    assert _has(errors, "version")
