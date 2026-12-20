#!/usr/bin/env python3
"""BIG1P (queue/tests/070-BIG1P.md): build and prove BIG1's instrument. Every model call goes through
here, so the ledger holds each session's whole limit and refuses to pass the cap.

usage: big1p.py tests                 Sonnet writes good's tests
       big1p.py tickets               Opus writes the 30 tickets
       big1p.py <part> ...            see main()

Run with BENCH_EXP=BIG1P BENCH_CAP=90 BENCH_LEDGER=<repo>/private/ch2-spend.jsonl."""
import argparse, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "ch2"))
sys.path.insert(0, str(HERE))
import common as c  # noqa: E402
import run_session  # noqa: E402

# A session must not be told where the ledger is: common has read these, so drop them.
for _k in ("BENCH_EXP", "BENCH_CAP", "BENCH_LEDGER"):
    os.environ.pop(_k, None)

run_session.TIMEOUT = 60 * 60
PROMPTS = HERE / "big1p_prompts"
FACING = c.ROOT / "agent-facing" / "ch2" / "big1"
HIDDEN = c.ROOT / "hidden" / "ch2" / "big1"
GOOD = FACING / "good"
CONTRACTS = {"CONTRACT-signup.md": c.ROOT / "agent-facing/ch2/signup/CONTRACT.md",
             "CONTRACT-rooms-meals-costs.md": c.ROOT / "agent-facing/ch2/domains/all3/CONTRACT.md"}
Q1_TICKETS = c.ROOT / "agent-facing/ch2/signup/changes"
WORKROOT = Path(os.environ.get("BENCH_WORK") or Path.home() / "planning-bench-work")
SKIP = shutil.ignore_patterns(".git", ".claude", "__pycache__", "*.pyc", "data")


def copy(src, dst):
    if Path(src).is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=SKIP)
    else:
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)


class Part:
    """One run folder, and the work folders and sessions under it."""

    def __init__(self, part, about, manifest):
        self.folder = c.RunFolder(f"big1p-{part}", f"# BIG1P: {part}\n\n{about}\n\nSpec: "
                                  f"`queue/tests/070-BIG1P.md`. Harness: `harness/big1p.py`.\n",
                                  {"experiment": "BIG1P", "part": part, "cap_usd": c.CAP, **manifest})
        self.log = c.StepLog(self.folder.dir)
        self.rows, self.n = [], 0

    def work(self, suffix=""):
        work = WORKROOT / f"job-{self.folder.name[:4]}{suffix}"  # the name tells the session nothing
        work.mkdir(parents=True)
        return work

    def session(self, work, label, prompt, model, budget, window=None, resume=None):
        """Hold the session's whole limit, run it, settle what it cost."""
        self.n += 1
        if not (work / ".git").exists():
            run_session.git(work, "init", "-q", "-b", "main")
            run_session.git(work, "add", "-A")
            run_session.git(work, "commit", "-qm", "base")
        hold = c.reserve(f"big1p-{label}", budget)
        (self.folder.dir / "sessions").mkdir(exist_ok=True)
        try:
            with self.log.step(label, model=model) as box:
                rec = run_session.run_session(work, self.folder.dir / "sessions" / f"{self.n:02d}-{label}.json",
                                              prompt, model, resume, f"{budget:.2f}", label, window)
                box["cost_usd"] = (rec["result"] or {}).get("total_cost_usd")
        except BaseException:
            hold.settle(None)
            raise
        r = rec["result"] or {}
        cost = hold.settle(r.get("total_cost_usd"))
        t = rec["environment"].get("transcript") or {}
        row = {"label": label, "model": model, "cost_usd": cost, "budget_usd": budget, "turns": r.get("num_turns"),
               "wall_seconds": rec["wall_seconds"], "exit_code": rec["exit_code"], "subtype": r.get("subtype"),
               "session_id": r.get("session_id"), "peak_context_tokens": t.get("peak_context_tokens"),
               "compaction_count": t.get("compaction_count"), "models": t.get("models"),
               "advisor_calls": t.get("advisor_calls"), "build_change": rec["build_change"],
               **({"missing_cost": True} if hold.missing else {})}
        self.rows.append(row)
        print(json.dumps(row), flush=True)
        return rec

    def finish(self, extra=None):
        summary = {"sessions": self.rows, "cost_usd": round(sum(r["cost_usd"] for r in self.rows), 4), **(extra or {})}
        committed = self.folder.finish(summary)
        print(f"run folder runs/ch2/{self.folder.name}; committed: {committed}; BIG1P spent or held "
              f"${c.spent():.4f}", flush=True)
        return 0 if committed else 1


def prompt_file(name):
    return (PROMPTS / name).read_text()


def tests_part(budget):
    p = Part("good-tests", "Sonnet writes the good tree's own tests.", {"budget_usd": budget})
    work = p.work()
    copy(GOOD, work)
    p.session(work, "good-tests", prompt_file("tests.md"), "sonnet", budget)
    changed = run_session.git(work, "diff", "--name-only", "HEAD~1", "HEAD").stdout.split()
    outside = [f for f in changed if not f.startswith("tests/") and "__pycache__" not in f]
    copy(work / "tests", p.folder.dir / "tests")
    return p.finish({"files_changed_outside_tests": outside, "work": work.name})


def tickets_part(budget):
    p = Part("tickets", "Opus writes the 30 change tickets.", {"budget_usd": budget, "prompt": prompt_file("tickets.md")})
    work = p.work()
    copy(GOOD, work / "service")
    for name, src in CONTRACTS.items():
        copy(src, work / name)
    for t in sorted(Q1_TICKETS.glob("*.md")):
        copy(t, work / "earlier-tickets" / t.name)
    p.session(work, "tickets", prompt_file("tickets.md"), "opus", budget)
    if (work / "tickets").is_dir():
        copy(work / "tickets", p.folder.dir / "tickets")
    if (work / "AUTHOR-NOTES.md").exists():
        copy(work / "AUTHOR-NOTES.md", p.folder.dir / "AUTHOR-NOTES.md")
    return p.finish({"tickets": sorted(t.name for t in (work / "tickets").glob("*.md")), "work": work.name})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("part")
    ap.add_argument("--budget", type=float)
    a = ap.parse_args()
    if c.EXP != "BIG1P" and not c.STUB:
        ap.error("set BENCH_EXP=BIG1P, BENCH_CAP=90 and BENCH_LEDGER")
    try:
        if a.part == "tests":
            return tests_part(a.budget or 2.5)
        if a.part == "tickets":
            return tickets_part(a.budget or 6)
        ap.error("unknown part")
    except c.CapReached as e:
        print(f"stopped at the cap: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
