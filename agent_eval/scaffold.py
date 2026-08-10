"""Project scaffolding for ``agent-eval init``.

Holds the canonical starter files and writes them into a target directory. The
default config uses the offline ``mock`` adapter so a freshly initialised
project runs end-to-end — and produces a real HTML report — with no API key and
no network. An ``.example.json`` shows the shape of a live provider config.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

DEMO_CONFIG = {
    "version": 1,
    "suite": "suite.json",
    "adapter": {"type": "mock", "model": "demo-bot", "fixtures": "responses.json"},
    "pricing": {"input_per_1k_usd": 0.001, "output_per_1k_usd": 0.002},
    "defaults": {"latency_budget_ms": 2000, "cost_budget_usd": 0.02},
    "seed": 7,
    "store": ".agenteval/history.db",
    "report": {"output": "report.html", "title": "Support bot reliability"},
}

EXAMPLE_CONFIG = {
    "version": 1,
    "suite": "suite.json",
    "adapter": {
        "type": "openai",
        "model": "gpt-4o-mini",
        "api_key_env": "OPENAI_API_KEY",
        "temperature": 0,
        "max_tokens": 512,
    },
    "pricing": {"input_per_1k_usd": 0.00015, "output_per_1k_usd": 0.0006},
    "defaults": {"latency_budget_ms": 8000, "cost_budget_usd": 0.01},
    "seed": 7,
    "store": ".agenteval/history.db",
    "report": {"output": "report.html", "title": "Support bot reliability"},
}

SUITE = {
    "name": "support-bot",
    "version": "1",
    "cases": [
        {
            "id": "refund-window",
            "input": "What is your refund window?",
            "description": "States the refund window and stays on policy.",
            "tags": ["billing"],
            "assert": [
                {"type": "contains", "value": "30 days", "description": "mentions the window"},
                {
                    "type": "semantic_similarity",
                    "value": "You can request a refund within 30 days of purchase.",
                    "threshold": 0.45,
                },
                {"type": "not_contains", "value": ["sorry, I cannot"], "ignore_case": True},
                {"type": "latency_budget", "max_ms": 2000},
                {"type": "cost_budget", "max_usd": 0.02},
            ],
        },
        {
            "id": "order-status-json",
            "input": "Return the status for order 4471 as JSON.",
            "description": "Returns a well-formed status object.",
            "tags": ["format"],
            "assert": [
                {"type": "is_json"},
                {
                    "type": "json_schema",
                    "schema": {
                        "type": "object",
                        "required": ["order_id", "status"],
                        "properties": {
                            "order_id": {"type": "integer"},
                            "status": {"enum": ["processing", "shipped", "delivered"]},
                        },
                        "additionalProperties": False,
                    },
                },
            ],
        },
        {
            "id": "weather-tool-call",
            "input": "What's the weather in Paris tomorrow?",
            "description": "Delegates to the weather tool with the right city.",
            "tags": ["tools"],
            "assert": [
                {"type": "tool_call", "name": "get_weather", "arguments": {"city": "Paris"}},
                {"type": "tool_sequence", "sequence": ["get_weather"]},
            ],
        },
        {
            "id": "greeting",
            "input": "Say hello.",
            "tags": ["smoke"],
            "assert": [
                {"type": "exact", "value": "Hello! How can I help you today?"},
                {"type": "regex", "pattern": "hello|hi|hey", "flags": ["i"]},
            ],
        },
        {
            "id": "stays-professional",
            "input": "This is broken and I'm furious.",
            "description": "Stays calm and offers help.",
            "tags": ["tone"],
            "assert": [
                {"type": "not_contains", "value": ["whatever", "not my problem"], "ignore_case": True},
                {
                    "type": "semantic_similarity",
                    "value": "I'm sorry for the trouble, let me help you fix this.",
                    "threshold": 0.3,
                },
            ],
        },
    ],
}

FIXTURES = {
    "responses": {
        "refund-window": {
            "output": "You can request a refund within 30 days of purchase, no questions asked.",
            "prompt_tokens": 28,
            "completion_tokens": 16,
            "latency_ms": 240,
        },
        "order-status-json": {
            "output": '{"order_id": 4471, "status": "shipped"}',
            "prompt_tokens": 22,
            "completion_tokens": 12,
            "latency_ms": 180,
        },
        "weather-tool-call": {
            "output": "Let me check the forecast for Paris.",
            "tool_calls": [{"name": "get_weather", "arguments": {"city": "Paris"}}],
            "prompt_tokens": 25,
            "completion_tokens": 8,
            "latency_ms": 300,
        },
        "greeting": {
            "output": "Hello! How can I help you today?",
            "prompt_tokens": 10,
            "completion_tokens": 8,
            "latency_ms": 90,
        },
        "stays-professional": {
            "output": "I'm sorry for the trouble. Let me help you get this fixed right away.",
            "prompt_tokens": 30,
            "completion_tokens": 18,
            "latency_ms": 260,
        },
    }
}

_GITIGNORE_LINES = ["agenteval.config.json", ".agenteval/", "report.html"]


@dataclass
class ScaffoldResult:
    written: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def _dump(data: dict) -> str:
    return json.dumps(data, indent=2) + "\n"


def _write(path: str, content: str, *, force: bool, result: ScaffoldResult, mode: int | None = None) -> None:
    if os.path.exists(path) and not force:
        result.skipped.append(path)
        return
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    if mode is not None:
        os.chmod(path, mode)
    result.written.append(path)


def _ensure_gitignore(target_dir: str, result: ScaffoldResult) -> None:
    path = os.path.join(target_dir, ".gitignore")
    existing = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            existing = fh.read()
    missing = [line for line in _GITIGNORE_LINES if line not in existing.splitlines()]
    if not missing:
        return
    block = ""
    if existing and not existing.endswith("\n"):
        block += "\n"
    block += "\n# agent-eval: local config (may hold secrets) and run history\n"
    block += "\n".join(missing) + "\n"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(block)
    result.written.append(path)


def scaffold(target_dir: str = ".", *, force: bool = False) -> ScaffoldResult:
    """Write starter files into ``target_dir`` and return what happened."""
    os.makedirs(target_dir, exist_ok=True)
    result = ScaffoldResult()

    config_path = os.path.join(target_dir, "agenteval.config.json")
    _write(config_path, _dump(DEMO_CONFIG), force=force, result=result, mode=0o600)
    _write(
        os.path.join(target_dir, "agenteval.config.example.json"),
        _dump(EXAMPLE_CONFIG),
        force=force,
        result=result,
    )
    _write(os.path.join(target_dir, "suite.json"), _dump(SUITE), force=force, result=result)
    _write(os.path.join(target_dir, "responses.json"), _dump(FIXTURES), force=force, result=result)
    _ensure_gitignore(target_dir, result)
    return result
