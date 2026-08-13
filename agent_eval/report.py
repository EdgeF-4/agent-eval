"""Render runs and comparisons to self-contained HTML and to plain text.

The HTML is a single file with inline CSS and no external assets, so a report is
a portable artifact you can email, attach to a CI job, or open offline. Text
renderers back the console output of the CLI. All user-supplied content is
HTML-escaped.
"""

from __future__ import annotations

import html

from .models import CaseResult, RunResult
from .regression import (
    ADDED,
    FIXED,
    REGRESSION,
    REMOVED,
    UNCHANGED_FAIL,
    UNCHANGED_PASS,
    Comparison,
)

_STATUS_LABEL = {
    REGRESSION: "Regression",
    FIXED: "Fixed",
    ADDED: "Added",
    REMOVED: "Removed",
    UNCHANGED_PASS: "Unchanged (pass)",
    UNCHANGED_FAIL: "Unchanged (fail)",
}

# Order used when listing case deltas: worst news first.
_STATUS_ORDER = [REGRESSION, UNCHANGED_FAIL, ADDED, REMOVED, FIXED, UNCHANGED_PASS]

_CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
       background: #0f1117; color: #e6e8ee; line-height: 1.5; }
.wrap { max-width: 980px; margin: 0 auto; padding: 32px 20px 64px; }
h1 { font-size: 24px; margin: 0 0 4px; }
.meta { color: #9aa3b2; font-size: 13px; margin-bottom: 24px; word-break: break-word; }
.meta code { color: #c8cedb; }
.cards { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 28px; }
.card { flex: 1 1 150px; background: #171a23; border: 1px solid #232734; border-radius: 10px; padding: 14px 16px; }
.card .label { font-size: 11px; text-transform: uppercase; letter-spacing: .06em; color: #8b94a6; }
.card .value { font-size: 22px; font-weight: 600; margin-top: 4px; }
.banner { padding: 14px 18px; border-radius: 10px; font-weight: 600; margin-bottom: 24px; }
.banner.ok { background: #0e2a1d; border: 1px solid #1c5238; color: #5ee0a0; }
.banner.bad { background: #2c1416; border: 1px solid #5c2328; color: #ff8d96; }
.case { background: #141722; border: 1px solid #232734; border-radius: 10px; margin-bottom: 10px; overflow: hidden; }
.case > summary { list-style: none; padding: 12px 16px; display: flex; align-items: center; gap: 12px; }
.case > summary::-webkit-details-marker { display: none; }
.badge { font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 999px; white-space: nowrap; }
.badge.pass { background: #11331f; color: #5ee0a0; }
.badge.fail { background: #3a1417; color: #ff8d96; }
.cid { font-weight: 600; flex: 1; }
.cid small { color: #8b94a6; font-weight: 400; display: block; }
.score { color: #9aa3b2; font-variant-numeric: tabular-nums; font-size: 13px; }
.body { padding: 0 16px 14px; border-top: 1px solid #232734; }
.kv { color: #8b94a6; font-size: 12px; margin: 10px 0 4px; text-transform: uppercase; letter-spacing: .05em; }
pre { background: #0b0d13; border: 1px solid #232734; border-radius: 8px; padding: 10px 12px; overflow-x: auto;
      font-size: 12.5px; color: #cdd3df; white-space: pre-wrap; word-break: break-word; margin: 0; }
ul.assertions { list-style: none; margin: 6px 0 0; padding: 0; }
ul.assertions li { padding: 6px 0; border-bottom: 1px solid #1d212c; font-size: 13px; display: flex; gap: 8px; }
ul.assertions li:last-child { border-bottom: none; }
.dot { width: 8px; height: 8px; border-radius: 999px; margin-top: 7px; flex: none; }
.dot.pass { background: #5ee0a0; } .dot.fail { background: #ff8d96; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid #232734; }
th { color: #8b94a6; font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; }
td.num { font-variant-numeric: tabular-nums; text-align: right; }
.row-regression td { background: #1c1012; }
.row-fixed td { background: #0f1f17; }
.pos { color: #5ee0a0; } .neg { color: #ff8d96; }
.foot { color: #6b7384; font-size: 12px; margin-top: 32px; text-align: center; }
"""


def _esc(value: object) -> str:
    return html.escape(str(value))


def _shell(title: str, inner: str) -> str:
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{_esc(title)}</title><style>{_CSS}</style></head>"
        f"<body><div class=\"wrap\">{inner}"
        "<div class=\"foot\">agent-eval report</div></div></body></html>"
    )


def _card(label: str, value: str) -> str:
    return f'<div class="card"><div class="label">{_esc(label)}</div><div class="value">{_esc(value)}</div></div>'


def _case_section(case: CaseResult) -> str:
    badge = "pass" if case.passed else "fail"
    badge_text = "PASS" if case.passed else "FAIL"
    desc = f"<small>{_esc(case.description)}</small>" if case.description else ""
    head = (
        f'<summary><span class="badge {badge}">{badge_text}</span>'
        f'<span class="cid">{_esc(case.case_id)}{desc}</span>'
        f'<span class="score">score {case.score:.2f} · {case.latency_ms:.0f}ms · ${case.cost_usd:.4f}</span>'
        "</summary>"
    )
    parts = [f'<details class="case">{head}<div class="body">']
    if case.error:
        parts.append(
            f'<div class="kv">Error</div><pre>{_esc(case.error)}\n'
            "Next: repair the fixture or adapter input for this case, then rerun agent-eval run."
            "</pre>"
        )
    if case.output_text:
        parts.append(f'<div class="kv">Output</div><pre>{_esc(case.output_text)}</pre>')
    if case.tool_calls:
        rendered = ", ".join(f"{_esc(tc.name)}({_esc(tc.arguments)})" for tc in case.tool_calls)
        parts.append(f'<div class="kv">Tool calls</div><pre>{rendered}</pre>')
    if case.assertions:
        parts.append('<div class="kv">Assertions</div><ul class="assertions">')
        for a in case.assertions:
            dot = "pass" if a.passed else "fail"
            recovery = (
                " Next: correct the evaluated output or assertion expectation, then rerun "
                "agent-eval run."
                if not a.passed
                else ""
            )
            parts.append(
                f'<li><span class="dot {dot}"></span><span>'
                f'<strong>{_esc(a.type)}</strong>: {_esc(a.message + recovery)}</span></li>'
            )
        parts.append("</ul>")
    parts.append("</div></details>")
    return "".join(parts)


def render_run_html(run: RunResult, *, title: str | None = None) -> str:
    title = title or f"agent-eval · {run.suite_name}"
    meta = (
        f"suite <code>{_esc(run.suite_name)}</code> v{_esc(run.suite_version)} "
        f"· adapter <code>{_esc(run.adapter)}</code>/<code>{_esc(run.model)}</code> "
        f"· seed <code>{_esc(run.seed)}</code> · run <code>{_esc(run.run_id)}</code> "
        f"· {_esc(run.finished_at)} · suite hash <code>{_esc(run.suite_hash)}</code>"
    )
    banner_class = "ok" if run.failed == 0 else "bad"
    banner_text = (
        f"All {run.total} cases passed" if run.failed == 0 else f"{run.failed} of {run.total} cases failed"
    )
    if run.failed:
        banner_text += ". Next: open each failed case, repair its output or expectation, and rerun agent-eval run."
    cards = "".join(
        [
            _card("Passed", f"{run.passed}/{run.total}"),
            _card("Pass rate", f"{run.pass_rate * 100:.0f}%"),
            _card("Mean score", f"{run.mean_score:.2f}"),
            _card("Total cost", f"${run.total_cost_usd:.4f}"),
            _card("Mean latency", f"{run.mean_latency_ms:.0f}ms"),
        ]
    )
    cases = "".join(_case_section(c) for c in run.cases)
    inner = (
        f"<h1>{_esc(title)}</h1><div class=\"meta\">{meta}</div>"
        f'<div class="banner {banner_class}">{_esc(banner_text)}</div>'
        f'<div class="cards">{cards}</div>{cases}'
    )
    return _shell(title, inner)


def _delta_card(label: str, value: float, *, unit: str = "", invert: bool = False, fmt: str = "{:+.2f}") -> str:
    text = fmt.format(value) + unit
    if value == 0:
        cls = ""
    else:
        good = (value > 0) != invert
        cls = "pos" if good else "neg"
    return f'<div class="card"><div class="label">{_esc(label)}</div><div class="value {cls}">{_esc(text)}</div></div>'


def _delta_cell(value: float, *, invert: bool = False, fmt: str = "{:+.3f}") -> str:
    if value == 0:
        return f'<td class="num">{fmt.format(value)}</td>'
    good = (value > 0) != invert
    cls = "pos" if good else "neg"
    return f'<td class="num {cls}">{fmt.format(value)}</td>'


def _bool_cell(value: bool | None) -> str:
    if value is None:
        return "<td>n/a</td>"
    return '<td class="pos">pass</td>' if value else '<td class="neg">fail</td>'


def render_comparison_html(comparison: Comparison, *, title: str | None = None) -> str:
    title = title or f"agent-eval regression · {comparison.suite_name}"
    n = len(comparison.regressions)
    banner_class = "bad" if comparison.has_regressions else "ok"
    banner_text = (
        f"{n} regression{'s' if n != 1 else ''} versus baseline"
        if comparison.has_regressions
        else "No regressions versus baseline"
    )
    if comparison.has_regressions:
        banner_text += ". Next: inspect every regression row, repair the candidate, and rerun agent-eval compare --run."
    meta = (
        f"suite <code>{_esc(comparison.suite_name)}</code> · baseline "
        f"<code>{_esc(comparison.baseline_id)}</code> → current <code>{_esc(comparison.current_id)}</code>"
    )
    if comparison.suite_hash_changed:
        meta += (
            ' · <span class="neg">suite changed since baseline. Next: review the '
            "suite diff; if the change is intentional, approve a passing run as the "
            "new baseline, then rerun the comparison.</span>"
        )

    cards = "".join(
        [
            _delta_card("Regressions", float(len(comparison.regressions)), invert=True, fmt="{:.0f}"),
            _delta_card("Fixes", float(len(comparison.fixes)), fmt="{:.0f}"),
            _delta_card("Pass rate Δ", comparison.pass_rate_delta * 100, unit="%", fmt="{:+.0f}"),
            _delta_card("Mean score Δ", comparison.mean_score_delta),
            _delta_card("Cost Δ", comparison.total_cost_delta_usd, unit="", invert=True, fmt="{:+.4f}"),
            _delta_card("Latency Δ", comparison.mean_latency_delta_ms, unit="ms", invert=True, fmt="{:+.0f}"),
        ]
    )

    ordered = sorted(
        comparison.case_deltas,
        key=lambda d: _STATUS_ORDER.index(d.status) if d.status in _STATUS_ORDER else 99,
    )
    rows = []
    for d in ordered:
        row_cls = ""
        if d.status == REGRESSION:
            row_cls = "row-regression"
        elif d.status == FIXED:
            row_cls = "row-fixed"
        status_label = _STATUS_LABEL.get(d.status, d.status)
        if d.status == REGRESSION:
            status_label += ". Next: repair this case and rerun agent-eval compare --run."
        rows.append(
            f'<tr class="{row_cls}"><td>{_esc(d.case_id)}</td>'
            f"<td>{_esc(status_label)}</td>"
            f"{_bool_cell(d.baseline_passed)}{_bool_cell(d.current_passed)}"
            f"{_delta_cell(d.score_delta)}"
            f"{_delta_cell(d.latency_delta_ms, invert=True, fmt='{:+.0f}')}"
            f"{_delta_cell(d.cost_delta_usd, invert=True, fmt='{:+.4f}')}</tr>"
        )
    table = (
        "<table><thead><tr><th>Case</th><th>Status</th><th>Baseline</th><th>Current</th>"
        "<th>Score Δ</th><th>Latency Δ</th><th>Cost Δ</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )

    inner = (
        f"<h1>{_esc(title)}</h1><div class=\"meta\">{meta}</div>"
        f'<div class="banner {banner_class}">{_esc(banner_text)}</div>'
        f'<div class="cards">{cards}</div>{table}'
    )
    return _shell(title, inner)


def write_report(html_text: str, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html_text)


# --------------------------------------------------------------------------- text
def render_run_text(run: RunResult) -> str:
    lines = [
        f"Run {run.run_id} · suite {run.suite_name} v{run.suite_version} · {run.adapter}/{run.model}",
        f"  {run.passed}/{run.total} passed ({run.pass_rate * 100:.0f}%) · "
        f"mean score {run.mean_score:.2f} · ${run.total_cost_usd:.4f} · {run.mean_latency_ms:.0f}ms",
    ]
    for case in run.cases:
        mark = "PASS" if case.passed else "FAIL"
        recovery = (
            " Next: inspect the details below, repair the output or expectation, and rerun agent-eval run."
            if not case.passed
            else ""
        )
        lines.append(f"  [{mark}] {case.case_id}  (score {case.score:.2f}).{recovery}")
        if not case.passed:
            if case.error:
                lines.append(
                    f"         error: {case.error}. Next: repair the fixture or adapter input, "
                    "then rerun agent-eval run."
                )
            for a in case.assertions:
                if not a.passed:
                    lines.append(
                        f"         - {a.type}: {a.message}. Next: correct the output or assertion "
                        "expectation, then rerun agent-eval run."
                    )
    return "\n".join(lines)


def render_comparison_text(comparison: Comparison) -> str:
    lines = [
        f"Comparison {comparison.baseline_id} -> {comparison.current_id} (suite {comparison.suite_name})",
        f"  regressions {len(comparison.regressions)} · fixes {len(comparison.fixes)} · "
        f"added {len(comparison.added)} · removed {len(comparison.removed)}",
        f"  pass rate {comparison.pass_rate_delta * 100:+.0f}% · mean score {comparison.mean_score_delta:+.3f} · "
        f"cost {comparison.total_cost_delta_usd:+.4f} · latency {comparison.mean_latency_delta_ms:+.0f}ms",
    ]
    if comparison.suite_hash_changed:
        lines.append(
            "  ! suite content changed since the baseline. Next: review the suite diff; "
            "if the change is intentional, approve a passing run as the new baseline, "
            "then rerun the comparison."
        )
    for d in comparison.regressions:
        lines.append(
            f"  REGRESSION {d.case_id} (score {d.score_delta:+.2f}). Next: repair this case "
            "and rerun agent-eval compare --run."
        )
    for d in comparison.fixes:
        lines.append(f"  fixed      {d.case_id}")
    return "\n".join(lines)
