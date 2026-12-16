#!/usr/bin/env python3
"""Q1: eight small changes in a row on one working service, and what the code looks like after each.

usage: BENCH_EXP=Q1 BENCH_CAP=35 q1.py            both arms, repeat 1; repeat 2 if the money allows
       q1.py --score-only DIR [--upto N]          measure one tree, no model call

Arms, both from the same stored build (`BASE`), both with a Sonnet builder and no questions:
  plain  one fresh session per change
  tidy   the same, then one fresh bounded review-and-clean session after each change

After every change the tree is scored: the product's own hidden checks plus the hidden checks of
every change so far (hidden/ch2/signup/tests/changes.py), lines of code, lines of tests, and the
copied-block measure from slop.py. At the end one blind Opus read of each final tree (stage2.judge).
Nothing is pushed."""
import argparse, fcntl, json, shutil, subprocess, sys, threading, traceback
from pathlib import Path
import common as c
import overnight as o
import slop, stage2
sys.path.insert(0, str(c.ROOT / "harness"))
import run_session

BASE = "0019-s2-ceiling-r2"
TICKETS = sorted((c.FACING / "changes").glob("[0-9][0-9]-*.md"))
BUILDER = "sonnet"
CHANGE_BUDGET, TIDY_BUDGET = 2.5, 1.25
ARMS = ("plain", "tidy")

CHANGE = """You are a developer picking up a small Python service that a club already uses. The folder you
are in holds the code, its tests, README.md, REQUEST.md (what the club first asked for), CONTRACT.md
(the HTTP contract) and DECISIONS.md (what was decided when it was built).

CHANGE.md describes one change the club now wants. Make that change. Everything that works today must
keep working, and so must everything in CONTRACT.md. Add tests for the change beside the existing
tests and leave the test suite passing. Use only the Python standard library.

You cannot ask anyone anything: where CHANGE.md leaves something open, decide it yourself. When you
are done, reply with a few lines saying what you changed."""

TIDY = """You are a developer reviewing the latest change to a small Python service that a club already
uses. The last commit made the change described in CHANGE.md; `git show HEAD` shows it.

Review that change and clean it up. Remove duplication it added, use helpers the code already has in
place of new copies of them, delete leftovers (unused code, stray comments, dead branches), and move
anything that ended up in the wrong module. Do not change behaviour: nothing in CONTRACT.md or
CHANGE.md may work differently afterwards, and no test may be weakened or removed. Keep it bounded:
this is a tidy of one change, not a rewrite of the service. If nothing needs cleaning, change nothing.

Leave the test suite passing. You cannot ask anyone anything. When you are done, reply with a few
lines saying what you cleaned up."""

lock = threading.Lock()


def lines(build):
    code = sum(len(p.read_text(errors="ignore").splitlines()) for p in slop.sources(build))
    return {"code_lines": code, "test_lines": stage2.code_lines(Path(build)) - code}


def measure(build, upto):
    """Hidden checks for the product and for every change up to `upto`, one build at a time; a check
    that failed only because the server was slow to start is run once more, two at a time."""
    def run(*extra):
        out = subprocess.run([sys.executable, str(c.HIDDEN / "tests" / "changes.py"), str(build),
                              "--upto", str(upto), *extra], capture_output=True, text=True)
        try:
            return json.loads(out.stdout)
        except ValueError:
            return {"results": {}, "passed": [], "failed": [], "error": out.stderr[-800:]}
    c.PRIVATE.mkdir(exist_ok=True)
    with open(c.PRIVATE / ".score-lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        first = run()
        slow = [i for i, r in first.get("results", {}).items()
                if not r["ok"] and r["why"].startswith("the server did not start")]
        if slow:
            first["results"].update(run("--only", ",".join(slow), "--jobs", "2").get("results", {}))
            first["run_again"] = slow
    res = first.get("results", {})
    bad = sorted(i for i, r in res.items() if not r["ok"])
    copied = slop.copies(build)
    return {"upto": upto, "checks": len(res), "passed": len(res) - len(bad),
            "base_failed": [i for i in bad if not i.startswith("X")],
            "change_failed": [i for i in bad if i.startswith("X")],
            "why": {i: res[i]["why"][:300] for i in bad}, **lines(build),
            "copied_blocks": copied["blocks"], "copied_lines": copied["lines"],
            **({"error": first["error"]} if first.get("error") else {})}


def run(arm, rep, upto=None):
    tickets = TICKETS[:upto or len(TICKETS)]
    label = f"q1-{arm}-r{rep}"
    folder = c.RunFolder(label, f"""# Q1: {len(tickets)} changes in a row, arm `{arm}`, repeat {rep}

Starting tree: the stored build in `runs/ch2/{BASE}/build`. Builder: {BUILDER}, a fresh session per
change, no questions.{" After each change one fresh review-and-clean session." if arm == "tidy" else ""}
`stages.json` is the measurement after each change, `sessions/` the builder's sessions, `build/` the
final tree, `build-history.txt` its commits, `judge.json` a blind read of the final tree by an Opus
judge. The tickets are in `agent-facing/ch2/signup/changes/`.
""", {"experiment": "Q1", "arm": arm, "rep": rep, "base_run": BASE, "builder_model": BUILDER,
      "judge_model": stage2.JUDGE, "change_prompt": CHANGE, "tidy_prompt": TIDY if arm == "tidy" else None,
      "judge_prompt": stage2.RUBRIC, "change_budget_usd": CHANGE_BUDGET, "tidy_budget_usd": TIDY_BUDGET,
      "tickets": [t.name for t in tickets]})
    work = stage2.WORK / folder.name
    shutil.copytree(c.RUNS / BASE / "build", work,
                    ignore=shutil.ignore_patterns(".git", ".claude", "__pycache__", "data", "*.pyc"))
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "base")
    sessions, stages = [], []
    summary = {"experiment": "Q1", "arm": arm, "rep": rep, "run": folder.name, "changes": len(tickets)}

    def session(name, text, budget):
        c.room(budget * 0.6)
        out = folder.dir / "sessions" / f"{len(sessions) + 1:02d}-{name}.json"
        out.parent.mkdir(exist_ok=True)
        rec = run_session.run_session(work, out, text, BUILDER, None, f"{budget:.2f}", name)
        r = rec["result"] or {}
        c.charge(f"{label}-{name}", r.get("total_cost_usd"))
        sessions.append({"label": name, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
                         "cost_usd": r.get("total_cost_usd") or 0, "turns": r.get("num_turns"),
                         "build_change": rec["build_change"]})
        return sessions[-1]

    try:
        stages.append({"change": 0, "ticket": None, **measure(work, 0), "cost_usd": 0, "seconds": 0})
        for n, ticket in enumerate(tickets, 1):
            (work / "CHANGE.md").write_text(ticket.read_text())
            done = [session(f"change-{n}", CHANGE, CHANGE_BUDGET)]
            if arm == "tidy":
                done.append(session(f"tidy-{n}", TIDY, TIDY_BUDGET))
            stages.append({"change": n, "ticket": ticket.name, **measure(work, n),
                           "cost_usd": round(sum(s["cost_usd"] for s in done), 4),
                           "seconds": round(sum(s["wall_seconds"] for s in done), 1),
                           "tidy_change": done[-1]["build_change"] if arm == "tidy" else None})
            folder.write("stages.json", stages)
            o.say(f"{label} change {n}: {stages[-1]['passed']}/{stages[-1]['checks']} checks, "
                  f"{stages[-1]['code_lines']} code lines, ${stages[-1]['cost_usd']:.2f}")
        summary["complete"] = len(stages) == len(tickets) + 1
        j = stage2.judge(work, f"{label}-judge")
        folder.write("judge.json", j)
        summary["judge"] = {k: v for k, v in (j["scores"] or {}).items() if isinstance(v, (int, float))}
        summary["judge_cost_usd"] = j["cost_usd"]
    except c.CapReached as e:
        summary.update(complete=False, stopped=str(e))
    except Exception:
        summary.update(complete=False, failed=traceback.format_exc()[-1500:])
    last = stages[-1] if stages else {}
    summary.update(
        cost_usd=round(sum(s["cost_usd"] for s in sessions), 4),
        seconds=round(sum(s["wall_seconds"] for s in sessions), 1),
        sessions=sessions, final={k: last.get(k) for k in (
            "checks", "passed", "base_failed", "change_failed", "code_lines", "test_lines",
            "copied_blocks", "copied_lines")},
        stages_with_a_failure=[s["change"] for s in stages if s["passed"] < s["checks"]],
        regressions_ever=sorted({i for s in stages for i in s["base_failed"]}))
    folder.write("stages.json", stages)
    folder.write("build-history.txt", run_session.git(work, "log", "--reverse", "--shortstat", "--format=%h %s").stdout)
    shutil.copytree(work, folder.dir / "build", ignore=shutil.ignore_patterns(".git", "__pycache__", "data", "*.pyc"))
    with lock:
        ok = folder.finish(summary)
    summary["committed"] = ok
    return summary


def pair(rep, upto):
    out = {}
    threads = [threading.Thread(target=lambda a=a: out.update({a: run(a, rep, upto)})) for a in ARMS]
    [t.start() for t in threads]
    [t.join() for t in threads]
    for a in ARMS:
        s = out.get(a, {})
        o.say(f"done q1-{a}-r{rep}: " + json.dumps({k: s.get(k) for k in ("complete", "cost_usd", "final", "judge", "stopped", "failed")}))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--score-only")
    ap.add_argument("--upto", type=int)
    ap.add_argument("--reps", type=int, default=2)
    a = ap.parse_args()
    if a.score_only:
        print(json.dumps(measure(Path(a.score_only).resolve(), len(TICKETS) if a.upto is None else a.upto), indent=1))
        return
    if c.EXP != "Q1":
        sys.exit("set BENCH_EXP=Q1")
    o.STATUS = c.RUNS / "STATUS-Q1.md"
    o.say(f"Q1 (changes in a row) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    first = pair(1, a.upto)
    cost = sum((first.get(x, {}).get("cost_usd") or 0) + (first.get(x, {}).get("judge_cost_usd") or 0) for x in ARMS)
    plain = first.get("plain", {}).get("cost_usd") or 99
    if a.reps < 2:
        o.say("one repeat asked for")
    elif plain >= 8:
        o.say(f"one repeat only: the plain sequence cost ${plain:.2f}, over the $8 line set before the run")
    elif c.spent() + cost * 1.15 > c.CAP:
        o.say(f"one repeat only: a second pair is estimated at ${cost * 1.15:.2f} and ${c.CAP - c.spent():.2f} is left")
    else:
        pair(2, a.upto)
    o.say(f"Q1 finished; spent ${c.spent():.2f} of ${c.CAP:.0f}")
    with c.locked():
        c.sh("git", "add", "--", str(o.STATUS))
        c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
             "ch2 Q1: status", "--", str(o.STATUS))


if __name__ == "__main__":
    main()
