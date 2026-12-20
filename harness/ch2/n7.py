#!/usr/bin/env python3
"""Experiment N7: after a weak build of a larger product, does a review with the record recover more
than a blind one?

usage: n7.py            run it (spends money), resuming from runs/N7/units.jsonl
       n7.py --smoke    the whole thing on fake models and fake checks, in a scratch folder (free)
       n7.py --report   rebuild runs/N7/results.json from the run folders

The product is `all3` (the sign-up service plus cabins, meals and trip costs), built by Haiku from the
full decision record (stage2's `ceiling` build with the builder changed). Three builds, and three arms
on a copy of each build as committed:
  fix      one Sonnet session reads the record and code and fixes what does not match (n6's prompt)
  blind    a Sonnet reviewer without the record writes findings; a new Haiku session fixes them
  record   the same, and the reviewer also reads the record
The reviewer works in a folder with no git history that holds only the code, the templates and the
request and contract files (record arm: plus DECISIONS.md), so nothing the builder wrote about the
record reaches a blind reviewer. REVIEW.md is removed before scoring and judging."""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

if "--smoke" in sys.argv:       # everything is assigned, not defaulted: nothing may reach the real ledger
    _tmp = Path(os.environ.get("BENCH_SMOKE_DIR") or tempfile.mkdtemp(prefix="n7-smoke-"))
    os.environ.update(BENCH_STUB="1", BENCH_NO_COMMIT="1", BENCH_PRIVATE=str(_tmp / "private"),
                      BENCH_LEDGER=str(_tmp / "private" / "spend.jsonl"), BENCH_RUNS_DIR=str(_tmp / "runs"),
                      BENCH_WORK=str(_tmp / "work"), BENCH_SCORE_RUNS="3")
    os.environ.pop("BENCH_STEPLOG", None)
else:
    os.environ.setdefault("BENCH_RUNS_DIR", str(ROOT / "runs" / "N7"))
    os.environ.setdefault("BENCH_WORK", str(Path.home() / "planning-bench-work" / "N7"))
os.environ.setdefault("BENCH_EXP", "N7")
os.environ.setdefault("BENCH_CAP", "30")
os.environ["BENCH_PRODUCT"] = "all3"
os.environ["BENCH_REQUEST_VARIANT"] = "1"      # as ticket_size.py gives an all3 ceiling build
os.environ["BENCH_JUDGE"] = "1"
sys.path.insert(0, str(HERE))

import common as c  # noqa: E402
import run_session  # noqa: E402
import stage2  # noqa: E402
import n6  # noqa: E402

BUILDER, FIXER, REVIEWER = "haiku", "sonnet", "sonnet"
REPS = (1, 2, 3)
REVIEW_BUDGET, REFIX_BUDGET, FIX_BUDGET = 3.0, 3.0, stage2.BUDGET
FIX_ARM_ESTIMATE = 3 * (3.0 + 0.8)             # three fix sessions and their judge reads
OUT = Path(os.environ["BENCH_RUNS_DIR"])
STATE = OUT / "units.jsonl"

_record = stage2.ceiling_record


def ceiling_record(text=None):
    """stage2 means to drop "what the tests cannot see", but looks only at `#` headings; the all3 record
    writes it as a bold line followed by one paragraph. Both go."""
    out = re.sub(r"(?m)^\*\*What the tests cannot see[^\n]*\*\*\n\n(?:[^\n]+\n)+\n?", "", _record(text))
    assert "tests cannot see" not in out
    return out.rstrip() + "\n"


stage2.ceiling_record = ceiling_record

FILES = "Read REQUEST.md, CONTRACT.md, BASE-CONTRACT.md and BASE-NOTES.md."
RECORD = n6.RECORD_IS["ceiling"]
START = "Another developer built the service in this folder. " + FILES + " "
# the baseline: n6's prompt, with the two base-service files named beside the request and contract
assert "Read REQUEST.md and CONTRACT.md." in n6.FIX
FIX = n6.FIX.replace("Read REQUEST.md and CONTRACT.md.", FILES).format(record=RECORD)
REVIEW = (START + "{record}You are reviewing it, not changing it. Read the code point by point and report each "
          "place where it does not do what the client wants, or would go wrong in use. Do not change any "
          "code. Write your findings to REVIEW.md as a numbered list, one finding per number, each saying "
          "where it is, what the code does now and what it should do instead. Report only what you are "
          "fairly sure of. You cannot ask the client anything.")
REFIX = (START + RECORD + "A reviewer read the code and listed what they found in REVIEW.md. Go through the "
         "findings one at a time and fix each one in the code. Change nothing that the findings do not "
         "touch; do not rewrite the service. Where a finding is mistaken or goes against what the client "
         "said, leave the code as it is. You cannot ask the client anything. When you finish, "
         "`python3 server.py` must still start the server as CONTRACT.md describes.")

_lock = threading.Lock()
_inflight = [0]


def when_room(fn):
    """Run fn (which reserves money before doing anything), waiting while our own other holds fill the cap."""
    while True:
        try:
            return fn()
        except c.CapReached:
            if not _inflight[0]:
                raise
            time.sleep(20)


def session(folder, work, label, prompt, model, budget):
    held = when_room(lambda: c.reserve(f"{folder.name}-{label}", budget))
    with _lock:
        _inflight[0] += 1
    try:
        out = folder.dir / "sessions" / f"{label}.json"
        out.parent.mkdir(exist_ok=True)
        try:
            rec = run_session.run_session(work, out, prompt, model, None, f"{budget:.2f}", label)
        except BaseException:
            held.settle(None)
            raise
        r = rec["result"] or {}
        cost = held.settle(r.get("total_cost_usd"))
    finally:
        with _lock:
            _inflight[0] -= 1
    return {"label": label, "model": model, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
            "cost_usd": cost, "missing_cost": held.missing, "turns": r.get("num_turns"), "stop": r.get("subtype"),
            "build_change": rec["build_change"], "allowance_usd": budget, "result_text": r.get("result") or ""}


def passed(scores):
    """The ids that pass, of the 96: the 50 domain checks and the 46 sign-up checks."""
    scripts = scores.get("scripts", {})
    return sorted([f"domain:{i}" for i, r in scripts.get("domain", {}).get("ids", {}).items() if r["matched"]]
                  + [f"base:{i}" for i, r in scripts.get("base", {}).get("ids", {}).items() if r["matched"]])


def total(scores):
    return sum(len(s.get("ids", {})) for s in scores.get("scripts", {}).values())


def lines_changed(work, since):
    added = removed = 0
    for row in run_session.git(work, "diff", "--numstat", since, "--", "*.py", "templates").stdout.splitlines():
        a, r = row.split("\t")[:2]
        added += int(a) if a.isdigit() else 0
        removed += int(r) if r.isdigit() else 0
    return {"added": added, "removed": removed}


def review_copy(source, dest, with_record):
    """Only what the reviewer may see: no history, no notes the builder wrote, the record only if asked."""
    dest.mkdir(parents=True)
    names = ["REQUEST.md", "CONTRACT.md", "BASE-CONTRACT.md", "BASE-NOTES.md"] + (["DECISIONS.md"] if with_record else [])
    for name in names:
        shutil.copy(source / name, dest / name)
    for p in sorted(source.rglob("*")):
        rel = p.relative_to(source)
        if (p.is_file() and not p.is_symlink() and (p.suffix == ".py" or rel.parts[0] == "templates")
                and not ({".git", "__pycache__", "data", "outbox"} & set(rel.parts))):
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, dest / rel)


def arm_run(arm, rep, first):
    """One arm on a copy of one build as committed."""
    source_work = stage2.WORK / first["run"]
    what = {"fix": "one Sonnet session reads the record and the code and fixes what does not match",
            "blind": "a Sonnet reviewer without the record writes findings; a new Haiku session fixes them",
            "record": "a Sonnet reviewer with the record writes findings; a new Haiku session fixes them"}[arm]
    prompts = ({"fix": FIX} if arm == "fix" else
               {"review": REVIEW.format(record=RECORD if arm == "record" else ""), "refix": REFIX})
    folder = c.RunFolder(f"s2-{arm}-r{rep}", f"""# N7: arm `{arm}`, repeat {rep}

Starts from the Haiku build of run `{first["run"]}` as that builder committed it: {what}.
`build/` is the code after, `change.diff` what changed, `scores.json` every hidden check, `judge.json`
a blind read by an Opus judge, `REVIEW.md` the reviewer's findings (review arms).
""", {"experiment": "N7", "arm": arm, "rep": rep, "source_run": first["run"], "builder_model": BUILDER,
      "reviewer_model": None if arm == "fix" else REVIEWER, "fix_model": FIXER if arm == "fix" else BUILDER,
      "judge_model": stage2.JUDGE, "prompts": prompts, "judge_prompt": stage2.RUBRIC,
      "session_budgets_usd": {"fix": FIX_BUDGET} if arm == "fix" else {"review": REVIEW_BUDGET, "refix": REFIX_BUDGET}})
    work = stage2.WORK / folder.name
    subprocess.run(["git", "clone", "-q", str(source_work), str(work)], check=True)
    start = run_session.git(work, "rev-parse", "HEAD").stdout.strip()
    sessions, summary, judge_cost = [], {}, 0
    try:
        if arm == "fix":
            sessions.append(session(folder, work, "fix", FIX, FIXER, FIX_BUDGET))
        else:
            reviewing = stage2.WORK / f"{folder.name}-reviewer"
            review_copy(work, reviewing, arm == "record")
            sessions.append(session(folder, reviewing, "review", prompts["review"], REVIEWER, REVIEW_BUDGET))
            found = reviewing / "REVIEW.md"
            text = found.read_text() if found.exists() else sessions[-1]["result_text"]
            summary["review_from"] = "REVIEW.md" if found.exists() else "the reviewer's final reply"
            summary["review_words"] = len(text.split())
            folder.write("REVIEW.md", text)
            (work / "REVIEW.md").write_text(text)
            sessions.append(session(folder, work, "refix", REFIX, BUILDER, REFIX_BUDGET))
            (work / "REVIEW.md").unlink(missing_ok=True)
        scores = stage2.score(work, steplog=c.StepLog(folder.dir))
        folder.write("scores.json", scores)
        folder.write("change.diff", run_session.git(work, "diff", start, "--", "*.py", "templates").stdout[-300000:])
        before, after = set(first["passed_ids"]), set(passed(scores))
        summary.update(checks=total(scores), passed=len(after), passed_ids=sorted(after),
                       recovered=sorted(after - before), broken=sorted(before - after),
                       infra={k: v["infra"] for k, v in scores.get("scripts", {}).items()},
                       flips={k: v["flips"] for k, v in scores.get("scripts", {}).items()},
                       lines=lines_changed(work, start), code_lines=stage2.code_lines(work),
                       starts=bool(after))
        if summary["starts"]:
            j = when_room(lambda: stage2.judge(work, f"{folder.name}-judge"))
            folder.write("judge.json", j)
            summary["judge"] = {k: v for k, v in (j["scores"] or {}).items() if isinstance(v, (int, float))}
            judge_cost = j["cost_usd"]
        summary["complete"] = summary["checks"] > 0
    except c.CapReached as e:
        summary.update(complete=False, stopped=str(e))
    shutil.copytree(work, folder.dir / "build", dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "*.pyc", "data", "outbox", "*.db", "*.sqlite*"))
    for s in sessions:
        s.pop("result_text")
    summary.update(arm=arm, rep=rep, run=folder.name, source_run=first["run"], sessions=sessions,
                   judge_cost_usd=round(judge_cost, 4),
                   cost_usd=round(sum(s["cost_usd"] for s in sessions), 4))     # without the judge
    folder.finish(summary)
    return summary


def build(rep):
    """stage2's ceiling build of all3 with one change, the builder: Haiku."""
    stage2.BUILDER = BUILDER
    s = stage2.run("ceiling_haiku", rep, extra={
        "kind": "ceiling", "what": "N7: the `all3` ceiling build with one change, the builder is Haiku."})
    folder = c.RUNS / s["run"]
    scores = json.loads((folder / "scores.json").read_text())
    judge = json.loads((folder / "judge.json").read_text()) if (folder / "judge.json").exists() else {}
    ids = passed(scores)
    return {**s, "arm": "build", "checks": total(scores), "passed": len(ids), "passed_ids": ids,
            "infra": {k: v["infra"] for k, v in scores.get("scripts", {}).items()},
            "judge_cost_usd": judge.get("cost_usd", 0), "cost_usd": s["build_cost_usd"]}


def units():
    if not STATE.exists():
        return {}
    return {(r["arm"], r["rep"]): r for r in map(json.loads, STATE.read_text().splitlines())}


def keep(row):
    with _lock:
        OUT.mkdir(parents=True, exist_ok=True)
        with open(STATE, "a") as f:
            f.write(json.dumps(row).replace(str(Path.home()), "~") + "\n")
    print(json.dumps({k: row.get(k) for k in ("arm", "rep", "run", "passed", "checks", "cost_usd", "judge_cost_usd",
                                              "stopped")} | {"recovered": len(row.get("recovered", [])),
                                                             "broken": len(row.get("broken", [])),
                                                             "spent": round(c.spent(), 2),
                                                             "load": c.load_average()}), flush=True)


def together(jobs):
    """Run (arm, rep, function) jobs three at a time, skipping the ones already kept."""
    done = units()
    with ThreadPoolExecutor(3) as pool:
        futures = [(a, r, pool.submit(lambda f=f: keep(f()))) for a, r, f in jobs if (a, r) not in done]
        for arm, rep, fut in futures:
            try:
                fut.result()
            except Exception as e:  # one failed unit must not stop the others
                print(f"FAILED {arm} {rep}: {e!r}"[-900:], flush=True)


def report():
    done = units()
    arms = {}
    for name in ("build", "fix", "blind", "record"):
        rows = [done[(name, r)] for r in REPS if (name, r) in done]
        arms[name] = [{k: v for k, v in r.items() if k in (
            "rep", "run", "complete", "checks", "passed", "recovered", "broken", "judge", "lines", "code_lines",
            "cost_usd", "judge_cost_usd", "infra", "flips", "review_words", "review_from", "stopped")} for r in rows]
    out = {"experiment": "N7", "cap_usd": c.CAP, "spent_usd": round(c.spent(), 4), "arms": arms}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(out, indent=1).replace(str(Path.home()), "~"))
    return out


def main():
    if "--report" in sys.argv:
        print(json.dumps(report(), indent=1))
        return 0
    if not c.STUB:
        subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    print(f"N7 started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}", flush=True)
    together([("build", r, lambda r=r: build(r)) for r in REPS])
    done = units()
    builds = [done.get(("build", r)) for r in REPS]
    if not all(b and b["checks"] == 96 for b in builds) and not c.STUB:
        print("STOP: not all three builds were scored on 96 checks; look before going on", flush=True)
        report()
        return 1
    failures = sum(b["checks"] - b["passed"] for b in builds) / 3
    print(f"builds fail {failures:.1f} of {builds[0]['checks']} on average", flush=True)
    # fake builds fail at random, so a smoke run stops only when a test names a threshold
    limit = float(os.environ.get("BENCH_SMOKE_STOP", -1)) if c.STUB else 2
    if failures <= limit:
        print("STOP (stop rule): the builds fail 2 or fewer on average", flush=True)
        report()
        return 0
    together([(arm, r, lambda arm=arm, r=r: arm_run(arm, r, done[("build", r)]))
              for r in REPS for arm in ("blind", "record")])
    started = any(("fix", r) in units() for r in REPS)
    if not started and c.spent() + FIX_ARM_ESTIMATE > c.CAP:
        print(f"arm `fix` not run: spent ${c.spent():.2f}, the arm needs about ${FIX_ARM_ESTIMATE:.2f}", flush=True)
    else:
        together([("fix", r, lambda r=r: arm_run("fix", r, done[("build", r)])) for r in REPS])
    report()
    print(f"N7 finished; spent ${c.spent():.2f}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
