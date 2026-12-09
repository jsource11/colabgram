"""scripts/render_jobs.py: render tests one process at a time behind a RAM guard (L2, L5)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/render_jobs.py"
FAST_ID = "tests/test_safe_math_guard.py"


def run(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=ROOT, capture_output=True, text=True, timeout=120, env=env
    )


@pytest.fixture
def repo_tmp():
    """The runner resolves test ids against the repo root, so generated tests live inside it."""
    path = Path(tempfile.mkdtemp(prefix=".tmp_render_jobs_", dir=ROOT / "tests"))
    yield path
    shutil.rmtree(path)


def write_test(directory: Path, body: str) -> str:
    path = directory / "test_isolated.py"
    path.write_text(body, encoding="utf-8")
    return str(path.relative_to(ROOT))


CGROUP_LIMIT = """
from pathlib import Path

def test_limit():
    rel = Path("/proc/self/cgroup").read_text().strip().split(":", 2)[2]
    assert Path("/sys/fs/cgroup" + rel, "memory.max").read_text().strip() == str(300 * 1024 * 1024)
    assert Path("/sys/fs/cgroup" + rel, "memory.swap.max").read_text().strip() == "0"
    assert rel.endswith(".scope")
"""

HOG = """
def test_hog():
    data = bytearray(800 * 1024 * 1024)
    assert data
"""


def test_refuses_to_launch_when_ram_never_frees():
    result = run("--min-start-mb", "999999999", "--wait", "0", "-m", "not render", "-k", "deep_expressions", FAST_ID)
    assert result.returncode == 3
    assert "not enough free RAM" in result.stdout
    assert "PASS" not in result.stdout
    assert "summary: 0 passed, 0 failed, 0 aborted, 3 not run" in result.stdout


def test_no_collected_test_is_an_error_not_a_pass():
    result = run("-m", "not render", "-k", "no_such_test_name", FAST_ID)
    assert result.returncode == 2
    assert "no tests collected" in result.stdout
    assert "summary" not in result.stdout


def test_runs_each_test_in_its_own_process_and_reports_summary():
    result = run("--min-start-mb", "2", "--floor-mb", "1", "-m", "not render", "-k", "deep_expressions", FAST_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = [line for line in result.stdout.splitlines() if line.startswith("[")]
    assert len(lines) >= 2 and all("PASS" in line and "free=" in line for line in lines)
    assert f"summary: {len(lines)} passed, 0 failed, 0 aborted" in result.stdout


def test_each_test_runs_in_its_own_capped_scope(repo_tmp):
    result = run("--min-start-mb", "2", "--floor-mb", "1", "--max-mb", "300", "-m", "not render",
                 write_test(repo_tmp, CGROUP_LIMIT))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[1/1] PASS" in result.stdout
    assert "summary: 1 passed, 0 failed, 0 aborted, 0 not run" in result.stdout


def test_test_over_its_cap_is_killed_alone_and_stops_the_run(repo_tmp):
    result = run("--min-start-mb", "2", "--floor-mb", "1", "--max-mb", "300", "-m", "not render",
                 write_test(repo_tmp, HOG))
    assert result.returncode == 3, result.stdout + result.stderr
    assert "[1/1] OOM" in result.stdout
    assert "stop: test exceeded --max-mb 300 MB; killed in its own scope" in result.stdout
    assert "summary: 0 passed, 0 failed, 1 aborted, 0 not run" in result.stdout


CHILD_HOG = """
import subprocess, sys

def test_child_hog():
    assert subprocess.run([sys.executable, "-c", "b = bytearray(800 * 1024 * 1024)"]).returncode == 0
"""


def test_child_process_over_the_cap_is_reported_as_oom(repo_tmp):
    result = run("--min-start-mb", "2", "--floor-mb", "1", "--max-mb", "300", "-m", "not render",
                 write_test(repo_tmp, CHILD_HOG))
    assert result.returncode == 3, result.stdout + result.stderr
    assert "[1/1] OOM" in result.stdout
    assert "summary: 0 passed, 0 failed, 1 aborted, 0 not run" in result.stdout


def test_non_positive_cap_is_rejected():
    result = run("--max-mb", "0")
    assert result.returncode == 2
    assert "--max-mb must be positive" in result.stderr


def test_refuses_to_run_without_an_isolated_scope():
    env = {"PATH": "/nonexistent", "HOME": str(Path.home())}
    result = run("-m", "not render", "-k", "deep_expressions", FAST_ID, env=env)
    assert result.returncode == 2
    assert result.stdout.startswith("cannot isolate tests in a systemd scope")
    assert "summary" not in result.stdout


def test_floor_above_start_is_rejected():
    result = run("--min-start-mb", "100", "--floor-mb", "200")
    assert result.returncode == 2
    assert "--floor-mb must be below --min-start-mb" in result.stderr
