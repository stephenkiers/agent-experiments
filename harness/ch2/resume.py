#!/usr/bin/env python3
"""The second part of run 1, made after the overnight run stopped at gate 5 (see CHAPTER-2-RUN-1.md,
"Changes made after the first results").

It re-reads the gates on the floor and ceiling builds already made, counting D6 as a decision, and
does not rebuild them. Then, under the same spending cap: the new arm (one asker told to use every
question) -> builds for one asker, panel and ask-while-building -> builds for the new arm -> builds
for the two control arms -> the new arm with the lenient answerer. Builds use the middle strict
stage-1 run of each arm. Nothing is pushed."""
import os, statistics, subprocess, sys, traceback
import common as c
import overnight as o
import summary

o.EST = {"s1": {"one55": 1.2}, "build": 2.0, "while": 3.5}   # from run 1: floor $0.68, ceiling $1.12 a build
FIRST = 3   # runs 0001 and 0002 were pilots


def main():
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"second part started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    try:
        old = summary.load(FIRST)
        fl = [r for r in old if r.get("arm") == "floor" and r.get("complete")]
        ce = [r for r in old if r.get("arm") == "ceiling" and r.get("complete")]
        strict = [r for r in old if r.get("answerer") == "strict"]
        n, total = len(c.NON_DEFAULT), len(c.ALL)
        one = [r["surfaced_all"] for r in strict if r["arm"] == "one"]
        gates = {
            3: (len(ce) == 3 and statistics.mean((r["matched_non_default"] + r["matched_default"]) / total for r in ce) >= 0.90,
                f"ceiling matches at least 90% of {total}: {[r['matched_non_default'] + r['matched_default'] for r in ce]}"),
            4: (len(fl) == 3 and statistics.mean(r["matched_non_default"] / n for r in fl) <= 0.60,
                f"floor matches at most 60% of {n}: {[r['matched_non_default'] for r in fl]}"),
            5: (len(fl) == 3 and len(ce) == 3 and all(r["matched_default"] == len(c.DEFAULTS) for r in fl + ce),
                f"every one of the {len(c.DEFAULTS)} defaults matched in every floor and ceiling build: {[r['matched_default'] for r in fl + ce]}"),
            6: (bool(one) and statistics.mean(one) <= 0.65 * n, f"one asker surfaces at most 65% of {n} = {0.65 * n:.1f}: {one}"),
        }
        for g, (ok, text) in gates.items():
            o.say(f"GATE {g}, counted again with D6 as a decision ({text}): {'passed' if ok else 'FAILED'}")
        if not all(ok for ok, _ in gates.values()):
            o.say("A gate still fails, so no builds are made.")
            return
        strict += o.s1(["one55"], "strict")
        src = {a: o.median_run(strict, a) for a in ("one", "one55", "checklist", "five", "panel")}
        o.say(f"stage 1 transcripts used for builds (the middle strict run of each arm): {src}")
        o.builds(["one", "panel", "while"], src)
        o.builds(["one55"], src)
        o.builds(["checklist", "five"], src)
        o.s1(["one55"], "lenient")
    except Exception:
        o.say(f"STOPPED on an error: {traceback.format_exc()[-800:]}")
    finally:
        (c.RUNS / "SUMMARY.md").write_text(summary.build(FIRST))
        o.say(f"second part finished; spent ${c.spent():.2f}. Summary in runs/ch2/SUMMARY.md")
        with c.locked():
            c.sh("git", "add", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 "ch2: second part, summary and status", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))


if __name__ == "__main__":
    sys.exit(main())
