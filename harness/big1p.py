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


def chain_part(part, about, budget, per_session, first=1, window=None, base=None):
    """One fresh Sonnet session per ticket on one tree, in order. Used for the reference and, apart,
    for the trial build. The tree after each ticket is kept in the run folder under trees/."""
    tickets = sorted((FACING / "tickets").glob("*.md"))
    p = Part(part, about, {"budget_usd": budget, "per_session_usd": per_session, "compact_window": window,
                           "prompt": prompt_file("change.md"), "first": first, "base": str(base.relative_to(c.ROOT)) if base else "good"})
    work = p.work()
    copy(base or GOOD, work)
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "base")
    done = []
    for t in tickets[first - 1:]:
        n = int(t.name[:2])
        if sum(r["cost_usd"] for r in p.rows) + per_session > budget:
            break
        copy(t, work / "CHANGE.md")
        p.session(work, f"t{n:02d}", prompt_file("change.md"), "sonnet", per_session, window)
        (work / "CHANGE.md").unlink()
        run_session.git(work, "add", "-A")
        run_session.git(work, "commit", "-qm", f"after {n:02d}")
        copy(work, p.folder.dir / "trees" / f"{n:02d}")
        done.append(n)
    return p.finish({"tickets_done": done, "work": work.name})


def kit(work):
    """The check registry and helpers, laid out as under hidden/ch2/."""
    for name in ("lib.py", "checks.py", "old-export.json"):
        copy(HIDDEN / name, work / "kit/big1" / name)
    (work / "kit/big1/checks").mkdir(parents=True, exist_ok=True)
    for name in ("club.py", "changes.py", "old-export.json"):
        copy(c.ROOT / "hidden/ch2/signup/tests" / name, work / "kit/signup/tests" / name)


def author_inputs(work, tree):
    copy(tree, work / "service")
    for name, src in CONTRACTS.items():
        copy(src, work / name)
    copy(FACING / "tickets", work / "tickets")
    copy(HIDDEN / "AUTHOR-NOTES.md", work / "AUTHOR-NOTES.md")


def checks_part(first, last, budget):
    name = f"t{first:02d}_{last:02d}.py"
    prompt = prompt_file("checks.md").format(first=first, last=last,
                                             only=",".join(f"T{n:02d}" for n in range(first, last + 1)))
    p = Part(f"checks-{first:02d}", f"Opus writes the checks for tickets {first} to {last}.",
             {"budget_usd": budget, "prompt": prompt})
    work = p.work()
    author_inputs(work, GOOD)
    kit(work)
    p.session(work, f"checks-{first:02d}", prompt, "opus", budget)
    out = work / "kit/big1/checks" / name
    if out.exists():
        copy(out, p.folder.dir / name)
        copy(out, HIDDEN / "checks" / name)
    return p.finish({"written": out.exists(), "work": work.name})


def proof_part(part, about, budget, prompt, tree, out, model="opus"):
    """Opus writes seeded faults or equivalent rewrites against the reference tree."""
    p = Part(part, about, {"budget_usd": budget, "prompt": prompt, "base": str(tree.relative_to(c.ROOT))})
    work = p.work()
    author_inputs(work, tree)
    kit(work)
    copy(HIDDEN / "checks", work / "kit/big1/checks")
    copy(HERE / "big1p_prove.py", work / "kit/big1/prove.py")
    (work / "kit/big1" / out).mkdir()
    p.session(work, part, prompt, model, budget)
    for f in sorted((work / "kit/big1" / out).glob("*.json")):
        copy(f, p.folder.dir / out / f.name)
        copy(f, HIDDEN / out / f.name)
    for f in sorted((work / "kit/big1").glob("*.md")):
        copy(f, p.folder.dir / f.name)
    return p.finish({"written": len(list((work / "kit/big1" / out).glob("*.json"))), "work": work.name})


def bad_part(budget, base=None):
    """Opus degrades a copy of good (or, on a second pass, of the first bad tree)."""
    extra = (HERE / "big1p_prompts/bad-again.md")
    prompt = prompt_file("bad.md") if base is None else extra.read_text()
    part = "bad" if base is None else "bad-again"
    p = Part(part, "Opus writes the bad tree.", {"budget_usd": budget, "prompt": prompt, "base": str(base.relative_to(c.ROOT)) if base else "good"})
    work = p.work()
    copy(base or GOOD, work / "service")
    for name, src in CONTRACTS.items():
        copy(src, work / name)
    p.session(work, part, prompt, "opus", budget)
    copy(work / "service", p.folder.dir / "tree")
    for f in work.glob("*.md"):
        if f.name not in CONTRACTS:
            copy(f, p.folder.dir / f.name)
    shutil.rmtree(FACING / "bad", ignore_errors=True)
    copy(work / "service", FACING / "bad")
    return p.finish({"work": work.name})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("part")
    ap.add_argument("--budget", type=float)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--base")
    a = ap.parse_args()
    if c.EXP != "BIG1P" and not c.STUB:
        ap.error("set BENCH_EXP=BIG1P, BENCH_CAP=90 and BENCH_LEDGER")
    try:
        if a.part == "tests":
            return tests_part(a.budget or 2.5)
        if a.part == "tickets":
            return tickets_part(a.budget or 6)
        if a.part in ("reference", "trial"):
            about = {"reference": "The reference build: one fresh Sonnet session per ticket on the good tree.",
                     "trial": "The trial build (good/fine, window 180000). Not a BIG1 result, not counted."}[a.part]
            return chain_part(a.part, about, a.budget or 12, 1.2, a.first,
                              180000, Path(a.base).resolve() if a.base else None)
        if a.part == "checks":
            return checks_part(a.first, a.first + 4, a.budget or 4)
        if a.part == "faults":
            last = a.first + 9
            return proof_part(f"faults-{a.first:02d}", f"Opus seeds one fault per check, tickets {a.first} to {last}.",
                              a.budget or 3, prompt_file("faults.md").format(first=a.first, last=last),
                              Path(a.base).resolve(), "faults")
        if a.part == "rewrites":
            sys.path.insert(0, str(HIDDEN))
            import checks as runner
            names = ", ".join(sorted(n for n, f in runner.load().items() if f.tags))
            return proof_part("rewrites", "Opus writes equivalent rewrites for the wording and export checks.",
                              a.budget or 3, prompt_file("rewrites.md").format(names=names),
                              Path(a.base).resolve(), "rewrites")
        if a.part == "bad":
            return bad_part(a.budget or 9, Path(a.base).resolve() if a.base else None)
        ap.error("unknown part")
    except c.CapReached as e:
        print(f"stopped at the cap: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
