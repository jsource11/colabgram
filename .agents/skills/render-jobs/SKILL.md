---
name: render-jobs
description: "Trigger: render tests, pytest -m render, real renders, render checks, probar renders, saturar RAM, memoria. Run colabgram render tests one at a time as a background job gated by current free RAM."
metadata:
  version: "1.0"
---

## Activation Contract

Use for any real Manim render in this repo: `render`-marked tests, example videos, or render checks
after a change. Renders peak at ~2.7 GB each; a full `pytest -m render` in one process, or
several renders at once, OOM-killed the user's shell before.

## Hard Rules

- Never run `pytest -m render` (or several renders) in one process or in parallel.
- Never launch a render without checking free RAM first; the runner does it per test.
- Run renders only through `scripts/render_jobs.py`, launched with `bash_background`
  (one job at a time; wait for its exit notice, never poll, never start a second render job).
- Never lower `--floor-mb` or `--min-start-mb` to force a run through; on exit 3 report it.
- Fast tests stay inline: `.venv/bin/pytest -q -m "not render"`.

## Decision Gates

| Need | Command (via `bash_background`) |
| --- | --- |
| All render tests | `.venv/bin/python scripts/render_jobs.py` |
| One file / name filter | `.venv/bin/python scripts/render_jobs.py tests/test_style.py -k aurora` |
| Run every test despite failures | add `--keep-going` |
| One example video | `free -m` first; need >= 4000 MB available, then one `colabgram render ... -q draft` job |

## Execution Steps

1. `free -m`; if `available` < 4000 MB tell the user what is using RAM and ask before continuing.
2. Launch one `bash_background` job with the runner command; keep its job id.
3. On the exit notice read the log: per-test lines `[n/N] PASS|FAIL|ABORTED id time free= lowest=`
   and the `summary:` line.
4. Exit codes: 0 all passed; 1 a test failed (fix, then rerun only that id); 2 bad arguments or nothing collected;
   3 stopped for low RAM (report free RAM and the next test; do not retry blindly).

## Output Contract

Report the summary line, each FAIL/ABORTED id with its cause, and the lowest free RAM seen.

## References

- `scripts/render_jobs.py --help` — thresholds: `--min-start-mb` 4000, `--floor-mb` 1200, `--wait` 300 s.
- `docs/style.md` — "Rendering without saturating RAM".
