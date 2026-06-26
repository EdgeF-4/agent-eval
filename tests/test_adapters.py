import json

import pytest

from agent_eval.adapters import (
    AdapterError,
    AdapterRequest,
    AnthropicAdapter,
    HttpAdapter,
    MockAdapter,
    OpenAIAdapter,
    available_adapters,
    build_adapter,
    resolve_api_key,
)
from agent_eval.config import AdapterConfig, Pricing


class FakeTransport:
    """Records the last request and returns a pre-set response dict."""

    def __init__(self, response):
        self.response = response
        self.calls = []

    def __call__(self, url, payload, headers, timeout):
        self.calls.append({"url": url, "payload": payload, "headers": headers, "timeout": timeout})
        return self.response

    @property
    def last(self):
        return self.calls[-1]


# --------------------------------------------------------------------------- mock
def _mock_fixtures():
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


def _mock(fixtures=None):
    return MockAdapter(AdapterConfig(type="mock"), Pricing(), fixtures=fixtures or _mock_fixtures())


def test_mock_lookup_by_case_id():
    resp = _mock().generate(AdapterRequest(input="anything", case_id="by-id"))
    assert resp.output_text == "matched by id"
    assert resp.tool_calls[0].name == "lookup"
    assert resp.usage.total_tokens == 14
    assert resp.latency_ms == 55


def test_mock_lookup_by_input():
    resp = _mock().generate(AdapterRequest(input="ping", case_id="unknown"))
    assert resp.output_text == "pong"


def test_mock_falls_back_to_default():
    resp = _mock().generate(AdapterRequest(input="nope", case_id="nope"))
    assert resp.output_text == "fallback"


def test_mock_raises_without_default():
    fixtures = {"responses": {"a": {"output": "x"}}}
    with pytest.raises(AdapterError):
        _mock(fixtures).generate(AdapterRequest(input="b", case_id="b"))


def test_mock_loads_from_file(tmp_path):
    path = tmp_path / "responses.json"
    path.write_text(json.dumps(_mock_fixtures()), encoding="utf-8")
    adapter = MockAdapter(AdapterConfig(type="mock", fixtures="responses.json"), base_dir=str(tmp_path))
    resp = adapter.generate(AdapterRequest(input="x", case_id="ping"))
    assert resp.output_text == "pong"


def test_mock_missing_fixtures_path_errors():
    with pytest.raises(AdapterError):
        MockAdapter(AdapterConfig(type="mock"))


# --------------------------------------------------------------------------- http
def test_http_builds_payload_and_parses():
    transport = FakeTransport(
        {
            "output": "hello there",
            "tool_calls": [{"name": "search", "arguments": {"q": "x"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        }
    )
    cfg = AdapterConfig(type="http", model="local-1", base_url="http://localhost:9000/run", max_tokens=64)
    adapter = HttpAdapter(cfg, transport=transport)
    resp = adapter.generate(AdapterRequest(input="hi", seed=42, tools=[{"name": "search"}]))
    assert resp.output_text == "hello there"
    assert resp.tool_calls[0].name == "search"
    assert resp.usage.prompt_tokens == 7
    payload = transport.last["payload"]
    assert payload["input"] == "hi"
    assert payload["seed"] == 42
    assert payload["model"] == "local-1"
    assert payload["max_tokens"] == 64


def test_http_accepts_input_output_token_aliases():
    transport = FakeTransport({"text": "ok", "usage": {"input_tokens": 5, "output_tokens": 2}})
    adapter = HttpAdapter(AdapterConfig(type="http", model="m", base_url="http://x"), transport=transport)
    resp = adapter.generate(AdapterRequest(input="hi"))
    assert resp.output_text == "ok"
    assert resp.usage.prompt_tokens == 5
    assert resp.usage.completion_tokens == 2


def test_http_injects_bearer_from_inline_key():
    transport = FakeTransport({"output": "x"})
    cfg = AdapterConfig(type="http", model="m", base_url="http://x", api_key="secret-token")
    HttpAdapter(cfg, transport=transport).generate(AdapterRequest(input="hi"))
    assert transport.last["headers"]["Authorization"] == "Bearer secret-token"


def test_http_requires_base_url():
    adapter = HttpAdapter(AdapterConfig(type="http", model="m"), transport=FakeTransport({}))
    with pytest.raises(AdapterError):
        adapter.generate(AdapterRequest(input="hi"))


# --------------------------------------------------------------------------- openai
def test_openai_parses_content_and_usage():
    transport = FakeTransport(
        {
            "model": "gpt-test",
            "choices": [{"message": {"content": "the answer is 4"}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 6},
        }
    )
    cfg = AdapterConfig(type="openai", model="gpt-test", api_key="sk-test")
    resp = OpenAIAdapter(cfg, transport=transport).generate(AdapterRequest(input="2+2?", seed=1))
    assert resp.output_text == "the answer is 4"
    assert resp.usage.completion_tokens == 6
    assert transport.last["url"].endswith("/chat/completions")
    assert transport.last["payload"]["messages"] == [{"role": "user", "content": "2+2?"}]
    assert transport.last["headers"]["Authorization"] == "Bearer sk-test"


def test_openai_parses_tool_calls_with_json_string_arguments():
    transport = FakeTransport(
        {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [
                            {"function": {"name": "get_weather", "arguments": '{"city": "Paris"}'}}
                        ],
                    }
                }
            ],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        }
    )
    cfg = AdapterConfig(type="openai", model="m", api_key="sk")
    resp = OpenAIAdapter(cfg, transport=transport).generate(AdapterRequest(input="weather?"))
    assert resp.output_text == ""
    assert resp.tool_calls[0].name == "get_weather"
    assert resp.tool_calls[0].arguments == {"city": "Paris"}


def test_openai_requires_api_key():
    adapter = OpenAIAdapter(AdapterConfig(type="openai", model="m"), transport=FakeTransport({}))
    with pytest.raises(AdapterError):
        adapter.generate(AdapterRequest(input="hi"))


# --------------------------------------------------------------------------- anthropic
def test_anthropic_parses_text_and_tool_use():
    transport = FakeTransport(
        {
            "model": "test-anthropic",
            "content": [
                {"type": "text", "text": "Sure, "},
                {"type": "text", "text": "here you go."},
                {"type": "tool_use", "name": "lookup", "input": {"id": 7}},
            ],
            "usage": {"input_tokens": 9, "output_tokens": 5},
        }
    )
    cfg = AdapterConfig(type="anthropic", model="test-anthropic", api_key="ak", extra={"system": "Be brief."})
    resp = AnthropicAdapter(cfg, transport=transport).generate(AdapterRequest(input="hi"))
    assert resp.output_text == "Sure, here you go."
    assert resp.tool_calls[0].arguments == {"id": 7}
    assert resp.usage.prompt_tokens == 9
    payload = transport.last["payload"]
    assert payload["system"] == "Be brief."
    assert payload["max_tokens"] == 1024
    assert transport.last["headers"]["x-api-key"] == "ak"
    assert transport.last["headers"]["anthropic-version"]


# --------------------------------------------------------------------------- registry / auth
def test_build_adapter_each_type():
    assert isinstance(build_adapter(AdapterConfig(type="http", model="m", base_url="http://x")), HttpAdapter)
    assert isinstance(build_adapter(AdapterConfig(type="openai", model="m")), OpenAIAdapter)
    assert isinstance(build_adapter(AdapterConfig(type="anthropic", model="m")), AnthropicAdapter)
    assert set(available_adapters()) == {"mock", "http", "openai", "anthropic"}


def test_build_adapter_unknown_type_errors():
    with pytest.raises(AdapterError):
        build_adapter(AdapterConfig(type="telepathy"))


def test_resolve_api_key_prefers_env(monkeypatch):
    monkeypatch.setenv("MY_KEY", "from-env")
    cfg = AdapterConfig(type="openai", model="m", api_key_env="MY_KEY", api_key="inline")
    assert resolve_api_key(cfg) == "from-env"


def test_resolve_api_key_inline_fallback(monkeypatch):
    monkeypatch.delenv("MISSING_KEY", raising=False)
    cfg = AdapterConfig(type="openai", model="m", api_key_env="MISSING_KEY", api_key="inline")
    assert resolve_api_key(cfg) == "inline"


def test_resolve_api_key_optional_returns_none():
    assert resolve_api_key(AdapterConfig(type="http", model="m"), required=False) is None
