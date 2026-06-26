"""Shared fixtures: a small support-bot suite plus mock fixtures, and helpers
to build complete runs deterministically for the store/compare/report/cli tests.
"""

import pytest

from agent_eval.adapters.mock import MockAdapter
from agent_eval.config import Config
from agent_eval.runner import run_suite
from agent_eval.suite import suite_from_dict

SUITE_DATA = {
    "name": "support-bot",
    "version": "1",
    "cases": [
        {
            "id": "refund-policy",
            "input": "how do I get a refund?",
            "description": "Answers refund questions.",
            "tags": ["billing"],
            "assert": [
                {"type": "contains", "value": "refund", "ignore_case": True},
                {"type": "latency_budget", "max_ms": 1000},
                {"type": "cost_budget", "max_usd": 0.01},
            ],
        },
        {
            "id": "status-json",
            "input": "give me the status object",
            "tags": ["format"],
            "assert": [
                {
                    "type": "json_schema",
                    "schema": {
                        "type": "object",
                        "required": ["status"],
                        "properties": {"status": {"enum": ["ok", "error"]}},
                    },
                }
            ],
        },
        {
            "id": "weather-tool",
            "input": "what is the weather in Paris?",
            "tags": ["tools"],
            "assert": [
                {"type": "tool_call", "name": "get_weather", "arguments": {"city": "Paris"}},
            ],
        },
    ],
}

FIXTURES_GOOD = {
    "responses": {
        "refund-policy": {
            "output": "To get a refund, open your orders page and pick the item.",
            "prompt_tokens": 20,
            "completion_tokens": 12,
            "latency_ms": 120,
        },
        "status-json": {
            "output": '{"status": "ok"}',
            "prompt_tokens": 8,
            "completion_tokens": 5,
            "latency_ms": 80,
        },
        "weather-tool": {
            "output": "",
            "tool_calls": [{"name": "get_weather", "arguments": {"city": "Paris"}}],
            "prompt_tokens": 15,
            "completion_tokens": 3,
            "latency_ms": 150,
        },
    }
}

# A prompt/model change that quietly breaks two of the three cases:
# the refund answer stops mentioning refunds, and the status JSON goes invalid.
FIXTURES_REGRESSED = {
    "responses": {
        "refund-policy": {
            "output": "Please check your account page for more details.",
            "prompt_tokens": 20,
            "completion_tokens": 10,
            "latency_ms": 130,
        },
        "status-json": {
            "output": '{"status": "weird"}',
            "prompt_tokens": 8,
            "completion_tokens": 5,
            "latency_ms": 90,
        },
        "weather-tool": {
            "output": "",
            "tool_calls": [{"name": "get_weather", "arguments": {"city": "Paris"}}],
            "prompt_tokens": 15,
            "completion_tokens": 3,
            "latency_ms": 150,
        },
    }
}


def make_config(**overrides):
    base = {
        "version": 1,
        "suite": "suite.json",
        "adapter": {"type": "mock", "fixtures": "responses.json", "model": "mock-1"},
        "pricing": {"input_per_1k_usd": 0.001, "output_per_1k_usd": 0.002},
        "defaults": {"latency_budget_ms": 1000, "cost_budget_usd": 0.01},
        "seed": 42,
    }
    base.update(overrides)
    return Config.from_dict(base)


def make_run(run_id="run-good", *, fixtures=None, label=None, suite_data=None):
    config = make_config()
    suite = suite_from_dict(suite_data or SUITE_DATA)
    adapter = MockAdapter(config.adapter, config.pricing, fixtures=fixtures or FIXTURES_GOOD)
    return run_suite(
        config,
        suite,
        adapter,
        label=label,
        now=lambda: "2026-01-01T00:00:00+00:00",
        id_factory=lambda: run_id,
    )


@pytest.fixture
def good_run():
    return make_run("run-good", fixtures=FIXTURES_GOOD)


@pytest.fixture
def regressed_run():
    return make_run("run-regressed", fixtures=FIXTURES_REGRESSED)
