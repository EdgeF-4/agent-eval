from agent_eval.regression import (
    ADDED,
    FIXED,
    REGRESSION,
    REMOVED,
    UNCHANGED_PASS,
    compare_runs,
)

from conftest import make_run, FIXTURES_GOOD, FIXTURES_REGRESSED, SUITE_DATA


def test_clean_comparison_has_no_regressions():
    baseline = make_run("base", fixtures=FIXTURES_GOOD)
    current = make_run("curr", fixtures=FIXTURES_GOOD)
    cmp = compare_runs(baseline, current)
    assert not cmp.has_regressions
    assert len(cmp.regressions) == 0
    assert cmp.pass_rate_delta == 0.0
    assert not cmp.suite_hash_changed


def test_detects_regressions():
    baseline = make_run("base", fixtures=FIXTURES_GOOD)
    current = make_run("curr", fixtures=FIXTURES_REGRESSED)
    cmp = compare_runs(baseline, current)
    assert cmp.has_regressions
    regressed_ids = {d.case_id for d in cmp.regressions}
    assert regressed_ids == {"refund-policy", "status-json"}
    assert cmp.pass_rate_delta < 0
    weather = next(d for d in cmp.case_deltas if d.case_id == "weather-tool")
    assert weather.status == UNCHANGED_PASS


def test_detects_fix():
    baseline = make_run("base", fixtures=FIXTURES_REGRESSED)
    current = make_run("curr", fixtures=FIXTURES_GOOD)
    cmp = compare_runs(baseline, current)
    assert not cmp.has_regressions
    fixed_ids = {d.case_id for d in cmp.fixes}
    assert "refund-policy" in fixed_ids
    assert cmp.pass_rate_delta > 0


def test_added_and_removed_cases():
    two_cases = {
        "name": "support-bot",
        "version": "1",
        "cases": SUITE_DATA["cases"][:2],
    }
    baseline = make_run("base", fixtures=FIXTURES_GOOD)  # 3 cases
    current = make_run("curr", fixtures=FIXTURES_GOOD, suite_data=two_cases)  # 2 cases
    cmp = compare_runs(baseline, current)
    assert {d.case_id for d in cmp.removed} == {"weather-tool"}
    # reverse direction yields an "added" case and a changed suite hash
    cmp2 = compare_runs(current, baseline)
    assert {d.case_id for d in cmp2.added} == {"weather-tool"}
    assert cmp2.suite_hash_changed


def test_added_failing_case_is_not_a_regression():
    one_case = {"name": "support-bot", "version": "1", "cases": SUITE_DATA["cases"][:1]}
    baseline = make_run("base", fixtures=FIXTURES_GOOD, suite_data=one_case)
    current = make_run("curr", fixtures=FIXTURES_REGRESSED)  # refund now fails, plus new cases
    cmp = compare_runs(baseline, current)
    # refund-policy was passing and now fails -> regression
    assert any(d.case_id == "refund-policy" and d.status == REGRESSION for d in cmp.case_deltas)
    # status-json is newly added and failing -> ADDED, not REGRESSION
    status = next(d for d in cmp.case_deltas if d.case_id == "status-json")
    assert status.status == ADDED


def test_comparison_to_dict_shape():
    cmp = compare_runs(make_run("b", fixtures=FIXTURES_GOOD), make_run("c", fixtures=FIXTURES_REGRESSED))
    data = cmp.to_dict()
    assert data["summary"]["regressions"] == 2
    assert "case_deltas" in data
    assert data["baseline_id"] == "b"


def test_score_delta_recorded():
    cmp = compare_runs(make_run("b", fixtures=FIXTURES_GOOD), make_run("c", fixtures=FIXTURES_REGRESSED))
    refund = next(d for d in cmp.case_deltas if d.case_id == "refund-policy")
    assert refund.score_delta < 0
