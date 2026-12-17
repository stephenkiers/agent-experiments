"""Remove finished experiment worktrees, keeping their branches.

A worktree goes only when: the builder wrote out/report.md, check2 has a result for it,
`git status` is clean, and (for an R12 sonnet worktree) every R13 opus-review arm for that
ticket has been prepared from it. `git worktree remove` runs without --force, so git itself
refuses anything dirty. Dry run by default; pass --apply to remove.
"""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).parent
MAIN = Path.home() / "Repositories/claude-helpers/worktrees/main"
SERIAL_START = __import__("datetime").datetime(2026, 12, 15, 17, 50).timestamp()
R13_TICKETS = ["2a-arms", "2b-seats-viewpoints", "2c-models-regrade", "2d-tests-after", "2e-implement-single"]

def du(p): 
    r = subprocess.run(["du", "-sk", p], capture_output=True, text=True)
    return int(r.stdout.split()[0]) if r.returncode == 0 else 0

rows = [json.loads(l) for l in (HERE / "runs.jsonl").read_text().splitlines() if l.strip()]
latest = {}
for r in rows:
    latest[r["worktree"]] = r
review_ready = {r["ticket"] for r in rows if r.get("model") == "opus-review"}
apply = "--apply" in sys.argv
freed = 0
for wt, r in sorted(latest.items()):
    p = Path(wt)
    if not p.exists():
        continue
    why = []
    if not (Path(r["run_dir"]) / "out/report.md").exists(): why.append("builder not done")
    res_f = HERE / "results/check2" / f"{p.name}.json"
    # Results from the 2-at-a-time run (before SERIAL_START) failed from load; only passes count.
    if not res_f.exists() or (res_f.stat().st_mtime < SERIAL_START
                              and json.loads(res_f.read_text()).get("exit") != 0):
        why.append("not checked")
    st = subprocess.run(["git", "-C", wt, "status", "--porcelain"], capture_output=True, text=True).stdout
    if st.strip(): why.append("dirty")
    if r.get("experiment") != "R13" and r["model"] == "sonnet" and r["ticket"] in R13_TICKETS \
            and r["ticket"] not in review_ready: why.append("R13 opus-review not prepared yet")
    if why:
        print(f"keep    {p.name}: {', '.join(why)}"); continue
    kb = du(wt)
    if apply:
        res = subprocess.run(["git", "-C", str(MAIN), "worktree", "remove", wt], capture_output=True, text=True)
        if res.returncode:
            print(f"refused {p.name}: {res.stderr.strip()}"); continue
        freed += kb
    print(f"{'removed' if apply else 'would remove'} {p.name} ({kb//1024} MB, branch {r['branch']} kept)")
print(f"freed {freed//1024} MB" if apply else "dry run; pass --apply")
