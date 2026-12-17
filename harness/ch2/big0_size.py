#!/usr/bin/env python3
"""BIG0 sizing: the price of one Q1 change ticket on a tree about three times the size Q1 used.

usage: BENCH_EXP=BIG0 BENCH_CAP=5 big0_size.py

Two Sonnet sessions, each on a fresh copy of the stored build `BASE`, with Q1's own change prompt.
Compare with the same tickets in the Q1 `plain` runs. Not an arm and not scored; price only."""
import shutil, sys
import common as c
import q1, stage2
sys.path.insert(0, str(c.ROOT / "harness"))
import run_session

BASE = "0328-b1-opus-five-r1"
TICKETS = ("01-meeting-point.md", "06-waiting-limit.md")
BUDGET = 1.25


def main():
    if c.EXP != "BIG0":
        sys.exit("set BENCH_EXP=BIG0")
    folder = c.RunFolder("big0-sizing", f"""# BIG0: price of one change on a larger tree

Sizing calls, not an arm, not scored. Each session is Q1's change prompt and one Q1 ticket on a fresh
copy of `runs/ch2/{BASE}/build`. `sessions/` holds the records, `summary.json` the prices.
""", {"experiment": "BIG0", "base_run": BASE, "builder_model": "sonnet", "tickets": list(TICKETS),
      "session_budget_usd": BUDGET, "change_prompt": q1.CHANGE})
    out = {"experiment": "BIG0", "sessions": []}
    for i, name in enumerate(TICKETS, 1):
        c.room(BUDGET)
        work = stage2.WORK / f"{folder.name}-{i}"
        shutil.copytree(c.RUNS / BASE / "build", work,
                        ignore=shutil.ignore_patterns(".git", ".claude", "__pycache__", "data", "*.pyc"))
        size = sum(len(p.read_text(errors="ignore").splitlines()) for p in work.rglob("*.py"))
        run_session.git(work, "init", "-q", "-b", "main")
        run_session.git(work, "add", "-A")
        run_session.git(work, "commit", "-qm", "base")
        (work / "CHANGE.md").write_text((q1.TICKETS[0].parent / name).read_text())
        rec_path = folder.dir / "sessions" / f"{i:02d}.json"
        rec_path.parent.mkdir(exist_ok=True)
        rec = run_session.run_session(work, rec_path, q1.CHANGE, "sonnet", None, f"{BUDGET:.2f}", name)
        r = rec["result"] or {}
        cost = r.get("total_cost_usd")
        c.charge(f"big0-{name}", BUDGET if cost is None else cost)
        out["sessions"].append({"ticket": name, "py_lines_before": size, "cost_usd": cost,
                                "wall_seconds": rec["wall_seconds"], "turns": r.get("num_turns"),
                                "exit_code": rec["exit_code"], "build_change": rec["build_change"],
                                "usage": r.get("usage")})
        print(name, size, cost, rec["wall_seconds"], r.get("num_turns"), rec["exit_code"], rec["build_change"])
    out["cost_usd"] = round(sum(s["cost_usd"] or 0 for s in out["sessions"]), 4)
    print("committed", folder.finish(out), "total", out["cost_usd"], "ledger", c.spent())


if __name__ == "__main__":
    main()
