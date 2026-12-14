#!/usr/bin/env python3
"""The whole chapter 2 run on one product, in priority order, under the spending cap.

Order: stage 1 with the strict answerer (gate 6 is read off the one-asker runs) -> floor and ceiling
builds (gates 3, 4, 5) -> builds for one asker, panel and ask-while-building -> stage 1 with the
lenient answerer -> builds for the two control arms. A step is skipped when the money left does not
cover its estimate. A failed gate stops everything that depends on it; nothing is retuned. Stage 1
does not depend on gates 3 to 5 and is finished either way. Nothing is pushed."""
import datetime, json, os, statistics, subprocess, sys, traceback
from concurrent.futures import ThreadPoolExecutor
import common as c
import stage1, stage2, summary

STATUS = c.RUNS / "STATUS.md"
EST = {"s1": {"one": 0.8, "checklist": 0.8, "five": 1.6, "panel": 1.6}, "build": 4.0, "while": 6.0}
notes = []


def say(text):
    text = text.replace(str(c.ROOT), "<repo>").replace(os.path.expanduser("~"), "~")  # no home paths in a public file
    line = f"{datetime.datetime.now():%H:%M} {text}"
    notes.append(line)
    print(line, flush=True)
    c.RUNS.mkdir(parents=True, exist_ok=True)
    STATUS.write_text("# Overnight run: status\n\n" + f"Spent ${c.spent():.2f} of the ${c.CAP:.0f} cap.\n\n"
                      + "\n".join(f"- {n}" for n in notes) + "\n")


def many(jobs, width=3):
    """Run [(label, estimate, fn)] a few at a time; skip what the money left will not cover."""
    out = []
    with ThreadPoolExecutor(width) as pool:
        futures = []
        reserved = 0.0
        for label, est, fn in jobs:
            if c.spent() + reserved + est > c.CAP:
                say(f"SKIPPED {label}: estimated ${est:.2f}, ${c.CAP - c.spent() - reserved:.2f} left unreserved")
                continue
            reserved += est
            futures.append((label, pool.submit(fn)))
        for label, f in futures:
            try:
                r = f.result()
                out.append(r)
                say(f"done {label}: " + json.dumps({k: r.get(k) for k in (
                    "complete", "surfaced_top20", "surfaced_all", "matched_non_default", "matched_default",
                    "questions", "cost_usd", "stopped") if k in r}))
            except Exception:
                say(f"FAILED {label}: {traceback.format_exc()[-600:]}")
    return out


def s1(arms, mode):
    return many([(f"stage 1 {a} {mode} r{r}", EST["s1"][a], lambda a=a, r=r: stage1.run(a, mode, r))
                 for a in arms for r in (1, 2, 3)])


def median_run(runs, arm):
    mine = sorted((r for r in runs if r["arm"] == arm and r.get("complete")), key=lambda r: r["surfaced_all"])
    return mine[len(mine) // 2]["run"] if mine else None


def builds(arms, sources):
    return many([(f"build {a} r{r}", EST["while" if a == "while" else "build"],
                  lambda a=a, r=r: stage2.run(a, r, sources.get(a)))
                 for a in arms for r in (1, 2, 3) if a in ("floor", "ceiling", "while") or sources.get(a)])


def main():
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    first = max([int(p.name[:4]) for p in c.RUNS.iterdir() if p.name[:4].isdigit()] or [0]) + 1 if c.RUNS.exists() else 1
    say(f"started at commit {c.frozen_commit()[:10]}; first run number {first:04d}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    try:
        strict = s1(["one", "checklist", "five", "panel"], "strict")
        one = [r["surfaced_all"] for r in strict if r["arm"] == "one" and r.get("complete")]
        gate6 = bool(one) and statistics.mean(one) <= 0.65 * 39
        say(f"GATE 6 (one asker surfaces at most 65% of 39 = 25.35): runs {one}: {'passed' if gate6 else 'FAILED'}")

        base = builds(["floor", "ceiling"], {})
        fl = [r for r in base if r["arm"] == "floor" and r.get("complete")]
        ce = [r for r in base if r["arm"] == "ceiling" and r.get("complete")]
        g3 = len(ce) == 3 and statistics.mean((r["matched_non_default"] + r["matched_default"]) / 45 for r in ce) >= 0.90
        g4 = len(fl) == 3 and statistics.mean(r["matched_non_default"] / 39 for r in fl) <= 0.60
        g5 = len(fl) == 3 and len(ce) == 3 and all(r["matched_default"] == 6 for r in fl + ce)
        say(f"GATE 3 (ceiling matches at least 90% of 45): {[r['matched_non_default'] + r['matched_default'] for r in ce]}: {'passed' if g3 else 'FAILED'}")
        say(f"GATE 4 (floor matches at most 60% of 39): {[r['matched_non_default'] for r in fl]}: {'passed' if g4 else 'FAILED'}")
        say(f"GATE 5 (every default matched in every floor and ceiling build): {[r['matched_default'] for r in fl + ce]}: {'passed' if g5 else 'FAILED'}")

        if g3 and g4 and g5 and gate6:
            src = {a: median_run(strict, a) for a in ("one", "checklist", "five", "panel")}
            say(f"stage 1 transcripts used for builds (the middle run of each arm): {src}")
            builds(["one", "panel", "while"], src)
        else:
            src = {}
            say("A gate failed, so no arm builds were made. Nothing was retuned. Stage 1 continues: it does not depend on the build gates.")
        s1(["one", "checklist", "five", "panel"], "lenient")
        if src:
            builds(["checklist", "five"], src)
    except Exception:
        say(f"STOPPED on an error: {traceback.format_exc()[-800:]}")
    (c.RUNS / "SUMMARY.md").write_text(summary.build(first))
    say(f"finished; spent ${c.spent():.2f}. Summary in runs/ch2/SUMMARY.md")
    with c.locked():
        c.sh("git", "add", "--", str(c.RUNS / "SUMMARY.md"), str(STATUS))
        c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
             "ch2: overnight summary and status", "--", str(c.RUNS / "SUMMARY.md"), str(STATUS))


if __name__ == "__main__":
    sys.exit(main())
