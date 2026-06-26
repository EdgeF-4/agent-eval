"""Core data structures shared across the harness.

These are deliberately plain dataclasses with explicit ``to_dict`` /
``from_dict`` helpers rather than a serialization library, so the on-disk
shape of a run is stable, inspectable, and dependency-free.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    """A single tool/function invocation emitted by an agent."""

    name: str
    arguments: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "arguments": dict(self.arguments)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ToolCall":
        return cls(name=data["name"], arguments=dict(data.get("arguments") or {}))


@dataclass(frozen=True)
class Usage:
    """Token accounting for a single response."""

    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def to_dict(self) -> dict[str, Any]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Usage":
        return cls(
            prompt_tokens=int(data.get("prompt_tokens", 0)),
            completion_tokens=int(data.get("completion_tokens", 0)),
        )


@dataclass
class AdapterResponse:
    """Normalized result returned by every adapter.

    Adapters translate whatever the underlying provider returns into this one
    shape so the rest of the harness never has to special-case a vendor.
    """

    output_text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    model: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_text": self.output_text,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
            "usage": self.usage.to_dict(),
            "latency_ms": self.latency_ms,
            "cost_usd": self.cost_usd,
            "model": self.model,
        }


@dataclass
class TestCase:
    """One versioned case: an input plus the assertions it must satisfy."""

    id: str
    input: Any
    assertions: list[dict[str, Any]] = field(default_factory=list)
    description: str = ""
    tags: list[str] = field(default_factory=list)
    seed: int | None = None
    adapter_overrides: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "input": self.input,
            "assert": self.assertions,
            "description": self.description,
            "tags": list(self.tags),
            "seed": self.seed,
            "adapter": self.adapter_overrides,
        }


@dataclass
class AssertionResult:
    """Outcome of evaluating one assertion against one response."""

    type: str
    passed: bool
    score: float
    message: str
    weight: float = 1.0
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "passed": self.passed,
            "score": self.score,
            "message": self.message,
            "weight": self.weight,
            "detail": self.detail,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AssertionResult":
        return cls(
            type=data["type"],
            passed=bool(data["passed"]),
            score=float(data["score"]),
            message=data.get("message", ""),
            weight=float(data.get("weight", 1.0)),
            detail=dict(data.get("detail") or {}),
        )


@dataclass
class CaseResult:
    """Scored outcome for a single case within a run."""

    case_id: str
    passed: bool
    score: float
    assertions: list[AssertionResult] = field(default_factory=list)
    output_text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    error: str | None = None
    description: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "passed": self.passed,
            "score": self.score,
            "assertions": [a.to_dict() for a in self.assertions],
            "output_text": self.output_text,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
            "usage": self.usage.to_dict(),
            "latency_ms": self.latency_ms,
            "cost_usd": self.cost_usd,
            "error": self.error,
            "description": self.description,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CaseResult":
        return cls(
            case_id=data["case_id"],
            passed=bool(data["passed"]),
            score=float(data["score"]),
            assertions=[AssertionResult.from_dict(a) for a in data.get("assertions", [])],
            output_text=data.get("output_text", ""),
            tool_calls=[ToolCall.from_dict(tc) for tc in data.get("tool_calls", [])],
            usage=Usage.from_dict(data.get("usage") or {}),
            latency_ms=float(data.get("latency_ms", 0.0)),
            cost_usd=float(data.get("cost_usd", 0.0)),
            error=data.get("error"),
            description=data.get("description", ""),
            tags=list(data.get("tags") or []),
        )


@dataclass
class RunResult:
    """A complete run of a suite against an adapter."""

    run_id: str
    suite_name: str
    suite_version: str
    suite_hash: str
    adapter: str
    model: str
    seed: int | None
    started_at: str
    finished_at: str
    cases: list[CaseResult] = field(default_factory=list)
    label: str | None = None

    # -- aggregates -------------------------------------------------------
    @property
    def total(self) -> int:
        return len(self.cases)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.cases if c.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def mean_score(self) -> float:
        return sum(c.score for c in self.cases) / self.total if self.total else 0.0

    @property
    def total_cost_usd(self) -> float:
        return sum(c.cost_usd for c in self.cases)

    @property
    def mean_latency_ms(self) -> float:
        return sum(c.latency_ms for c in self.cases) / self.total if self.total else 0.0

    def case(self, case_id: str) -> CaseResult | None:
        for c in self.cases:
            if c.case_id == case_id:
                return c
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "suite_name": self.suite_name,
            "suite_version": self.suite_version,
            "suite_hash": self.suite_hash,
            "adapter": self.adapter,
            "model": self.model,
            "seed": self.seed,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "label": self.label,
            "summary": {
                "total": self.total,
                "passed": self.passed,
                "failed": self.failed,
                "pass_rate": self.pass_rate,
                "mean_score": self.mean_score,
                "total_cost_usd": self.total_cost_usd,
                "mean_latency_ms": self.mean_latency_ms,
            },
            "cases": [c.to_dict() for c in self.cases],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunResult":
        return cls(
            run_id=data["run_id"],
            suite_name=data["suite_name"],
            suite_version=data.get("suite_version", ""),
            suite_hash=data.get("suite_hash", ""),
            adapter=data.get("adapter", ""),
            model=data.get("model", ""),
            seed=data.get("seed"),
            started_at=data.get("started_at", ""),
            finished_at=data.get("finished_at", ""),
            cases=[CaseResult.from_dict(c) for c in data.get("cases", [])],
            label=data.get("label"),
        )
