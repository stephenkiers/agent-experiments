#!/usr/bin/env python3
"""M2: one-off runs of the best and the worst panel arms with a stronger asking model.
Stage 1 only, strict client simulator. One run per arm per model: a look, not a measurement.

usage: BENCH_EXP=M2 BENCH_PRODUCT=claims BENCH_ASKER=opus m2.py

  panel_<model>     the `panel` arm (best on claims in round 7) with that model asking and merging.
  routed5_<model>   the `routed5` arm (worst panel arm in round 7): that model also picks the lenses.
"""
import json, os, sys
import common as c
import overnight as o, stage1, n5

MODEL = os.environ["BENCH_ASKER"]
assert MODEL in ("sonnet", "opus", "fable"), MODEL
stage1.ASKER = MODEL
ARMS = ("panel", "routed5")
stage1.ARMS.update({f"{a}_{MODEL}": f"As `{a}`, with {MODEL} doing every asking call." for a in ARMS})
inner = stage1.views  # n5's
stage1.views = lambda arm: inner(arm.rsplit("_", 1)[0] if arm.endswith("_" + MODEL) else arm)


def run(arm, rep):
    n5.local.route = None
    s = stage1.run(f"{arm}_{MODEL}", "strict", rep)
    if arm == "routed5" and n5.local.route:
        p = c.RUNS / s["run"] / "router.json"
        p.write_text(json.dumps(dict(n5.local.route, prompt=n5.ROUTER, library=n5.LIBRARY), indent=1))
        with c.locked():
            c.sh("git", "add", "--", str(p))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 f"ch2 run {s['run']}: router picks", "--", str(p))
    return s


if __name__ == "__main__":
    o.say(f"M2 ({c.PRODUCT}, {MODEL} asking) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    o.many([(f"stage 1 {a}_{MODEL} strict r1", 2.5, lambda a=a: run(a, 1)) for a in ARMS], width=2)
    o.say(f"M2 ({c.PRODUCT}, {MODEL} asking) finished; spent ${c.spent():.2f}")
