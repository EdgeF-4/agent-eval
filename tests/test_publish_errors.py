"""Public release preflight failures must name a next action."""

import os
import stat
import subprocess


def _executable(path, content):
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def test_preflight_wraps_test_runner_failure(tmp_path):
    fake_git = tmp_path / "git"
    fake_python = tmp_path / "python"
    _executable(
        fake_git,
        """#!/usr/bin/env sh
case "$1 $2" in
  "branch --show-current") printf '%s\\n' 'agent/review' ;;
  "status --porcelain") ;;
  "diff --check") ;;
  *) exit 99 ;;
esac
""",
    )
    _executable(fake_python, "#!/usr/bin/env sh\nprintf 'raw pytest failure\\n' >&2\nexit 9\n")
    root = os.path.dirname(os.path.dirname(__file__))
    result = subprocess.run(
        ["bash", "scripts/publish.sh"],
        cwd=root,
        env={**os.environ, "PUBLISH_GIT": str(fake_git), "PUBLISH_PYTHON": str(fake_python)},
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )

    assert result.returncode == 1
    assert "full test suite failed" in result.stderr
    assert "Next: run python3 -m pytest -q directly" in result.stderr
    assert "raw pytest failure" not in result.stderr


def test_preflight_refuses_former_remote_mode():
    root = os.path.dirname(os.path.dirname(__file__))
    result = subprocess.run(
        ["bash", "scripts/publish.sh", "--confirm"],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )

    assert result.returncode == 1
    assert "remote publication is deliberately disabled" in result.stderr
    assert "Next:" in result.stderr
