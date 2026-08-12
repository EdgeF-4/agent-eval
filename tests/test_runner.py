from agent_eval.adapters.base import Adapter, AdapterError, AdapterRequest
from agent_eval.config import Config
from agent_eval.runner import run_case, run_suite
from agent_eval.suite import suite_from_dict

from conftest import FIXTURES_GOOD, SUITE_DATA, make_config, make_run


def test_good_run_all_pass(good_run):
    assert good_run.total == 3
    assert good_run.passed == 3
    assert good_run.pass_rate == 1.0
    assert good_run.run_id == "run-good"
    assert good_run.suite_name == "support-bot"


def test_run_records_metadata_and_cost(good_run):
    refund = good_run.case("refund-policy")
    assert refund is not None
    assert refund.description == "Answers refund questions."
    assert refund.tags == ["billing"]
    # cost derived from usage and pricing (0.001/0.002 per 1k)
    assert refund.cost_usd > 0
    assert refund.latency_ms == 120  # taken from the mock fixture


def test_regressed_run_fails_two_cases(regressed_run):
    assert regressed_run.passed == 1
    assert not regressed_run.case("refund-policy").passed
    assert not regressed_run.case("status-json").passed
    assert regressed_run.case("weather-tool").passed


def test_seed_is_recorded_and_deterministic():
    run_a = make_run("a")
    run_b = make_run("b")
    assert run_a.seed == 42
    assert run_a.to_dict()["cases"] == run_b.to_dict()["cases"]


def test_on_case_callback_invoked(good_run):
    seen = []
    config = make_config()
    suite = suite_from_dict(SUITE_DATA)
    from agent_eval.adapters.mock import MockAdapter

    adapter = MockAdapter(config.adapter, config.pricing, fixtures=FIXTURES_GOOD)
    run_suite(config, suite, adapter, id_factory=lambda: "x", on_case=seen.append)
    assert len(seen) == 3


class _BoomAdapter(Adapter):
    type = "boom"

    def generate(self, request: AdapterRequest):
        raise AdapterError("fixture replay failed; add the missing case and retry")


def test_adapter_failure_becomes_failing_case():
    config = make_config()
    suite = suite_from_dict(SUITE_DATA)
    run = run_suite(config, suite, _BoomAdapter(config.adapter, config.pricing), id_factory=lambda: "boom")
    assert run.passed == 0
    first = run.cases[0]
    assert first.error is not None
    assert "add the missing case and retry" in first.error
    assert "fix the fixture entry" in first.error


def test_per_case_seed_override_used():
    data = {
        "name": "s",
        "version": "1",
        "cases": [{"id": "c", "input": "x", "seed": 999, "assert": [{"type": "contains", "value": "y"}]}],
    }
    captured = {}

    class _Capture(Adapter):
        type = "capture"

        def generate(self, request):
            captured["seed"] = request.seed
            from agent_eval.models import AdapterResponse

            return AdapterResponse(output_text="y")

    config = make_config()
    suite = suite_from_dict(data)
    run_suite(config, suite, _Capture(config.adapter), id_factory=lambda: "r")
    assert captured["seed"] == 999
