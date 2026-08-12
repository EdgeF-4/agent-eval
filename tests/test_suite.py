import json

import pytest

from agent_eval.suite import SuiteError, load_suite, suite_from_dict, validate_suite


def _suite(**overrides):
    base = {
        "name": "demo",
        "version": "1",
        "cases": [
            {
                "id": "greeting",
                "input": "hello",
                "assert": [{"type": "contains", "value": "hi"}],
                "tags": ["smoke"],
            }
        ],
    }
    base.update(overrides)
    return base


def test_valid_suite_loads():
    suite = suite_from_dict(_suite())
    assert suite.name == "demo"
    assert len(suite.cases) == 1
    assert suite.cases[0].tags == ["smoke"]


def test_missing_name_errors():
    errors = validate_suite({"version": "1", "cases": [{"id": "a", "input": "x", "assert": []}]})
    assert any("name" in e for e in errors)


def test_empty_cases_errors():
    errors = validate_suite({"name": "x", "version": "1", "cases": []})
    assert any("cases" in e for e in errors)


def test_duplicate_case_ids_error():
    data = _suite(
        cases=[
            {"id": "dup", "input": "a", "assert": [{"type": "contains", "value": "a"}]},
            {"id": "dup", "input": "b", "assert": [{"type": "contains", "value": "b"}]},
        ]
    )
    errors = validate_suite(data)
    assert any("duplicate" in e for e in errors)


def test_missing_input_errors():
    data = _suite(cases=[{"id": "a", "assert": [{"type": "contains", "value": "x"}]}])
    errors = validate_suite(data)
    assert any("input" in e for e in errors)


def test_assertion_without_type_errors():
    data = _suite(cases=[{"id": "a", "input": "x", "assert": [{"value": "x"}]}])
    errors = validate_suite(data)
    assert any("assert[0]" in e for e in errors)


def test_suite_from_dict_raises_on_invalid():
    with pytest.raises(SuiteError):
        suite_from_dict({"name": "x", "version": "1", "cases": []})


def test_content_hash_is_stable():
    h1 = suite_from_dict(_suite()).content_hash
    h2 = suite_from_dict(_suite()).content_hash
    assert h1 == h2


def test_content_hash_order_independent():
    cases = [
        {"id": "a", "input": "1", "assert": [{"type": "contains", "value": "1"}]},
        {"id": "b", "input": "2", "assert": [{"type": "contains", "value": "2"}]},
    ]
    forward = suite_from_dict(_suite(cases=cases))
    backward = suite_from_dict(_suite(cases=list(reversed(cases))))
    assert forward.content_hash == backward.content_hash


def test_content_hash_changes_on_edit():
    base = suite_from_dict(_suite()).content_hash
    edited = _suite(
        cases=[{"id": "greeting", "input": "HELLO CHANGED", "assert": [{"type": "contains", "value": "hi"}]}]
    )
    assert suite_from_dict(edited).content_hash != base


def test_case_lookup():
    suite = suite_from_dict(_suite())
    assert suite.case("greeting") is not None
    assert suite.case("nope") is None


def test_load_suite_from_file(tmp_path):
    path = tmp_path / "suite.json"
    path.write_text(json.dumps(_suite()), encoding="utf-8")
    suite = load_suite(str(path))
    assert suite.source_path == str(path)
    assert suite.cases[0].id == "greeting"


def test_invalid_suite_json_explains_fix(tmp_path):
    path = tmp_path / "suite.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(SuiteError, match="fix the JSON syntax and retry"):
        load_suite(str(path))
