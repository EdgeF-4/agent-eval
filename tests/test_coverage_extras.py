"""Targeted tests for remaining error/edge branches across adapters and helpers."""

import pytest

from agent_eval.adapters import AnthropicAdapter, OpenAIAdapter
from agent_eval.adapters.base import AdapterError, AdapterRequest
from agent_eval.assertions import evaluate_assertion
from agent_eval.assertions.base import EvalContext
from agent_eval.config import AdapterConfig
from agent_eval.embedding import similarity
from agent_eval.jsonschema_mini import is_valid


class _Fake:
    def __init__(self, response):
        self.response = response
        self.last = None

    def __call__(self, url, payload, headers, timeout):
        self.last = {"url": url, "payload": payload, "headers": headers}
        return self.response


def _ctx(output):
    return EvalContext(output_text=output)


# ----------------------------------------------------------------- adapters
def test_messages_from_input_rejects_bad_type():
    adapter = OpenAIAdapter(AdapterConfig(type="openai", model="m", api_key="k"))
    with pytest.raises(AdapterError):
        adapter._messages_from_input(123)


def test_openai_invalid_tool_arguments_become_raw():
    transport = _Fake(
        {
            "choices": [
                {"message": {"content": None, "tool_calls": [{"function": {"name": "f", "arguments": "{bad"}}]}}
            ],
            "usage": {},
        }
    )
    cfg = AdapterConfig(type="openai", model="m", api_key="k", max_tokens=16)
    resp = OpenAIAdapter(cfg, transport=transport).generate(
        AdapterRequest(input="hi", tools=[{"type": "function"}])
    )
    assert resp.tool_calls[0].arguments == {"_raw": "{bad"}
    assert transport.last["payload"]["max_tokens"] == 16
    assert transport.last["payload"]["tools"] == [{"type": "function"}]


def test_anthropic_with_tools_and_unknown_block():
    transport = _Fake(
        {
            "content": [
                {"type": "thinking", "text": "ignored"},
                {"type": "tool_use", "name": "lookup", "input": {"id": 1}},
            ],
            "usage": {"input_tokens": 2, "output_tokens": 1},
        }
    )
    cfg = AdapterConfig(type="anthropic", model="m", api_key="k")
    resp = AnthropicAdapter(cfg, transport=transport).generate(
        AdapterRequest(input="hi", tools=[{"name": "lookup"}])
    )
    assert resp.output_text == ""
    assert resp.tool_calls[0].name == "lookup"
    assert transport.last["payload"]["tools"] == [{"name": "lookup"}]


# ----------------------------------------------------------------- json_schema assertion
def test_json_schema_balanced_object_fallback():
    schema = {"type": "object", "required": ["id"]}
    text = 'Sure — here it is: {"id": 9} (let me know if you need more).'
    assert evaluate_assertion({"type": "json_schema", "schema": schema}, _ctx(text)).passed


def test_json_schema_invalid_fenced_block_fails():
    text = "```json\n{not valid}\n```"
    res = evaluate_assertion({"type": "json_schema", "schema": {"type": "object"}}, _ctx(text))
    assert not res.passed


# ----------------------------------------------------------------- jsonschema_mini
def test_boolean_schemas():
    assert is_valid("anything", True)
    assert not is_valid("anything", False)


# ----------------------------------------------------------------- embedding
def test_char_ngram_handles_short_text():
    # shorter than the trigram window exercises the short-string branch
    assert similarity("ab", "ab", "char_ngram") == pytest.approx(1.0)
