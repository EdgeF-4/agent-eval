"""Command-line interface: init, run, baseline, compare, report.

Exit codes are CI-friendly:

* ``0``: success / all cases passed / no regressions
* ``1``: cases failed (``run``) or regressions found (``compare``)
* ``2``: usage or configuration error
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from dataclasses import dataclass

from . import __version__
from .adapters.base import Adapter, AdapterError
from .adapters.registry import build_adapter
from .config import Config, ConfigError, load_config
from .regression import compare_runs
from .report import (
    render_comparison_html,
    render_comparison_text,
    render_run_html,
    render_run_text,
    write_report,
)
from .runner import run_suite
from .scaffold import scaffold
from .store import Store
from .suite import Suite, SuiteError, load_suite

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2

DEFAULT_CONFIG = "agenteval.config.json"


class ActionableArgumentParser(argparse.ArgumentParser):
    """Argparse variant that always tells a caller what to run next."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(
            EXIT_USAGE,
            f"error: {message}\nnext: run `{self.prog} --help`, choose a listed command, and retry\n",
        )


def _print_error(message: str, next_action: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    print(f"next: {next_action}", file=sys.stderr)


def _recovery_for(exc: Exception, args: argparse.Namespace) -> str:
    command = getattr(args, "command", "run")
    config = getattr(args, "config", DEFAULT_CONFIG)
    retry = f"agent-eval {command} --config {config}" if command != "init" else "agent-eval init"
    if isinstance(exc, ConfigError):
        return f"fix each dotted config field above, then rerun `{retry}`"
    if isinstance(exc, SuiteError):
        return f"fix each listed suite field, then rerun `{retry}`"
    if isinstance(exc, AdapterError):
        return f"check the fixture path, case id, and default response, then rerun `{retry}`"
    if isinstance(exc, FileNotFoundError):
        return "run `agent-eval init` in the intended project directory, then retry"
    if isinstance(exc, KeyError):
        return "run `agent-eval run`, choose a run id printed by the command, then retry"
    if isinstance(exc, sqlite3.Error):
        return "check that the history directory exists and is writable, then retry"
    return "check the printed path and its parent-directory permissions, then retry"


def _resolve(base_dir: str, path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(base_dir, path)


@dataclass
class Project:
    config: Config
    base_dir: str
    suite: Suite
    adapter: Adapter
    store: Store

    @classmethod
    def load(cls, config_path: str) -> "Project":
        if not os.path.exists(config_path):
            raise FileNotFoundError(
                f"config not found: {config_path}. Run `agent-eval init` to create one"
            )
        config = load_config(config_path)
        for warning in config.validation_warnings:
            print(f"warning: {warning}", file=sys.stderr)
        base_dir = os.path.dirname(os.path.abspath(config_path))
        suite = load_suite(_resolve(base_dir, config.suite))
        adapter = build_adapter(config.adapter, config.pricing, base_dir=base_dir)
        store = Store(_resolve(base_dir, config.store))
        return cls(config, base_dir, suite, adapter, store)

    def new_run(self):
        return run_suite(self.config, self.suite, self.adapter)

    def close(self) -> None:
        self.store.close()


# --------------------------------------------------------------------------- init
def cmd_init(args: argparse.Namespace) -> int:
    result = scaffold(args.dir, force=args.force)
    for path in result.written:
        print(f"  created  {path}")
    for path in result.skipped:
        print(f"  skipped  {path} (exists; use --force to overwrite)")
    if result.written:
        print("\nScaffolded an offline demo. Try it now:\n  agent-eval run")
    else:
        print("\nNothing written. Use --force to overwrite existing files.")
    return EXIT_OK


# --------------------------------------------------------------------------- run
def cmd_run(args: argparse.Namespace) -> int:
    project = Project.load(args.config)
    try:
        run = project.new_run()
        print(render_run_text(run))
        if not args.no_store:
            project.store.save_run(run)
        if not args.no_report:
            report_path = args.report or project.config.report.output
            write_report(render_run_html(run, title=project.config.report.title), report_path)
            print(f"\nReport: {report_path}")
        print(f"Run id: {run.run_id}")
    finally:
        project.close()

    if run.failed and project.config.fail_on == "any":
        return EXIT_FAIL
    return EXIT_OK


# --------------------------------------------------------------------------- baseline
def cmd_baseline(args: argparse.Namespace) -> int:
    project = Project.load(args.config)
    try:
        suite_name = project.suite.name
        if args.run_id:
            project.store.set_baseline(suite_name, args.run_id)
            print(f"Baseline for '{suite_name}' set to {args.run_id}")
        elif args.latest:
            latest = project.store.latest_run(suite_name)
            if latest is None:
                _print_error(
                    f"no runs in history for '{suite_name}'",
                    "run `agent-eval run`, then run `agent-eval baseline --latest` again",
                )
                return EXIT_USAGE
            project.store.set_baseline(suite_name, latest.run_id)
            print(f"Baseline for '{suite_name}' set to {latest.run_id}")
        else:
            run = project.new_run()
            project.store.save_run(run)
            project.store.set_baseline(suite_name, run.run_id)
            print(render_run_text(run))
            print(f"\nBaseline for '{suite_name}' set to {run.run_id}")
    finally:
        project.close()
    return EXIT_OK


# --------------------------------------------------------------------------- compare
def _select_current(project: Project, args: argparse.Namespace):
    if args.run:
        run = project.new_run()
        project.store.save_run(run)
        return run
    if args.current:
        return project.store.get_run(args.current)
    return project.store.latest_run(project.suite.name)


def cmd_compare(args: argparse.Namespace) -> int:
    project = Project.load(args.config)
    try:
        current = _select_current(project, args)
        if current is None:
            _print_error(
                "no current run found",
                "run `agent-eval compare --run` to create and compare one",
            )
            return EXIT_USAGE

        if args.baseline:
            baseline = project.store.get_run(args.baseline)
        else:
            baseline = project.store.get_baseline(project.suite.name)
        if baseline is None:
            _print_error(
                "no baseline set",
                "run `agent-eval baseline`, then rerun the comparison",
            )
            return EXIT_USAGE

        comparison = compare_runs(baseline, current)
        print(render_comparison_text(comparison))
        if args.report:
            write_report(render_comparison_html(comparison), args.report)
            print(f"\nReport: {args.report}")
    finally:
        project.close()

    return EXIT_FAIL if comparison.has_regressions else EXIT_OK


# --------------------------------------------------------------------------- report
def cmd_report(args: argparse.Namespace) -> int:
    project = Project.load(args.config)
    try:
        output = args.output or project.config.report.output
        title = project.config.report.title
        if args.compare:
            baseline = (
                project.store.get_run(args.baseline)
                if args.baseline
                else project.store.get_baseline(project.suite.name)
            )
            current = (
                project.store.get_run(args.current)
                if args.current
                else project.store.latest_run(project.suite.name)
            )
            if baseline is None or current is None:
                _print_error(
                    "need both a baseline and a current run to compare",
                    "run `agent-eval baseline`, run `agent-eval run`, then retry the report",
                )
                return EXIT_USAGE
            html = render_comparison_html(compare_runs(baseline, current), title=title)
        else:
            run = (
                project.store.get_run(args.run_id)
                if args.run_id
                else project.store.latest_run(project.suite.name)
            )
            if run is None:
                _print_error(
                    "no run found in history",
                    "run `agent-eval run`, then rerun the report",
                )
                return EXIT_USAGE
            html = render_run_html(run, title=title)
        write_report(html, output)
        print(f"Wrote {output}")
    finally:
        project.close()
    return EXIT_OK


# --------------------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    parser = ActionableArgumentParser(
        prog="agent-eval",
        description="Deterministic offline regression harness for stored response fixtures.",
    )
    parser.add_argument("--version", action="version", version=f"agent-eval {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    common = ActionableArgumentParser(add_help=False)
    common.add_argument(
        "--config",
        default=DEFAULT_CONFIG,
        help=f"path to the config file (default: {DEFAULT_CONFIG})",
    )

    p_init = sub.add_parser("init", help="scaffold a config, suite, and offline fixtures")
    p_init.add_argument("--dir", default=".", help="target directory (default: .)")
    p_init.add_argument("--force", action="store_true", help="overwrite existing files")
    p_init.set_defaults(func=cmd_init)

    p_run = sub.add_parser("run", parents=[common], help="run the suite and score every case")
    p_run.add_argument("--report", help="HTML report path (default: config report.output)")
    p_run.add_argument("--no-report", action="store_true", help="do not write an HTML report")
    p_run.add_argument("--no-store", action="store_true", help="do not record this run in history")
    p_run.set_defaults(func=cmd_run)

    p_base = sub.add_parser("baseline", parents=[common], help="mark a run as the regression baseline")
    p_base.add_argument("run_id", nargs="?", help="existing run id to mark as baseline")
    p_base.add_argument("--latest", action="store_true", help="mark the latest stored run as baseline")
    p_base.set_defaults(func=cmd_baseline)

    p_cmp = sub.add_parser("compare", parents=[common], help="compare a run against the baseline")
    p_cmp.add_argument("--run", action="store_true", help="run the suite now, then compare")
    p_cmp.add_argument("--current", help="run id to use as current (default: latest)")
    p_cmp.add_argument("--baseline", help="run id to use as baseline (default: stored baseline)")
    p_cmp.add_argument("--report", help="write an HTML comparison report to this path")
    p_cmp.set_defaults(func=cmd_compare)

    p_rep = sub.add_parser("report", parents=[common], help="render an HTML report from history")
    p_rep.add_argument("run_id", nargs="?", help="run id to report (default: latest)")
    p_rep.add_argument("--compare", action="store_true", help="render a comparison report")
    p_rep.add_argument("--baseline", help="baseline run id for --compare")
    p_rep.add_argument("--current", help="current run id for --compare")
    p_rep.add_argument("--output", help="output path (default: config report.output)")
    p_rep.set_defaults(func=cmd_report)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (
        ConfigError,
        SuiteError,
        AdapterError,
        FileNotFoundError,
        KeyError,
        OSError,
        sqlite3.Error,
    ) as exc:
        _print_error(str(exc), _recovery_for(exc, args))
        return EXIT_USAGE
    except Exception as exc:  # noqa: BLE001 - never expose a raw CLI traceback
        _print_error(
            f"the command stopped unexpectedly ({type(exc).__name__})",
            "run `python -m pytest -q`; if it passes, check the configured file paths "
            "and permissions, then retry the original command",
        )
        return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
