#!/usr/bin/env python3
"""B2: builder model against a thin record of what the client wants (queue test B2).

usage: b2.py test                               free checks, no model calls
       BENCH_EXP=B2 BENCH_CAP=30 b2.py run <arm>:<rep> ...   builds in the order given, two at once
       BENCH_EXP=B2 b2.py report

One session per build, no questions, the stage 2 build prompt. Only the model and what the builder
is told differ. The session, money hold and limits are b1.py's (imported, not changed): `run` here
is b1.run with the record and the "what the builder knows" text made parameters, size `one` only.
Two small differences from b1.run: the money is held before the run folder is made, and the work
folder is named by the run number alone, so its path says nothing about the arm."""
import json, shutil, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import common as c
import stage2
import b1  # sets the 60 minute session limit
import run_session

FULL = "0090-s2-panelboth-r1"
THIN = "0036-s2-one-r1"
# arm: (model, stored build whose ANSWERS.md is given, or None)
ARMS = {"full-sonnet": ("sonnet", FULL), "thin-sonnet": ("sonnet", THIN), "thin-opus": ("opus", THIN),
        "none-sonnet": ("sonnet", None), "none-opus": ("opus", None)}


def prompt_for(source):
    return (stage2.READ + stage2.KNOW["answers" if source else "floor"] + stage2.BUILD
            + stage2.NO_ASK + stage2.DONE)


def settled(source):
    """The decisions the given record settles: those the client revealed in the exchanges behind it."""
    if not source:
        return []
    src = c.RUNS / source
    if not (src / "rows.json").exists():
        src = c.RUNS / json.loads((src / "summary.json").read_text())["source_run"]
    ids = {i for r in json.loads((src / "rows.json").read_text()) for i in r["revealed"]}
    return [d for d in c.ALL if d in ids]


def finished():
    out = []
    for p in sorted(c.RUNS.iterdir()):
        if p.is_dir() and p.name[5:].startswith("b2-") and (p / "summary.json").exists():
            out.append((p, json.loads((p / "summary.json").read_text())))
    return out


def run(arm, rep):
    model, source = ARMS[arm]
    name = f"b2-{arm}-r{rep}"
    if any(p.name[5:] == name for p, _ in finished()):
        return None
    budget = b1.BUDGET[(model, "one")]
    # two builds of an arm killed at a limit stop that arm
    if sum(1 for _, s in finished() if s["arm"] == arm and s["limit_or_error"]) >= 2:
        print(name, "not run: two sessions of this arm ended at a limit or in error", flush=True)
        return None
    try:
        b1.hold(name, budget)
    except c.CapReached as e:
        print(name, "not run:", e, flush=True)
        return None
    try:
        prompt = prompt_for(source)
        given = (f"the request, the contract and `ANSWERS.md` of the stored build `runs/ch2/{source}`"
                 if source else "the request and the contract only")
        folder = c.RunFolder(name, f"""# B2: builder model against a thin record, arm `{arm}`, repeat {rep}

What the builder knew: {given}. No questions allowed. One `{model}` session built the whole service.
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `sessions/` the builder's session.
""", {"stage": "b2", "arm": arm, "model": model, "rep": rep, "source_run": source, "builder_model": model,
      "prompt": prompt, "session_budget_usd": budget, "session_time_limit_s": run_session.TIMEOUT,
      "effort": run_session.effort_for(model)})
        work = stage2.WORK / folder.name[:4]
        work.mkdir(parents=True)
        for f in ("REQUEST.md", "CONTRACT.md"):
            shutil.copy(c.FACING / f, work / f)
        if source:
            shutil.copy(c.RUNS / source / "build" / "ANSWERS.md", work / "ANSWERS.md")
        out = folder.dir / "sessions" / "01-build.json"
        out.parent.mkdir(exist_ok=True)
        print(time.strftime("%H:%M"), folder.name, "started; load", [round(x, 1) for x in __import__("os").getloadavg()],
              flush=True)
        rec = run_session.run_session(work, out, prompt, model, None, f"{budget:.2f}", "build")
        r = rec["result"] or {}
        killed = r.get("total_cost_usd") is None
        cost = budget if killed else r["total_cost_usd"]
        c.charge(f"{name}-build" + (" (killed; limit charged)" if killed else ""), cost)
    finally:
        with b1.lock:
            b1.held.pop(name, None)
    scores = stage2.score(work)
    results = scores.get("results", {})
    matched = [d for d in c.ALL if results.get(d, {}).get("ok")]
    known = settled(source)
    tests = work / "tests"
    test_lines = stage2.code_lines(tests) if tests.exists() else 0
    folder.write("scores.json", scores)
    folder.write("build-history.txt", run_session.git(work, "log", "--stat", "--format=%h %s").stdout)
    shutil.copytree(work, folder.dir / "build", dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "*.pyc", "data", "outbox", "*.db", "*.sqlite*"))
    summary = {"complete": bool(results), "starts": bool(results.get("contract", {}).get("ok")),
               "checks": len(results), "passed": len([x for x in results.values() if x["ok"]]),
               "matched_non_default": len([d for d in matched if d in c.NON_DEFAULT]),
               "matched_default": len([d for d in matched if d in c.DEFAULTS]),
               "matched_ids": matched, "settled_by_record": known,
               "matched_unsettled": [d for d in matched if d in c.NON_DEFAULT and d not in known],
               "failed_ids": sorted(i for i, x in results.items() if not x["ok"]),
               "code_lines": stage2.code_lines(work) - test_lines, "test_lines": test_lines,
               "boxed": scores.get("boxed"), "arm": arm, "model": model, "rep": rep, "run": folder.name,
               "source_run": source, "cost_usd": round(cost, 4), "cost_is_upper_bound": killed,
               "build_seconds": rec["wall_seconds"], "turns": r.get("num_turns"), "subtype": r.get("subtype"),
               "models_used": sorted(r.get("modelUsage") or {}),
               "limit_or_error": int(rec["exit_code"] != 0 or r.get("subtype") != "success")}
    folder.finish(summary)
    print(time.strftime("%H:%M"), folder.name, json.dumps({k: summary[k] for k in (
        "matched_non_default", "matched_default", "code_lines", "test_lines", "cost_usd", "build_seconds",
        "limit_or_error")}), "spent", round(c.spent(), 2), flush=True)
    return summary


def report():
    print("| run | arm | decisions matched (of 40) | default checks (of 5) | contract | unsettled matched | "
          "code lines | test lines | cost | session s | at a limit or error |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for p, s in finished():
        print(f"| {p.name[:4]} | {s['arm']} | {s['matched_non_default']} | {s['matched_default']} | "
              f"{'pass' if s['starts'] else 'FAIL'} | {len(s['matched_unsettled'])} | {s['code_lines']} | "
              f"{s['test_lines']} | ${s['cost_usd']:.2f} | {s['build_seconds']:.0f} | {s['limit_or_error']} |")
    for p, s in finished():
        print(p.name, "settled", len([d for d in s["settled_by_record"] if d in c.NON_DEFAULT]),
              "unsettled:", " ".join(s["matched_unsettled"]))
        print("    matched-missed: failed", " ".join(s["failed_ids"]))
    print("spent", round(c.spent(), 2))


def test():
    """Free: the prompts and records are the stored ones, the hidden checks still pass the reference
    build, and still give two stored builds their stored scores."""
    def manifest(run_):
        return json.loads((c.RUNS / run_ / "manifest.json").read_text())
    assert prompt_for(FULL) == manifest(FULL)["prompt"] == b1.ONE
    assert prompt_for(THIN) == manifest(THIN)["prompt"]
    assert prompt_for(None) == manifest("0015-s2-floor-r1")["prompt"]
    assert run_session.TIMEOUT == 3600 and len(c.NON_DEFAULT) == 40
    for m, _ in ARMS.values():
        assert run_session.effort_for(m) == "medium"
    for build, want in ((c.HIDDEN / "golden", 40), (c.RUNS / FULL / "build", None), (c.RUNS / THIN / "build", None)):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(build, Path(tmp) / "b")
            res = stage2.score(Path(tmp) / "b").get("results", {})
        got = sum(1 for d in c.NON_DEFAULT if res.get(d, {}).get("ok"))
        if want is None:
            want = json.loads((build.parent / "summary.json").read_text())["matched_non_default"]
        print(build.parent.name, build.name, "matched", got, "want", want, "contract", res.get("contract", {}).get("ok"))
        assert got == want
    print("thin record settles", len([d for d in settled(THIN) if d in c.NON_DEFAULT]),
          "of 40; full record", len([d for d in settled(FULL) if d in c.NON_DEFAULT]))
    print("free tests passed")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "test":
        test()
    elif cmd == "run":
        if c.EXP != "B2" or c.CAP != 30:
            raise SystemExit("set BENCH_EXP=B2 BENCH_CAP=30")
        jobs = [(a, int(n)) for a, n in (x.split(":") for x in sys.argv[2:])]
        print("round start; load", [round(x, 2) for x in __import__("os").getloadavg()], flush=True)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda j: run(*j), jobs))
        print("round finished; spent", round(c.spent(), 2), flush=True)
    elif cmd == "report":
        report()
