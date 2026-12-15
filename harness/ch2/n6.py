#!/usr/bin/env python3
"""Experiment N6: Haiku builds from a complete record, with and without one Sonnet fix session.

usage: n6.py                    all six pairs (two records, three repeats), three at a time
       n6.py <ceiling|names> <rep>

Two records, each already built from by Sonnet:
  ceiling   the client's full decision record (Sonnet builds: runs 0018 to 0020)
  names     the record of a stored `panelnames` build, exactly as that Sonnet builder had it
            (repeat 1, 2, 3 reuse the ANSWERS.md of runs 0078, 0079, 0080). Nothing is asked again.

For each record and repeat:
  <record>_haiku       the stage 2 build with one change: the builder is Haiku. Scored and judged.
  <record>_haiku_fix   a copy of that build as committed, then one new Sonnet session that reads the
                       record and the code and fixes what does not match. Scored and judged again.
So each fix result is paired with the Haiku build it started from. No session sees a check."""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import common as c
import run_session
import stage2

HAIKU, FIXER = "haiku", "sonnet"
NAMES_RUNS = {1: "0078-s2-panelnames-r1", 2: "0079-s2-panelnames-r2", 3: "0080-s2-panelnames-r3"}
RECORD_FILE = {"ceiling": "DECISIONS.md", "names": "ANSWERS.md"}
RECORD_IS = {"ceiling": "DECISIONS.md is the client's own full record of what they want, decision by decision. ",
             "names": "ANSWERS.md holds the questions put to the client and the client's answers. "}
FIX = ("Another developer built the service in this folder. Read REQUEST.md and CONTRACT.md. {record}"
       "Read the code against it, point by point. Wherever the code does not do what the client said, "
       "fix the code. Leave alone what already matches; do not rewrite the service. You cannot ask the "
       "client anything: where the record is silent, leave the code as it is. When you finish, "
       "`python3 server.py` must still start the server as CONTRACT.md describes.")


def stored(rep):
    """The record of a stored panelnames build, in the shape stage2's `prepare` hook returns."""
    src = c.RUNS / NAMES_RUNS[rep]
    rows = json.loads((src / "rows.json").read_text())
    return lambda _rows, _calls, _label: (rows, {"ANSWERS.md": (src / "build" / "ANSWERS.md").read_text()},
                                           {"record_from": NAMES_RUNS[rep]})


def build(record, rep):
    arm = f"{record}_haiku"
    stage2.BUILDER = HAIKU  # every build in this script is a Haiku build
    if record == "ceiling":
        extra = {"kind": "ceiling", "what": "One change from the `ceiling` builds: the builder is Haiku."}
        return stage2.run(arm, rep, extra=extra)
    extra = {"prepare": stored(rep), "what": "One change from the `panelnames` builds: the builder is Haiku. "
             f"The record is the one run `{NAMES_RUNS[rep]}` built from, not asked again."}
    # stage2 first copies the stage 1 transcript the stored build started from; `prepare` then
    # replaces it with that build's full record
    source = json.loads((c.RUNS / NAMES_RUNS[rep] / "manifest.json").read_text())["source_run"]
    return stage2.run(arm, rep, source, extra=extra)


def fix(record, rep, first):
    arm = f"{record}_haiku_fix"
    prompt = FIX.format(record=RECORD_IS[record])
    c.room(stage2.BUDGET)
    folder = c.RunFolder(f"s2-{arm}-r{rep}", f"""# Stage 2: fix session, arm `{arm}`, repeat {rep}

Starts from the Haiku build of run `{first["run"]}` as that builder committed it. One new Sonnet
session reads the record (`{RECORD_FILE[record]}`) and the code and fixes what does not match. It
sees no check and no result. `build/` is the code after the fix, `fix-change.txt` what the session
changed, `scores.json` every hidden check, `judge.json` a blind read by an Opus judge.
""", {"stage": 2, "arm": arm, "rep": rep, "source_run": first["run"], "builder_model": HAIKU,
      "fix_model": FIXER, "judge_model": stage2.JUDGE, "prompt": prompt,
      "judge_prompt": stage2.RUBRIC, "session_budget_usd": stage2.BUDGET})
    work = stage2.WORK / folder.name
    subprocess.run(["git", "clone", "-q", str(stage2.WORK / first["run"]), str(work)], check=True)
    summary, calls, session = {}, [], {}
    try:
        out = folder.dir / "sessions" / "01-fix.json"
        out.parent.mkdir(exist_ok=True)
        rec = run_session.run_session(work, out, prompt, FIXER, None, f"{stage2.BUDGET:.2f}", "fix")
        r = rec["result"] or {}
        c.charge(f"s2-{arm}-r{rep}-fix", r.get("total_cost_usd"))
        session = {"label": "fix", "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
                   "cost_usd": r.get("total_cost_usd") or 0, "turns": r.get("num_turns"),
                   "build_change": rec["build_change"]}
        folder.write("fix-change.txt", run_session.git(work, "show", "--stat", "--format=%h %s", "HEAD").stdout)
        folder.write("fix.diff", run_session.git(work, "diff", "HEAD~1", "HEAD", "--", "*.py").stdout[-200000:])
        scores = stage2.score(work)
        results = scores.get("results", {})
        matched = [d for d in c.ALL if results.get(d, {}).get("ok")]
        before = set(first.get("matched_ids", []))
        summary = {"complete": bool(results), "starts": bool(results.get("contract", {}).get("ok")),
                   "matched_non_default": len([d for d in matched if d in c.NON_DEFAULT]),
                   "matched_default": len([d for d in matched if d in c.DEFAULTS]),
                   "matched_ids": matched,
                   "gained": sorted(set(matched) - before), "lost": sorted(before - set(matched)),
                   "by_kind": {k: len([d for d in matched if d[0] == k]) for k in "FASECD"},
                   "code_lines": stage2.code_lines(work), "boxed": scores.get("boxed")}
        folder.write("scores.json", scores)
        if summary["starts"]:
            j = stage2.judge(work, f"s2-{arm}-r{rep}-judge")
            folder.write("judge.json", j)
            summary["judge"] = {k: v for k, v in (j["scores"] or {}).items() if isinstance(v, (int, float))}
            calls.append({"cost_usd": j["cost_usd"], "wall_seconds": j["wall_seconds"]})
    except c.CapReached as e:
        summary.update(complete=False, stopped=str(e))
    shutil.copytree(work, folder.dir / "build", dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "*.pyc", "data", "outbox", "*.db", "*.sqlite*"))
    folder.write("calls.json", calls)
    summary.update(arm=arm, rep=rep, run=folder.name, source_run=first["run"], sessions=[session],
                   fix_cost_usd=round(session.get("cost_usd", 0), 4),
                   cost_usd=round(session.get("cost_usd", 0) + sum(r["cost_usd"] for r in calls), 4),
                   fix_seconds=session.get("wall_seconds"))
    folder.finish(summary)
    return summary


def pair(record, rep):
    first = build(record, rep)
    line = {k: first.get(k) for k in ("run", "matched_non_default", "cost_usd", "build_seconds", "stopped")}
    print("built", json.dumps(line), flush=True)
    if not first.get("complete"):
        return first, None
    second = fix(record, rep, first)
    print("fixed", json.dumps({k: second.get(k) for k in (
        "run", "matched_non_default", "gained", "lost", "cost_usd", "fix_seconds", "stopped")}), flush=True)
    return first, second


def main():
    if len(sys.argv) == 3:
        pair(sys.argv[1], int(sys.argv[2]))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    print(f"N6 started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}", flush=True)
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(pair, record, rep) for record in ("ceiling", "names") for rep in (1, 2, 3)]
        for j in jobs:
            try:
                j.result()
            except Exception as e:  # one failed pair must not stop the others
                print("FAILED", repr(e)[-600:], flush=True)
    print(f"N6 finished; spent ${c.spent():.2f}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
