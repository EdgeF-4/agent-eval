from argparse import Namespace
import json
import os
import sqlite3
import stat

import pytest

from agent_eval.adapters import AdapterError
from agent_eval.cli import Project, _recovery_for, build_parser, main
from agent_eval.config import ConfigError
from agent_eval.suite import SuiteError


@pytest.fixture
def project_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["init"]) == 0
    return tmp_path


def _break_greeting(project_dir):
    """Rewrite fixtures so the 'greeting' case stops matching its regex."""
    path = project_dir / "responses.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["responses"]["greeting"]["output"] = "Salutations, esteemed customer."
    path.write_text(json.dumps(data), encoding="utf-8")


# --------------------------------------------------------------------------- init
def test_init_creates_files_and_secures_config(project_dir):
    for name in ("agenteval.config.json", "suite.json", "responses.json"):
        assert (project_dir / name).exists()
    mode = stat.S_IMODE(os.stat(project_dir / "agenteval.config.json").st_mode)
    assert mode == 0o600


def test_init_is_non_destructive_without_force(project_dir, capsys):
    (project_dir / "suite.json").write_text("custom", encoding="utf-8")
    assert main(["init"]) == 0
    assert (project_dir / "suite.json").read_text(encoding="utf-8") == "custom"
    assert "skipped" in capsys.readouterr().out


def test_init_force_overwrites(project_dir):
    (project_dir / "suite.json").write_text("custom", encoding="utf-8")
    assert main(["init", "--force"]) == 0
    assert (project_dir / "suite.json").read_text(encoding="utf-8") != "custom"


# --------------------------------------------------------------------------- run
def test_run_passes_and_writes_report(project_dir, capsys):
    code = main(["run"])
    out = capsys.readouterr().out
    assert code == 0
    assert "5/5 passed" in out
    assert (project_dir / "report.html").exists()


def test_run_failure_returns_exit_one(project_dir):
    _break_greeting(project_dir)
    assert main(["run"]) == 1


def test_run_no_store_and_no_report(project_dir):
    assert main(["run", "--no-store", "--no-report"]) == 0
    assert not (project_dir / "report.html").exists()
    # nothing stored -> compare cannot find a current run
    assert main(["baseline"]) == 0  # baseline runs its own and stores it


def test_run_surfaces_config_warnings(project_dir, capsys):
    path = project_dir / "agenteval.config.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["unknown_option"] = True
    path.write_text(json.dumps(data), encoding="utf-8")

    assert main(["run", "--no-store", "--no-report"]) == 0
    warning = capsys.readouterr().err
    assert "warning: unknown_option" in warning
    assert "next: remove it or correct the key name" in warning


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("agenteval.config.json", "config file is not valid UTF-8"),
        ("suite.json", "suite file is not valid UTF-8"),
        ("responses.json", "fixture file is not valid UTF-8"),
    ],
)
def test_non_utf8_project_files_fail_without_a_traceback(
    project_dir, capsys, filename, expected
):
    (project_dir / filename).write_bytes(b"\xff\xfe")

    assert main(["run", "--no-store", "--no-report"]) == 2
    error = capsys.readouterr().err
    assert expected in error
    assert "next:" in error
    assert "Traceback" not in error


# --------------------------------------------------------------------------- baseline + compare
def test_compare_clean_has_no_regressions(project_dir, capsys):
    assert main(["baseline"]) == 0
    code = main(["compare", "--run"])
    out = capsys.readouterr().out
    assert code == 0
    assert "regressions 0" in out


def test_compare_detects_regression(project_dir, capsys):
    assert main(["baseline"]) == 0
    _break_greeting(project_dir)
    code = main(["compare", "--run"])
    out = capsys.readouterr().out
    assert code == 1
    assert "REGRESSION greeting" in out


def test_compare_without_baseline_is_usage_error(project_dir, capsys):
    main(["run"])
    code = main(["compare"])
    assert code == 2
    err = capsys.readouterr().err
    assert "no baseline" in err
    assert "next: run `agent-eval baseline`" in err


def test_baseline_set_unknown_run_is_usage_error(project_dir, capsys):
    code = main(["baseline", "does-not-exist"])
    assert code == 2
    err = capsys.readouterr().err
    assert "error:" in err
    assert "next: run `agent-eval run`" in err


def test_baseline_latest(project_dir):
    main(["run"])
    assert main(["baseline", "--latest"]) == 0


def test_baseline_latest_without_runs_explains_recovery(project_dir, capsys):
    code = main(["baseline", "--latest"])
    assert code == 2
    err = capsys.readouterr().err
    assert "no runs in history" in err
    assert "agent-eval baseline --latest" in err


# --------------------------------------------------------------------------- report
def test_report_run_and_compare(project_dir):
    main(["baseline"])
    main(["run"])
    assert main(["report", "--output", "r1.html"]) == 0
    assert (project_dir / "r1.html").exists()
    assert main(["compare", "--run"]) == 0
    assert main(["report", "--compare", "--output", "r2.html"]) == 0
    assert (project_dir / "r2.html").exists()


def test_report_without_history_is_usage_error(project_dir, capsys):
    code = main(["report"])
    assert code == 2
    err = capsys.readouterr().err
    assert "no run found" in err
    assert "next: run `agent-eval run`" in err


def test_report_compare_without_history_explains_both_steps(project_dir, capsys):
    code = main(["report", "--compare"])
    assert code == 2
    err = capsys.readouterr().err
    assert "need both a baseline and a current run" in err
    assert "agent-eval baseline" in err
    assert "agent-eval run" in err


# --------------------------------------------------------------------------- errors / parser
def test_missing_config_is_usage_error(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    code = main(["run"])
    assert code == 2
    err = capsys.readouterr().err
    assert "config not found" in err
    assert "next: run `agent-eval init`" in err


def test_invalid_config_explains_fix_and_retry(project_dir, capsys):
    path = project_dir / "agenteval.config.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["adapter"] = {"type": "remote-service"}
    path.write_text(json.dumps(data), encoding="utf-8")

    code = main(["run"])
    assert code == 2
    err = capsys.readouterr().err
    assert "adapter.type" in err
    assert "next: fix each dotted config field" in err


def test_unknown_command_explains_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["not-a-command"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "error:" in err
    assert "next: run `agent-eval --help`" in err


def test_unexpected_command_failure_is_bounded(monkeypatch, capsys):
    def fail_load(cls, config_path):
        raise RuntimeError("private implementation detail")

    monkeypatch.setattr(Project, "load", classmethod(fail_load))

    assert main(["run"]) == 2
    error = capsys.readouterr().err
    assert "command stopped unexpectedly (RuntimeError)" in error
    assert "next: run `python -m pytest -q`" in error
    assert "private implementation detail" not in error
    assert "Traceback" not in error


@pytest.mark.parametrize(
    "error",
    [
        ConfigError("bad config"),
        SuiteError("bad suite"),
        AdapterError("bad fixture"),
        FileNotFoundError("missing file"),
        KeyError("missing run"),
        sqlite3.OperationalError("bad history"),
        OSError("bad path"),
    ],
)
def test_expected_error_families_have_recovery_instructions(error):
    recovery = _recovery_for(error, Namespace(command="run", config="config.json"))
    assert any(word in recovery for word in ("fix", "check", "run"))
    assert "retry" in recovery or "rerun" in recovery


def test_parser_has_all_commands():
    parser = build_parser()
    # argparse exits on unknown command; known ones parse cleanly
    for command in ("init", "run", "baseline", "compare", "report"):
        args = parser.parse_args([command])
        assert args.command == command


def test_version_flag_exits_zero(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "agent-eval" in capsys.readouterr().out
