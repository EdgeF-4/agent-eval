"""Executable proof that the complete release gate stays offline."""

import socket

from agent_eval.cli import main


def test_init_run_baseline_and_compare_do_not_open_a_socket(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def reject_socket(*args, **kwargs):
        raise AssertionError("network access attempted; remove it and retry")

    monkeypatch.setattr(socket, "socket", reject_socket)

    assert main(["init"]) == 0
    assert main(["run"]) == 0
    assert main(["baseline"]) == 0
    assert main(["compare", "--run"]) == 0
