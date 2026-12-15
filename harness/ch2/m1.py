#!/usr/bin/env python3
"""M1: the asker's model. One asker and the five-lens panel, with every asking call (askers and the
merge) made by Sonnet, Opus or Fable. Stage 1 only (asking), strict client simulator, signup.

usage: BENCH_EXP=M1 BENCH_ASKER=sonnet m1.py      (one process per model; they can run side by side)
       BENCH_EXP=M1 BENCH_ASKER=fable m1.py <arm> <rep>

  one_<model>     the `one` arm (a single plain asker) with that model asking.
  panel_<model>   the `panel` arm (five one-line lenses, lists merged) with that model asking and merging.

The client simulator and the marker stay Opus in every run. Prompts are those of `one` and `panel`,
unchanged. Effort is the pinned value for every model (see run_session.effort_for)."""
import json, os, subprocess, sys
import common as c
import overnight as o, stage1

MODEL = os.environ["BENCH_ASKER"]
assert MODEL in ("sonnet", "opus", "fable"), MODEL
stage1.ASKER = MODEL
EST = {"one": 0.8, "panel": {"sonnet": 1.0, "opus": 1.5, "fable": 2.0}[MODEL]}
stage1.ARMS.update({
    f"one_{MODEL}": f"As `one`, with {MODEL} asking.",
    f"panel_{MODEL}": f"As `panel`, with {MODEL} as all five askers and the merge.",
})
plain_views = stage1.views
stage1.views = lambda arm: plain_views(arm.rsplit("_", 1)[0] if arm.endswith("_" + MODEL) else arm)


def main():
    if len(sys.argv) == 3:
        print(json.dumps(stage1.run(sys.argv[1], "strict", int(sys.argv[2]))))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    o.say(f"M1 ({MODEL} asking) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    done = set()
    for p in c.RUNS.glob("[0-9]*/summary.json"):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("answerer") == "strict":
            done.add((m["arm"], m["rep"]))
    jobs = [(f"{a}_{MODEL}", r, EST[a]) for r in (1, 2, 3, 4, 5) for a in ("one", "panel")]
    o.many([(f"stage 1 {a} strict r{r}", e, lambda a=a, r=r: stage1.run(a, "strict", r))
            for a, r, e in jobs if (a, r) not in done], width=2)
    o.say(f"M1 ({MODEL} asking) finished; spent ${c.spent():.2f}")


if __name__ == "__main__":
    main()
