---
name: render-jobs
description: "Trigger: render tests, pytest -m render, real renders, render checks, probar renders, video frame analysis, ffmpeg decode, numpy over frames, visual review of renders, adversarial probes, YAML/JSON bombs, fuzzing, huge inputs, untrusted-input verification, saturar RAM, memoria, OOM. Run colabgram renders, heavy media processing and resource-abuse probes outside the agent shell's 3 GiB cgroup, one at a time, gated by free RAM."
metadata:
  version: "1.3"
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

Second crash (2026-12-12 23:50, no render running): during visual review a verify subagent ran
`/tmp/sw.py` inside the shell. It decoded a whole video with `ffmpeg -f rawvideo` into one numpy
array and called `.astype(int)` (int64, 8x): ~1.2 MB per 854x480 frame becomes ~10 MB, so a
60 s video at 15 fps needs ~9 GB. It shared the shell's 3 GiB with Pi, the parent session and a
second subagent, and the whole shell was OOM-killed 9 s later. Renders were isolated; ad-hoc
media analysis was not. Any memory-heavy command needs the same isolation, not only renders.

Third crash (2026-12-24 21:52:42, no render, no media): a background verify subagent checking
that `colabgram generate` rejects untrusted model output wrote a "billion laughs" YAML probe
(nested anchors `x0: &x0 [lol,...]`, `x1: [*x0,*x0,...]`) and ran it bare in the shell at 21:52:29.
Alias expansion grew exponentially and the shell hit its 3 GiB cap 13 s later, killing Pi, the
parent session and every subagent. Probes whose purpose is to make code consume resources
(YAML/JSON/XML bombs, zip bombs, deep nesting, huge or repeated inputs, fuzz loops, regex
backtracking) are memory-heavy by design and need the same isolation.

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
- Heavy media processing (decoding video to raw frames, numpy/PIL over many frames, ffmpeg
  filters over a whole video, batch image work) never runs bare in the shell. Run it in a scope:
  `XDG_RUNTIME_DIR=/run/user/$(id -u) systemd-run --user --scope --quiet --collect -p MemoryMax=2000M -p MemorySwapMax=0 -- <cmd>`.
  If it is killed there, only that command dies.
- Process video frame by frame (read `W*H*3` bytes per frame from an ffmpeg pipe), never load a whole
  video into one array and never widen pixels to `int`/`float64`; use `uint8` or `int16` per frame.
  Prefer extracting a few frames (`ffmpeg -ss T -frames:v 1`) or a tile sheet over full decodes.
- Resource-abuse probes (YAML/JSON/XML bombs, alias/anchor expansion, zip bombs, deep nesting,
  multi-MB inputs, fuzz loops, catastrophic regex) never run bare in the shell, not even "small"
  ones: run them in a tighter scope with a time limit, so a probe that works only kills itself:
  `XDG_RUNTIME_DIR=/run/user/$(id -u) systemd-run --user --scope --quiet --collect -p MemoryMax=500M -p MemorySwapMax=0 -- timeout 30 <cmd>`.
  An OOM kill (exit 137) or timeout (exit 124) there is the finding ("input X exhausts memory"),
  not a reason to raise the limit or rerun bare.
- Every subagent handoff that touches renders, media or untrusted-input verification (render fixes,
  visual review, frame checks, security/robustness verify of parsers, loaders or model output)
  quotes these rules verbatim: subagents do not load this skill and share the shell's 3 GiB.
- At most one subagent at a time does media work; the other parallel ones stay on code and
  `-m "not render"` tests.

## Decision Gates

| Need | Command (via `bash_background`) |
| --- | --- |
| All render tests | `.venv/bin/python scripts/render_jobs.py` |
| One file / name filter | `.venv/bin/python scripts/render_jobs.py tests/test_style.py -k aurora` |
| Run every test despite failures | add `--keep-going` |
| Ad-hoc frame / video analysis | `free -m` first, then the 2000M `systemd-run --scope` wrapper above around the command |
| Resource-abuse / robustness probe | the 500M `systemd-run --scope ... -- timeout 30` wrapper above; exit 137 or 124 = finding |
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
