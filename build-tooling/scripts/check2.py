#!/usr/bin/env python3
"""Run `just check-minimum` directly in each arm worktree, no time limit, N at a time.
  check2.py <worktree>...   -> results/check2/<worktree-name>.json
"""
import json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
OUT = Path(__file__).resolve().parent / "results/check2"; OUT.mkdir(parents=True, exist_ok=True)
def run(wt):
    t = time.time()
    r = subprocess.run(["nice", "-n", "5", "just", "check-minimum"], cwd=wt, capture_output=True, text=True)
    lines = (r.stdout + r.stderr).splitlines()
    fails = [l for l in lines if any(k in l for k in ("✗", "FAIL:", "FAILED", "Traceback", "error:"))][:20]
    res = {"worktree": wt, "exit": r.returncode, "secs": round(time.time() - t), "fails": fails, "tail": lines[-8:]}
    (OUT / f"{Path(wt).name}.log").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr)
    (OUT / f"{Path(wt).name}.json").write_text(json.dumps(res, indent=2))
    print(Path(wt).name, r.returncode, res["secs"], flush=True)
with ThreadPoolExecutor(int(__import__("os").environ.get("N","1"))) as ex: list(ex.map(run, sys.argv[1:]))
