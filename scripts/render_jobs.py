#!/usr/bin/env python3
"""Run render tests one pytest process at a time, gated by the RAM available right now.

Before each test: wait (up to --wait seconds) until MemAvailable >= --min-start-mb, else stop.
While a test runs: if MemAvailable drops below --floor-mb, kill it and stop, so the desktop
and the agent shell are never OOM-killed. Linux only (/proc/meminfo).

    python scripts/render_jobs.py                      # every `render` test
    python scripts/render_jobs.py tests/test_style.py  # only that file
    python scripts/render_jobs.py -k aurora            # filter by name

Exit codes: 0 all passed, 1 some test failed, 2 bad arguments or no test collected,
3 stopped for low RAM (ABORTED = a running test killed below the floor).
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLL_SECONDS = 2.0


def available_mb() -> int:
    with open("/proc/meminfo", encoding="ascii") as fh:
        for line in fh:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    raise RuntimeError("MemAvailable not found in /proc/meminfo")


def collect(marker: str, k: str | None, paths: list[str]) -> list[str]:
    cmd = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", marker, *paths]
    if k:
        cmd += ["-k", k]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if out.returncode not in (0, 5):  # 5 = nothing collected
        sys.stderr.write(out.stdout + out.stderr)
        sys.exit(2)
    return [line for line in out.stdout.splitlines() if "::" in line]


def wait_for_ram(min_mb: int, wait_s: float) -> int | None:
    deadline = time.monotonic() + wait_s
    while True:
        free = available_mb()
        if free >= min_mb:
            return free
        if time.monotonic() >= deadline:
            return None
        time.sleep(POLL_SECONDS)


def run_one(test_id: str, floor_mb: int) -> tuple[str, int]:
    """Run one test in its own process group; return (status, lowest MemAvailable seen)."""
    with tempfile.TemporaryFile(mode="w+") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", test_id],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, text=True, start_new_session=True,
        )
        lowest = available_mb()
        try:
            while True:
                try:
                    proc.wait(timeout=POLL_SECONDS)
                    break
                except subprocess.TimeoutExpired:
                    free = available_mb()
                    lowest = min(lowest, free)
                    if free < floor_mb:
                        return "ABORTED", lowest
        finally:  # killed for low RAM, Ctrl-C or job stop: never leave a render running
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        if proc.returncode != 0:
            log.seek(0)
            print(log.read()[-3000:], flush=True)
            return "FAIL", lowest
    return "PASS", lowest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="test files or node ids (default: tests/)")
    ap.add_argument("-m", dest="marker", default="render", help="pytest marker expression (default: render)")
    ap.add_argument("-k", dest="k", help="pytest -k name filter")
    ap.add_argument("--min-start-mb", type=int, default=4000, help="free RAM needed to launch a test")
    ap.add_argument("--floor-mb", type=int, default=1200, help="kill the running test below this free RAM")
    ap.add_argument("--wait", type=float, default=300, help="seconds to wait for RAM before stopping")
    ap.add_argument("--keep-going", action="store_true", help="continue after a failed test")
    args = ap.parse_args()
    if args.floor_mb >= args.min_start_mb:
        ap.error("--floor-mb must be below --min-start-mb")

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # run the cleanup in run_one
    ids = collect(args.marker, args.k, args.paths)
    if not ids:
        print("no tests collected; check the paths, -m and -k filters", flush=True)
        return 2
    print(f"{len(ids)} test(s), start >= {args.min_start_mb} MB free, kill < {args.floor_mb} MB free", flush=True)
    passed = failed = aborted = 0
    low_ram = False
    for n, test_id in enumerate(ids, 1):
        free = wait_for_ram(args.min_start_mb, args.wait)
        if free is None:
            print(f"stop: not enough free RAM ({available_mb()} MB < {args.min_start_mb} MB) "
                  f"after {args.wait:.0f}s; next test: {test_id}", flush=True)
            low_ram = True
            break
        start = time.monotonic()
        status, lowest = run_one(test_id, args.floor_mb)
        print(f"[{n}/{len(ids)}] {status} {test_id} {time.monotonic() - start:.0f}s "
              f"free={free}MB lowest={lowest}MB", flush=True)
        if status == "PASS":
            passed += 1
        elif status == "FAIL":
            failed += 1
            if not args.keep_going:
                break
        else:
            aborted += 1
            low_ram = True
            print(f"stop: free RAM fell below {args.floor_mb} MB; test killed", flush=True)
            break
    print(f"summary: {passed} passed, {failed} failed, {aborted} aborted, "
          f"{len(ids) - passed - failed - aborted} not run", flush=True)
    if low_ram:
        return 3
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
