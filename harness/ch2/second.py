#!/usr/bin/env python3
"""The second product, start to finish, under the spending cap. Run with BENCH_PRODUCT set.

usage: BENCH_PRODUCT=claims BENCH_CAP=120 second.py

Order: client simulator gate (the product's own test questions, three passes) -> stage 1 for `one`
and `panel`, strict, three each -> floor and ceiling builds and their gates -> builds for `panel`,
`panelguess` and `panelnames` from the middle panel transcript. A failed gate stops what depends on
it and nothing is retuned. Nothing is pushed."""
import json, os, statistics, subprocess, sys, traceback
import common as c
import answerer, close, more, overnight as o, stage1, stage2, summary


def main():
    assert c.SPEC, "set BENCH_PRODUCT to a product that has hidden/ch2/<product>/product.json"
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    n, total = len(c.NON_DEFAULT), len(c.ALL)
    o.say(f"product {c.PRODUCT} started at commit {c.frozen_commit()[:10]}; {n} counted decisions, "
          f"{len(c.DEFAULTS)} defaults; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    try:
        ok, passes = answerer.gate("strict")
        (c.RUNS / "gate2-strict.json").write_text(json.dumps({"ok": ok, "passes": passes}, indent=1))
        o.say(f"GATE 2 (client simulator, {[p['failed'] for p in passes]} failures of {passes[0]['questions']} in three passes): "
              f"{'passed' if ok else 'FAILED'}")
        if not ok:
            o.say("Gate 2 failed, so nothing else was run. Nothing was retuned.")
            return
        strict = o.many([(f"stage 1 {a} strict r{r}", o.EST["s1"][a], lambda a=a, r=r: stage1.run(a, "strict", r))
                         for a in ("one", "panel") for r in (1, 2, 3)])
        one = [r["surfaced_all"] for r in strict if r["arm"] == "one" and r.get("complete")]
        g6 = bool(one) and statistics.mean(one) <= 0.65 * n
        o.say(f"GATE 6 (one asker surfaces at most 65% of {n} = {0.65 * n:.1f}): {one}: {'passed' if g6 else 'FAILED'}")
        base = o.builds(["floor", "ceiling"], {})
        fl = [r for r in base if r["arm"] == "floor" and r.get("complete")]
        ce = [r for r in base if r["arm"] == "ceiling" and r.get("complete")]
        g3 = len(ce) == 3 and statistics.mean((r["matched_non_default"] + r["matched_default"]) / total for r in ce) >= 0.90
        g4 = len(fl) == 3 and statistics.mean(r["matched_non_default"] / n for r in fl) <= 0.60
        g5 = len(fl) == 3 and len(ce) == 3 and all(r["matched_default"] == len(c.DEFAULTS) for r in fl + ce)
        o.say(f"GATE 3 (ceiling matches at least 90% of {total}): {[r['matched_non_default'] + r['matched_default'] for r in ce]}: {'passed' if g3 else 'FAILED'}")
        o.say(f"GATE 4 (floor matches at most 60% of {n}): {[r['matched_non_default'] for r in fl]}: {'passed' if g4 else 'FAILED'}")
        o.say(f"GATE 5 (every default matched in every floor and ceiling build): {[r['matched_default'] for r in fl + ce]}: {'passed' if g5 else 'FAILED'}")
        src = o.median_run(strict, "panel")
        if not (g3 and g4 and g5 and g6 and src):
            o.say("A gate failed, so no arm builds were made. Nothing was retuned.")
            return
        o.say(f"panel transcript used for builds (the middle strict run): {src}")
        extras = {"panel": None, "panelguess": close.EXTRA["panelguess"], "panelnames": more.EXTRA["panelnames"]}
        o.many([(f"build {a} r{r}", 3.0, lambda a=a, r=r: stage2.run(a, r, src, extra=extras[a]))
                for a in extras for r in (1, 2, 3)])
    except Exception:
        o.say(f"STOPPED on an error: {traceback.format_exc()[-800:]}")
    finally:
        (c.RUNS / "SUMMARY.md").write_text(summary.build())
        o.say(f"finished; spent ${c.spent():.2f}")
        with c.locked():
            c.sh("git", "add", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS), str(c.RUNS / "gate2-strict.json"))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 f"ch2 {c.PRODUCT}: summary and status", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS),
                 str(c.RUNS / "gate2-strict.json"))


if __name__ == "__main__":
    sys.exit(main())
