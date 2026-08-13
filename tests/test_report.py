from html.parser import HTMLParser

from agent_eval.regression import compare_runs
from agent_eval.report import (
    render_comparison_html,
    render_comparison_text,
    render_run_html,
    render_run_text,
    write_report,
)

from conftest import FIXTURES_GOOD, FIXTURES_REGRESSED, make_run


class _Parser(HTMLParser):
    """Smoke check that the HTML parses without raising."""

    def error(self, message):  # pragma: no cover - HTMLParser hook
        raise ValueError(message)


def _parses(html_text: str) -> bool:
    _Parser().feed(html_text)
    return True


def test_run_html_contains_summary_and_cases(good_run):
    html_text = render_run_html(good_run)
    assert _parses(html_text)
    assert "All 3 cases passed" in html_text
    assert "refund-policy" in html_text
    assert "Pass rate" in html_text
    assert html_text.startswith("<!doctype html>")


def test_run_html_failure_banner(regressed_run):
    html_text = render_run_html(regressed_run)
    assert "cases failed" in html_text
    assert "Next:" in html_text


def test_run_html_escapes_output():
    fixtures = {"responses": {"refund-policy": {"output": "<script>alert(1)</script> refund"}}}
    run = make_run("x", fixtures={**FIXTURES_GOOD, "responses": {**FIXTURES_GOOD["responses"], **fixtures["responses"]}})
    html_text = render_run_html(run)
    assert "<script>alert(1)</script>" not in html_text
    assert "&lt;script&gt;" in html_text


def test_comparison_html_regression_banner():
    cmp = compare_runs(make_run("b", fixtures=FIXTURES_GOOD), make_run("c", fixtures=FIXTURES_REGRESSED))
    html_text = render_comparison_html(cmp)
    assert _parses(html_text)
    assert "2 regressions versus baseline" in html_text
    assert "row-regression" in html_text
    assert "refund-policy" in html_text
    assert "Next:" in html_text


def test_comparison_html_clean_banner():
    cmp = compare_runs(make_run("b", fixtures=FIXTURES_GOOD), make_run("c", fixtures=FIXTURES_GOOD))
    html_text = render_comparison_html(cmp)
    assert "No regressions versus baseline" in html_text


def test_suite_change_warning_explains_review_and_rebaseline():
    baseline = make_run("b", fixtures=FIXTURES_GOOD)
    current = make_run("c", fixtures=FIXTURES_GOOD)
    current.suite_hash = "changed-suite-hash"
    cmp = compare_runs(baseline, current)

    html_text = render_comparison_html(cmp)
    text = render_comparison_text(cmp)
    assert "suite changed since baseline. Next:" in html_text
    assert "approve a passing run as the new baseline" in html_text
    assert "suite content changed since the baseline. Next:" in text
    assert "review the suite diff" in text


def test_run_text_lists_failures(regressed_run):
    text = render_run_text(regressed_run)
    assert "FAIL] refund-policy" in text
    assert "1/3 passed" in text
    assert "Next:" in text


def test_comparison_text(regressed_run):
    cmp = compare_runs(make_run("b", fixtures=FIXTURES_GOOD), make_run("c", fixtures=FIXTURES_REGRESSED))
    text = render_comparison_text(cmp)
    assert "regressions 2" in text
    assert "REGRESSION refund-policy" in text
    assert "Next:" in text


def test_write_report(tmp_path, good_run):
    path = tmp_path / "report.html"
    write_report(render_run_html(good_run), str(path))
    assert path.exists()
    assert "<!doctype html>" in path.read_text(encoding="utf-8")
