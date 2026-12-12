#!/usr/bin/env python3
"""Run several arms and repeats one after another, unattended, stopping at a spending cap.

usage: batch.py --workroot DIR [--arms 1,2,3] [--reps 3] [--first-rep 1] [--cap 25]

Runs are ordered by repeat (arm 1, 2, 3, then again), so a batch cut short is still balanced.
A run that fails is recorded and the batch moves on; three failures in a row stop it."""
import argparse, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--workroot", required=True)
ap.add_argument("--arms", default="1,2,3")
ap.add_argument("--reps", type=int, default=3)
ap.add_argument("--first-rep", type=int, default=1)
ap.add_argument("--cap", type=float, default=25.0, help="stop starting runs once this many USD are spent")
ap.add_argument("--model", default="sonnet")
a = ap.parse_args()
spent, bad = 0.0, 0
for rep in range(a.first_rep, a.first_rep + a.reps):
    for arm in a.arms.split(","):
        if spent >= a.cap or bad >= 3:
            break
        p = subprocess.run([sys.executable, str(ROOT / "harness" / "run_arm.py"), "--arm", arm, "--rep", str(rep),
                            "--workroot", a.workroot, "--model", a.model], capture_output=True, text=True)
        print(p.stdout, p.stderr[-500:], flush=True)
        try:
            last = json.loads(p.stdout.strip().splitlines()[-1])
            spent += last["agent_cost_usd"]
            bad = bad + 1 if last["error"] or last["agent_cost_usd"] == 0 else 0
        except (ValueError, IndexError, KeyError):
            bad += 1
        print(f"batch: spent ${spent:.2f} of ${a.cap:.2f}", flush=True)
print("batch: stopped, " + ("spending cap reached" if spent >= a.cap else "three failures in a row" if bad >= 3 else "all runs done"), flush=True)
subprocess.run([sys.executable, str(ROOT / "harness" / "summarize.py")], capture_output=True)
subprocess.run(["git", "add", "analysis"], cwd=ROOT)
subprocess.run(["git", "commit", "-qm", "Summary table rebuilt after a batch of runs"], cwd=ROOT)
