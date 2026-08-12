import json

import pytest

from agent_eval.adapters import (
    AdapterError,
    AdapterRequest,
    MockAdapter,
    available_adapters,
    build_adapter,
)
from agent_eval.config import AdapterConfig, Pricing


def _fixtures():
    return {
        "responses": {
            "by-id": {
                "output": "matched by id",
                "tool_calls": [{"name": "lookup", "arguments": {"x": 1}}],
                "prompt_tokens": 10,
                "completion_tokens": 4,
                "latency_ms": 55,
            },
            "ping": {"output": "pong"},
        },
        "default": {"output": "fallback"},
    }


def _replay(fixtures=None):
    if fixtures is None:
        fixtures = _fixtures()
    return MockAdapter(
        AdapterConfig(type="mock"),
        Pricing(),
        fixtures=fixtures,
    )


def test_replay_lookup_by_case_id():
    response = _replay().generate(AdapterRequest(input="anything", case_id="by-id"))
    assert response.output_text == "matched by id"
    assert response.tool_calls[0].name == "lookup"
    assert response.usage.total_tokens == 14
    assert response.latency_ms == 55


def test_replay_lookup_by_input():
    response = _replay().generate(AdapterRequest(input="ping", case_id="unknown"))
    assert response.output_text == "pong"


def test_replay_falls_back_to_default():
    response = _replay().generate(AdapterRequest(input="nope", case_id="nope"))
    assert response.output_text == "fallback"


def test_replay_failure_explains_how_to_add_a_response():
    fixtures = {"responses": {"a": {"output": "x"}}}
    with pytest.raises(AdapterError, match="add that case"):
        _replay(fixtures).generate(AdapterRequest(input="b", case_id="b"))


def test_replay_loads_from_file(tmp_path):
    path = tmp_path / "responses.json"
    path.write_text(json.dumps(_fixtures()), encoding="utf-8")
    adapter = MockAdapter(
        AdapterConfig(type="mock", fixtures="responses.json"),
        base_dir=str(tmp_path),
    )
    response = adapter.generate(AdapterRequest(input="x", case_id="ping"))
    assert response.output_text == "pong"


def test_replay_missing_fixture_path_explains_fix():
    with pytest.raises(AdapterError, match="set adapter.fixtures"):
        MockAdapter(AdapterConfig(type="mock"))


def test_replay_rejects_invalid_fixture_json(tmp_path):
    path = tmp_path / "responses.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(AdapterError, match="fix the JSON syntax and retry"):
        MockAdapter(
            AdapterConfig(type="mock", fixtures="responses.json"),
            base_dir=str(tmp_path),
        )


@pytest.mark.parametrize(
    ("fixtures", "message"),
    [
        ([], "fixture root must be a JSON object"),
        ({}, "fixture 'responses' must be a JSON object"),
        ({"responses": {"case": "bad"}}, "response 'case' must be a JSON object"),
        ({"responses": {}, "default": []}, "fixture 'default' must be a JSON object"),
    ],
)
def test_replay_rejects_invalid_fixture_shapes(fixtures, message):
    with pytest.raises(AdapterError, match=message):
        _replay(fixtures)


def test_replay_invalid_response_field_explains_fix():
    adapter = _replay(
        {"responses": {"bad": {"output": "x", "prompt_tokens": "many"}}}
    )
    with pytest.raises(AdapterError, match="fix that response and retry"):
        adapter.generate(AdapterRequest(input="x", case_id="bad"))


def test_registry_exposes_only_offline_replay(tmp_path):
    path = tmp_path / "responses.json"
    path.write_text(json.dumps(_fixtures()), encoding="utf-8")
    adapter = build_adapter(
        AdapterConfig(type="mock", fixtures="responses.json"),
        base_dir=str(tmp_path),
    )
    assert isinstance(adapter, MockAdapter)
    assert available_adapters() == ("mock",)


def test_registry_rejects_unsupported_adapter_with_next_step():
    with pytest.raises(AdapterError, match="use 'mock'"):
        build_adapter(AdapterConfig(type="remote-service"))
