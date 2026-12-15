#!/usr/bin/env python3
"""Round 5 check: five fresh repeats (6 to 10) of the `panel` baseline, run on the same day as the
round 5 arms, to see whether the baseline itself has moved since round 3.

usage: BENCH_EXP=N2-baseline lens_baseline.py"""
import json, os, subprocess
import common as c
import overnight as o, stage1


def main():
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    o.say(f"round 5 baseline check started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    done = set()
    for p in c.RUNS.glob("[0-9]*/summary.json"):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("answerer") == "strict":
            done.add((m["arm"], m["rep"]))
    jobs = [("panel", r) for r in (6, 7, 8, 9, 10) if ("panel", r) not in done]
    o.many([(f"stage 1 {a} strict r{r}", 1.0, lambda a=a, r=r: stage1.run(a, "strict", r)) for a, r in jobs], width=4)
    o.say(f"round 5 baseline check finished; spent ${c.spent():.2f}")


if __name__ == "__main__":
    main()
