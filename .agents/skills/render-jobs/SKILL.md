---
name: render-jobs
description: "Trigger: render tests, pytest -m render, real renders, render checks, probar renders, saturar RAM, memoria. Run colabgram render tests one at a time as a background job gated by current free RAM."
metadata:
  version: "1.1"
---

## Activation Contract

Use for any real Manim render in this repo: `render`-marked tests, example videos, or render checks
after a change. Renders peak at ~2.7 GB each; a full `pytest -m render` in one process, or
several renders at once, OOM-killed the user's shell before.

Root cause of the later crashes (journal: `gentle-shell-*.service ... killed by the OOM killer`):
the agent shell runs in a systemd service capped at 3 GiB with no swap (`memory.max` of its cgroup).
A render launched from the shell (parent or worker) shares that cap with Pi itself, so it was
killed together with the shell even when the system had GBs free. The runner now runs every test
in its own `systemd-run --user --scope` capped at `--max-mb`, outside the shell's cgroup.

## Hard Rules

- Never run `pytest -m render` (or several renders) in one process or in parallel.
- Never launch a render without checking free RAM first; the runner does it per test.
- Run renders only through `scripts/render_jobs.py`, launched with `bash_background`
  (one job at a time; wait for its exit notice, never poll, never start a second render job).
- Never lower `--floor-mb` or `--min-start-mb`, or raise `--max-mb`, to force a run through;
  on exit 3 report it.
- Never run a render command directly (`pytest` on a render test, `colabgram render`, a script
  calling `Video.render`) from the shell: it would share the shell's 3 GiB cgroup. Every render
  goes through the runner, or through the `systemd-run` scope shown below for one example video.
- Workers and subagents never launch renders; they run `-m "not render"` and hand render checks
  to the parent, which runs them one job at a time.
- Fast tests stay inline: `.venv/bin/pytest -q -m "not render"`.

## Decision Gates

| Need | Command (via `bash_background`) |
| --- | --- |
| All render tests | `.venv/bin/python scripts/render_jobs.py` |
| One file / name filter | `.venv/bin/python scripts/render_jobs.py tests/test_style.py -k aurora` |
| Run every test despite failures | add `--keep-going` |
| One example video | `free -m` first (>= 4000 MB available), then one job: `XDG_RUNTIME_DIR=/run/user/$(id -u) systemd-run --user --scope --quiet --collect -p MemoryMax=4000M -p MemorySwapMax=0 -- .venv/bin/colabgram render ... -q draft` |

## Execution Steps

1. `free -m`; if `available` < 4000 MB tell the user what is using RAM and ask before continuing.
2. Launch one `bash_background` job with the runner command; keep its job id.
3. On the exit notice read the log: per-test lines `[n/N] PASS|FAIL|ABORTED id time free= lowest=`
   and the `summary:` line (`OOM` = the test or a child such as ffmpeg exceeded `--max-mb`; killed alone).
4. Exit codes: 0 all passed; 1 a test failed (fix, then rerun only that id); 2 bad arguments, nothing
   collected or no systemd scope (report it; never run renders unisolated as a workaround);
   3 stopped for low RAM or OOM (report free RAM and the next test; do not retry blindly).

## Output Contract

Report the summary line, each FAIL/ABORTED id with its cause, and the lowest free RAM seen.

## References

- `scripts/render_jobs.py --help` — thresholds: `--min-start-mb` 4000, `--floor-mb` 1200, `--max-mb` 4000 per test scope, `--wait` 300 s.
- `docs/style.md` — "Rendering without saturating RAM".
