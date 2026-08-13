"""Configuration model, loader, and validator.

The config file (``agenteval.config.json`` by convention) is the single source
of truth for *how* a suite runs: which fixture replay to use, pricing for cost
budgets, default budgets, the random seed, and where run history lives.

The validator returns a structured list of errors and warnings with dotted
paths (e.g. ``adapter.type``) so a malformed config produces a precise message
instead of a stack trace.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

VALID_ADAPTER_TYPES = ("mock",)
VALID_FAIL_ON = ("any", "none")
SCHEMA_VERSION = 1

_KNOWN_TOP_LEVEL = {
    "version",
    "suite",
    "adapter",
    "pricing",
    "defaults",
    "seed",
    "store",
    "report",
    "fail_on",
}
_KNOWN_ADAPTER = {
    "type",
    "model",
    "fixtures",
    "extra",
}


class ConfigError(ValueError):
    """Raised when a config is structurally invalid."""


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class AdapterConfig:
    type: str
    model: str = ""
    fixtures: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AdapterConfig":
        return cls(
            type=data.get("type", ""),
            model=data.get("model", ""),
            fixtures=data.get("fixtures"),
            extra=dict(data.get("extra") or {}),
        )


@dataclass
class Pricing:
    input_per_1k_usd: float = 0.0
    output_per_1k_usd: float = 0.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Pricing":
        return cls(
            input_per_1k_usd=float(data.get("input_per_1k_usd", 0.0)),
            output_per_1k_usd=float(data.get("output_per_1k_usd", 0.0)),
        )

    def cost_for(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (
            prompt_tokens / 1000.0 * self.input_per_1k_usd
            + completion_tokens / 1000.0 * self.output_per_1k_usd
        )


@dataclass
class Defaults:
    latency_budget_ms: float | None = None
    cost_budget_usd: float | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Defaults":
        return cls(
            latency_budget_ms=data.get("latency_budget_ms"),
            cost_budget_usd=data.get("cost_budget_usd"),
        )


@dataclass
class ReportConfig:
    output: str = "report.html"
    title: str = "agent-eval report"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReportConfig":
        return cls(
            output=data.get("output", "report.html"),
            title=data.get("title", "agent-eval report"),
        )


@dataclass
class Config:
    suite: str
    adapter: AdapterConfig
    version: int = SCHEMA_VERSION
    pricing: Pricing = field(default_factory=Pricing)
    defaults: Defaults = field(default_factory=Defaults)
    report: ReportConfig = field(default_factory=ReportConfig)
    seed: int | None = None
    store: str = ".agenteval/history.db"
    fail_on: str = "any"
    validation_warnings: tuple[str, ...] = ()
    source_path: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, source_path: str | None = None) -> "Config":
        report = validate_config(data)
        if not report.ok:
            raise ConfigError(
                "invalid config:\n  - " + "\n  - ".join(report.errors)
            )
        return cls(
            suite=data["suite"],
            adapter=AdapterConfig.from_dict(data["adapter"]),
            version=int(data.get("version", SCHEMA_VERSION)),
            pricing=Pricing.from_dict(data.get("pricing") or {}),
            defaults=Defaults.from_dict(data.get("defaults") or {}),
            report=ReportConfig.from_dict(data.get("report") or {}),
            seed=data.get("seed"),
            store=data.get("store", ".agenteval/history.db"),
            fail_on=data.get("fail_on", "any"),
            validation_warnings=tuple(report.warnings),
            source_path=source_path,
        )


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_config(data: Any) -> ValidationReport:
    """Validate a raw config dict, returning errors and warnings.

    This never raises on bad input. It reports. Callers decide whether to
    treat warnings as fatal.
    """
    report = ValidationReport()
    errors, warnings = report.errors, report.warnings

    if not isinstance(data, dict):
        errors.append("root: config must be a JSON object")
        return report

    for key in data:
        if key not in _KNOWN_TOP_LEVEL:
            warnings.append(
                f"{key}: unknown config key (ignored). next: remove it or correct "
                "the key name, then rerun the command"
            )

    version = data.get("version", SCHEMA_VERSION)
    if not isinstance(version, int) or isinstance(version, bool):
        errors.append("version: must be an integer")
    elif version != SCHEMA_VERSION:
        errors.append(f"version: unsupported schema version {version} (expected {SCHEMA_VERSION})")

    suite = data.get("suite")
    if not isinstance(suite, str) or not suite.strip():
        errors.append("suite: required, must be a non-empty path string")

    adapter = data.get("adapter")
    if not isinstance(adapter, dict):
        errors.append("adapter: required, must be an object")
    else:
        _validate_adapter(adapter, errors, warnings)

    if "pricing" in data:
        pricing = data["pricing"]
        if not isinstance(pricing, dict):
            errors.append("pricing: must be an object")
        else:
            for key in ("input_per_1k_usd", "output_per_1k_usd"):
                if key in pricing and not _is_number(pricing[key]):
                    errors.append(f"pricing.{key}: must be a number")

    if "defaults" in data:
        defaults = data["defaults"]
        if not isinstance(defaults, dict):
            errors.append("defaults: must be an object")
        else:
            for key in ("latency_budget_ms", "cost_budget_usd"):
                if key in defaults and defaults[key] is not None and not _is_number(defaults[key]):
                    errors.append(f"defaults.{key}: must be a number or null")

    if "seed" in data and data["seed"] is not None:
        if not isinstance(data["seed"], int) or isinstance(data["seed"], bool):
            errors.append("seed: must be an integer or null")

    if "store" in data and not isinstance(data["store"], str):
        errors.append("store: must be a path string")

    if "fail_on" in data and data["fail_on"] not in VALID_FAIL_ON:
        errors.append(f"fail_on: must be one of {VALID_FAIL_ON}")

    if "report" in data:
        rep = data["report"]
        if not isinstance(rep, dict):
            errors.append("report: must be an object")
        else:
            for key in ("output", "title"):
                if key in rep and not isinstance(rep[key], str):
                    errors.append(f"report.{key}: must be a string")

    return report


def _validate_adapter(adapter: dict[str, Any], errors: list[str], warnings: list[str]) -> None:
    for key in adapter:
        if key not in _KNOWN_ADAPTER:
            warnings.append(
                f"adapter.{key}: unknown adapter key (ignored). next: remove it or "
                "correct the key name, then rerun the command"
            )

    atype = adapter.get("type")
    if atype not in VALID_ADAPTER_TYPES:
        errors.append(
            f"adapter.type: must be 'mock'; export responses to a fixture file "
            "and set adapter.fixtures before retrying"
        )
        return

    if "model" in adapter and not isinstance(adapter["model"], str):
        errors.append(
            "adapter.model: must be a string; use a short label for the "
            "recorded system and retry"
        )
    fixtures = adapter.get("fixtures")
    if not isinstance(fixtures, str) or not fixtures.strip():
        errors.append(
            "adapter.fixtures: required for the 'mock' adapter; set it to a "
            "fixture JSON path and retry"
        )
    if "extra" in adapter and not isinstance(adapter["extra"], dict):
        errors.append(
            "adapter.extra: must be an object; remove it or use JSON key-value "
            "pairs, then retry"
        )


def load_config(path: str) -> Config:
    """Load and validate a config file from ``path``."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"config JSON is invalid at line {exc.lineno}, column {exc.colno}; "
            "fix the JSON syntax and retry"
        ) from exc
    except UnicodeError as exc:
        raise ConfigError(
            "config file is not valid UTF-8; save it as UTF-8 and retry"
        ) from exc
    return Config.from_dict(raw, source_path=path)
