"""scripts/render_jobs.py: render tests one process at a time behind a RAM guard (L2, L5)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/render_jobs.py"
FAST_ID = "tests/test_safe_math_guard.py"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=ROOT, capture_output=True, text=True, timeout=120
    )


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


def test_floor_above_start_is_rejected():
    result = run("--min-start-mb", "100", "--floor-mb", "200")
    assert result.returncode == 2
    assert "--floor-mb must be below --min-start-mb" in result.stderr
