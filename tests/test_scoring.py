from agent_eval.models import AssertionResult
from agent_eval.scoring import score_case


def _ar(passed, score, weight=1.0):
    return AssertionResult(type="x", passed=passed, score=score, message="", weight=weight)


def test_empty_assertions_pass_perfect():
    passed, score = score_case([])
    assert passed and score == 1.0


def test_all_pass():
    passed, score = score_case([_ar(True, 1.0), _ar(True, 1.0)])
    assert passed and score == 1.0


def test_any_fail_makes_case_fail():
    passed, score = score_case([_ar(True, 1.0), _ar(False, 0.0)])
    assert not passed
    assert score == 0.5


def test_weighted_mean_score():
    # weights 3 and 1; scores 1.0 and 0.0 -> 0.75
    passed, score = score_case([_ar(True, 1.0, weight=3.0), _ar(True, 0.0, weight=1.0)])
    assert score == 0.75


def test_zero_total_weight_falls_back_to_binary():
    passed, score = score_case([_ar(True, 0.4, weight=0.0)])
    assert passed and score == 1.0
