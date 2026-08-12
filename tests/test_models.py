from agent_eval.models import (
    AdapterResponse,
    AssertionResult,
    CaseResult,
    RunResult,
    ToolCall,
    Usage,
)


def test_usage_total_tokens():
    u = Usage(prompt_tokens=10, completion_tokens=5)
    assert u.total_tokens == 15
    assert u.to_dict()["total_tokens"] == 15


def test_tool_call_round_trip():
    tc = ToolCall(name="search", arguments={"q": "weather"})
    again = ToolCall.from_dict(tc.to_dict())
    assert again == tc


def test_adapter_response_defaults():
    r = AdapterResponse(output_text="hi")
    assert r.tool_calls == []
    assert r.usage.total_tokens == 0
    assert r.to_dict()["output_text"] == "hi"


def _case(passed: bool, score: float, cost: float = 0.0, latency: float = 0.0) -> CaseResult:
    return CaseResult(
        case_id=f"c{int(score * 100)}-{passed}",
        passed=passed,
        score=score,
        assertions=[AssertionResult(type="contains", passed=passed, score=score, message="")],
        cost_usd=cost,
        latency_ms=latency,
    )


def test_run_result_aggregates():
    run = RunResult(
        run_id="r1",
        suite_name="s",
        suite_version="1",
        suite_hash="abc",
        adapter="mock",
        model="m",
        seed=42,
        started_at="t0",
        finished_at="t1",
        cases=[
            _case(True, 1.0, cost=0.01, latency=100),
            _case(False, 0.0, cost=0.02, latency=300),
        ],
    )
    assert run.total == 2
    assert run.passed == 1
    assert run.failed == 1
    assert run.pass_rate == 0.5
    assert run.mean_score == 0.5
    assert abs(run.total_cost_usd - 0.03) < 1e-9
    assert run.mean_latency_ms == 200


def test_run_result_empty_aggregates_safe():
    run = RunResult(
        run_id="r",
        suite_name="s",
        suite_version="1",
        suite_hash="h",
        adapter="mock",
        model="m",
        seed=None,
        started_at="t",
        finished_at="t",
        cases=[],
    )
    assert run.pass_rate == 0.0
    assert run.mean_score == 0.0
    assert run.mean_latency_ms == 0.0


def test_run_result_round_trip_and_lookup():
    run = RunResult(
        run_id="r1",
        suite_name="s",
        suite_version="1",
        suite_hash="abc",
        adapter="mock",
        model="m",
        seed=42,
        started_at="t0",
        finished_at="t1",
        cases=[_case(True, 1.0)],
    )
    restored = RunResult.from_dict(run.to_dict())
    assert restored.run_id == "r1"
    assert restored.passed == 1
    assert restored.cases[0].assertions[0].type == "contains"
    assert run.case(run.cases[0].case_id) is not None
    assert run.case("missing") is None
