#!/usr/bin/env python3
"""Round 5: how many lenses, a gap-finder seat, and a two-years-ahead lens. Stage 1 only, product
one, strict client simulator, Claude only.

usage: BENCH_CAP=120 lens_run.py

Seven arms at five repeats. Repeats 1 to 3 of every arm run first, then 4 and 5. A restart fills gaps."""
import json, os, subprocess
import common as c
import overnight as o, stage1

NEW = ["lens2", "lens3", "lens7", "gapseat", "gapseat_odd", "futurelens", "futurelens_plus"]
EST = 1.0


def main():
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    o.say(f"round 5 (lens count, gap seat, future lens) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    done = set()
    for p in c.RUNS.glob("[0-9]*/summary.json"):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("answerer") == "strict":
            done.add((m["arm"], m["rep"]))
    jobs = [(a, r) for rs in ((1, 2, 3), (4, 5)) for r in rs for a in NEW if (a, r) not in done]
    o.many([(f"stage 1 {a} strict r{r}", EST, lambda a=a, r=r: stage1.run(a, "strict", r)) for a, r in jobs], width=4)
    o.say(f"round 5 finished; spent ${c.spent():.2f}")


if __name__ == "__main__":
    main()
