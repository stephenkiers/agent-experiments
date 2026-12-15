#!/usr/bin/env python3
"""Round 4: a second model family (Codex) as asker. Stage 1 only, product one, strict client simulator.

usage: BENCH_CAP=120 cross_run.py

Five arms at five repeats. Repeats 1 to 3 of every arm run first, then 4 and 5. Starts with one
small Codex call and stops if that fails (for example when the Codex login has expired)."""
import json, os, subprocess
import common as c
import overnight as o, stage1

NEW = ["two", "twox", "mix", "panelx", "secondx"]
EST = 1.0


def main():
    text, rec = c.ask_codex("Reply with only a JSON array of three fruit names. Do not run any commands.", "codex-check", tries=1)
    if not c.json_in(text):
        print("Codex is not answering, nothing was run:", rec["stderr_tail"][-300:])
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    o.say(f"round 4 (Codex askers) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    done = set()
    for p in c.RUNS.glob("[0-9]*/summary.json"):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("answerer") == "strict":
            done.add((m["arm"], m["rep"]))
    jobs = [(a, r) for r in (1, 2, 3, 4, 5) for a in NEW if (a, r) not in done]  # a restart fills the gaps
    o.many([(f"stage 1 {a} strict r{r}", EST, lambda a=a, r=r: stage1.run(a, "strict", r)) for a, r in jobs], width=2)
    o.say(f"round 4 finished; spent ${c.spent():.2f}")


if __name__ == "__main__":
    main()
