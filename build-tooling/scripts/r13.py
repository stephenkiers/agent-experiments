#!/usr/bin/env python3
"""R13: use Opus only where it pays. Three new arms per ticket, at most MAX builders at once.

  r13.py <ticket-key>...

Arms (the opus and sonnet arms are reused from R12):
  sonnet-rerun  Sonnet builds the plan again (longer check timeout).
  opus-map      one read-only Opus call writes an impact map; appended to the plan; Sonnet builds.
  opus-review   from the R12 Sonnet branch tip, one read-only Opus review; Sonnet fixes what it lists.
Rows go to runs.jsonl with "experiment": "R13" and the arm id in "model".
"""
from __future__ import annotations

import datetime
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs.jsonl"
REPO = Path.home() / ("Repositories/claude-helpers/worktrees")
MAIN = REPO / "main"
COWBOY = REPO / "cowboy-model-flag/scripts/cowboy-coder.py"
PLANS = Path.home() / ".claude/plans"
MAX = 3
CHECK_TIMEOUT = 1800
READ_ONLY = "Read Grep Glob Bash(git diff:*) Bash(git log:*) Bash(git show:*) Bash(git status:*)"

MAP_PROMPT = """You are preparing a build. Another engineer will implement the plan below in this repository \
(the current checkout is the base commit). Do not write code and do not edit files.

Read the code the plan touches. Then write an impact map, in markdown, under these headings:
1. Files to change, and for each, what in it changes.
2. Callers and consumers elsewhere in the repo that must change too, or that read what this changes \
(name file and function).
3. Existing tests that exercise this code and could break, and how.
4. The three steps most likely to be got wrong, and the specific mistake to avoid in each.
Be concrete: file paths and function names, no general advice. Reply with the map only.

The plan:

"""

REVIEW_PROMPT = """The branch checked out here implements the plan below, starting from base commit {base}. \
Review `git diff {base}..HEAD` against the plan. Do not edit files.

List, in markdown:
1. Plan steps that are missing or only partly done (quote the step).
2. Defects: wrong behaviour, a caller or consumer not updated, an existing test that will now fail, \
an unguarded edge case. For each: file and function, what goes wrong, severity high/medium/low.
3. New tests that do not test the new behaviour.
Only list real problems you can point to in the code; say "none" for an empty section. Reply with the list only.

The plan:

"""

FIX_HEADER = """# Fix pass

This branch already implements the plan below. An independent review of the branch found the \
problems listed under "Review findings". Fix those problems only. Do not redo or restructure work \
that is already done. If a finding is wrong, leave the code and say why in your report.

## Review findings

{findings}

## Original plan

"""


def sh(*args: str, cwd: Path | None = None, timeout: int | None = None, stdin: str | None = None) -> str:
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout, input=stdin)
    if r.returncode:
        raise SystemExit(f"{args[:3]} failed ({r.returncode}): {(r.stderr or r.stdout)[-800:]}")
    return r.stdout


def opus_readonly(prompt: str, cwd: Path) -> str:
    out = sh("claude", "-p", "--model", "opus", "--allowedTools", READ_ONLY, cwd=cwd, timeout=3600, stdin=prompt)
    if len(out.strip()) < 200:
        raise SystemExit(f"Opus call returned too little: {out!r}")
    return out


def r12_row(ticket: str, model: str) -> dict:
    rows = [json.loads(x) for x in RUNS.read_text().splitlines() if x.strip()]
    return [r for r in rows if r["ticket"] == ticket and r["model"] == model and "experiment" not in r][-1]


def launch(ticket: str, arm: str, base: str, plan: Path, start_ref: str, extra: dict) -> dict:
    wt = REPO / f"xbed-{ticket}-{arm}"
    br = f"feat/flow3-xbed-{ticket}-{arm}"
    if not wt.exists():
        sh("git", "-C", str(MAIN), "worktree", "add", "-q", "-b", br, str(wt), start_ref)
    check = (f"PYTHONPATH={MAIN} python3 -m scripts.workflow.cli checks validate --mode minimum "
             f"--worktree {wt} --main-worktree {MAIN}")
    prep = json.loads(sh("python3", str(COWBOY), "prepare", "--worktree", str(wt), "--main-worktree", str(MAIN),
                         "--branch", br, "--plan", str(plan), "--check-cmd", check,
                         "--check-timeout", str(CHECK_TIMEOUT)).strip().splitlines()[-1])
    run_dir = prep["run_dir"]
    sh("python3", str(COWBOY), "preflight", "--run-dir", run_dir)
    sh("python3", str(COWBOY), "launch", "--run-dir", run_dir, "--name", f"cowboy-xbed-{ticket}-{arm}",
       "--model", "sonnet")
    row = {"experiment": "R13", "ticket": ticket, "model": arm, "builder": "sonnet", "base": base,
           "worktree": str(wt), "branch": br, "run_dir": run_dir, "plan": str(plan),
           "started": datetime.datetime.now(datetime.timezone.utc).isoformat(), **extra}
    with RUNS.open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(f"launched {ticket} {arm}", flush=True)
    return row


def prepare_arm(ticket: str, arm: str) -> tuple[Path, str, dict]:
    """Return (plan path, start ref, extra row fields) for one arm; runs the Opus call if the arm has one."""
    plan = PLANS / f"xbed-{ticket}.md"
    sonnet = r12_row(ticket, "sonnet")
    base = sonnet["base"]
    text = plan.read_text()
    if arm == "sonnet-rerun":
        return plan, base, {}
    out = PLANS / f"xbed-{ticket}-{arm}.md"
    if arm == "opus-map":
        tmp = REPO / f"xbed-{ticket}-{arm}"
        if not tmp.exists():
            sh("git", "-C", str(MAIN), "worktree", "add", "-q", "-b", f"feat/flow3-xbed-{ticket}-{arm}", str(tmp), base)
        if not out.exists():
            m = opus_readonly(MAP_PROMPT + text, tmp)
            out.write_text(text + "\n\n## Impact map (written before the build; check it against the code)\n\n" + m)
        return out, base, {}
    if arm == "opus-review":
        tip = sh("git", "-C", str(MAIN), "rev-parse", sonnet["branch"]).strip()
        tmp = REPO / f"xbed-{ticket}-{arm}"
        if not tmp.exists():
            sh("git", "-C", str(MAIN), "worktree", "add", "-q", "-b", f"feat/flow3-xbed-{ticket}-{arm}", str(tmp), tip)
        if not out.exists():
            findings = opus_readonly(REVIEW_PROMPT.format(base=base) + text, tmp)
            out.write_text(FIX_HEADER.format(findings=findings) + text)
        return out, tip, {"parent_worktree": sonnet["worktree"], "start": tip}
    raise SystemExit(f"unknown arm {arm}")


def running(rows: list[dict]) -> int:
    panes = set(subprocess.run(["tmux", "list-panes", "-a", "-F", "#{pane_id}"],
                               capture_output=True, text=True).stdout.split())
    n = 0
    for r in rows:
        rd = Path(r["run_dir"])
        rep = rd / "out/report.md"
        pane = json.loads((rd / "launch.json").read_text())["pane_id"]
        if not (rep.exists() and rep.stat().st_size) and pane in panes:
            n += 1
    return n


def main(tickets: list[str]) -> None:
    jobs = [(t, a) for t in tickets for a in ("opus-review", "opus-map", "sonnet-rerun")]
    launched: list[dict] = []
    for t, a in jobs:
        plan, start, extra = prepare_arm(t, a)
        while running(launched) >= MAX:
            time.sleep(60)
        base = r12_row(t, "sonnet")["base"]
        launched.append(launch(t, a, base, plan, start, extra))
    while running(launched):
        time.sleep(60)
    print("all R13 builders finished", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
