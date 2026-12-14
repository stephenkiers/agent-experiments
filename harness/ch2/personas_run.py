#!/usr/bin/env python3
"""The persona and critic round: stage 1 only, product one, strict client simulator.

usage: BENCH_CAP=120 personas_run.py

Six new arms at five repeats each, and two more repeats of `panel` so the baseline also has five.
Repeats 1 to 3 of every arm run first, then 4 and 5, so a cap stop leaves a balanced set."""
import os, subprocess
import common as c
import overnight as o, stage1

NEW = ["panelchar", "panelpicked", "panelbest", "panelworst", "critic", "second"]
EST = 1.3


def main():
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    o.say(f"persona round started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    jobs = [(a, r) for r in (1, 2, 3) for a in NEW] + [(a, r) for r in (4, 5) for a in ["panel"] + NEW]
    o.many([(f"stage 1 {a} strict r{r}", EST, lambda a=a, r=r: stage1.run(a, "strict", r)) for a, r in jobs], width=4)
    o.say(f"persona round finished; spent ${c.spent():.2f}")


if __name__ == "__main__":
    main()
