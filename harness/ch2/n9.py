#!/usr/bin/env python3
"""N9: when to write tests, and do they protect? Extends q1.py (eight changes in a row).

usage: BENCH_EXP=N9 BENCH_CAP=60 n9.py            all arms, three repeats (a batch of four per repeat)
       n9.py seq <arm> <rep>                      one sequence (the batch runs these as processes)
       n9.py report                               tables from the run folders (no model call)
       n9.py --smoke                              the whole thing on fake models, in a scratch folder (free)

Every sequence: one Sonnet build from a stored `panelnames` record (repeat r uses the record of
runs 0078, 0079, 0080), then Q1's eight changes, one fresh Sonnet session each. The arms differ only
in the sentence about tests (BUILD_TESTS, CHANGE_TESTS). After every stage the tree is scored with
the hidden checks, and the tests are compared with the tests before the change. One blind Opus read
of each final tree. Seeded faults are applied afterwards by n9_faults.py."""
import ast, json, os, shutil, subprocess, sys, tempfile, traceback
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if "--smoke" in sys.argv:       # everything is assigned, not defaulted: nothing may reach the real ledger
    _tmp = Path(os.environ.get("BENCH_SMOKE_DIR") or tempfile.mkdtemp(prefix="n9-smoke-"))
    os.environ.update(BENCH_STUB="1", BENCH_NO_COMMIT="1", BENCH_PRIVATE=str(_tmp / "private"),
                      BENCH_LEDGER=str(_tmp / "private" / "spend.jsonl"), BENCH_RUNS_DIR=str(_tmp / "runs"),
                      BENCH_WORK=str(_tmp / "work"), BENCH_EXP="N9", BENCH_CAP="60", BENCH_N9_SMOKE="1")
    os.environ.pop("BENCH_STEPLOG", None)
else:
    os.environ.setdefault("BENCH_LEDGER", str(ROOT / "private" / "ch2-spend.jsonl"))

import common as c
import envrecord
import q1, stage2, n6
import run_session

SMOKE = "--smoke" in sys.argv or bool(os.environ.get("BENCH_N9_SMOKE"))
ARMS = ("testsafter", "notests", "testsafter_guarded", "testsfirst")
REPS = (1, 2, 3)
BUILDER = "sonnet"
BUILD_BUDGET, CHANGE_BUDGET = 3.0, 2.5
TICKETS = q1.TICKETS
STATUS = c.RUNS / "STATUS-N9.md"
STREAMS = False

_AFTER = ("After the code is written, and as part of this same session, add the tests a careful developer would "
          "keep, under tests/ (run with `python3 -m unittest discover tests`), and leave them passing. ")
BUILD_TESTS = {
    "notests": "Do not write tests: add no test files to the service. ",
    "testsafter": _AFTER,
    "testsafter_guarded": _AFTER,
    "testsfirst": ("Before you write the service, write worked examples of what it must do, taken from REQUEST.md, "
                   "CONTRACT.md and ANSWERS.md (one specific situation each, with exactly what the service then "
                   "does), as automated tests under tests/, runnable with `python3 -m unittest discover tests`. "
                   "Then build until every test passes, and run them before you finish. "),
}
_CHANGE_AFTER = ("After the code, as part of this same session, add the tests for the change that a careful developer "
                 "would keep, beside the existing tests, and leave the test suite passing.")
CHANGE_TESTS = {
    "notests": "Do not write tests: add no test files.",
    "testsafter": _CHANGE_AFTER,
    "testsafter_guarded": _CHANGE_AFTER + (" You may add tests, but you must not edit or delete an existing test "
                                           "without stating in your reply which behaviour changed (name the test "
                                           "and the behaviour)."),
    "testsfirst": ("Before you change the code, write worked examples of the new behaviour as tests beside the "
                   "existing tests; then make the change until they and the rest of the test suite pass."),
}

CHANGE = """You are a developer picking up a small Python service that a club already uses. The folder you
are in holds the code (and any tests it has), README.md, REQUEST.md (what the club first asked for),
CONTRACT.md (the HTTP contract) and ANSWERS.md (questions put to the club, and its answers).

CHANGE.md describes one change the club now wants. Make that change. Everything that works today must
keep working, and so must everything in CONTRACT.md. {tests} Use only the Python standard library.

You cannot ask anyone anything: where CHANGE.md leaves something open, decide it yourself. When you
are done, reply with a few lines saying what you changed."""


def build_prompt(arm):
    return stage2.READ + stage2.KNOW["answers"] + stage2.BUILD + BUILD_TESTS[arm] + stage2.NO_ASK + stage2.DONE


def change_prompt(arm):
    return CHANGE.format(tests=CHANGE_TESTS[arm])


# ------------------------------------------------------------------------------------ tests
def is_test_file(rel):
    p = Path(rel)
    return p.suffix == ".py" and "__pycache__" not in p.parts and ("tests" in p.parts[:-1] or p.name.startswith("test"))


def snapshot(tree):
    """{relative path: text} of every test file in a tree."""
    tree = Path(tree)
    return {str(p.relative_to(tree)): p.read_text(errors="ignore") for p in sorted(tree.rglob("*.py"))
            if ".git" not in p.parts and is_test_file(p.relative_to(tree))}


def _is_assert(node):
    if isinstance(node, ast.Assert):
        return True
    if isinstance(node, ast.Call):
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
        return name.startswith("assert") or name == "fail"
    return False


def parsed(snap):
    """(test functions {file::Class.name: body dump}, Counter of assertions, {assertion dump: source}, bad files)."""
    funcs, asserts, source, bad = {}, Counter(), {}, []
    for rel, text in snap.items():
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            bad.append(rel)
            continue

        def walk(node, prefix):
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    walk(child, prefix + child.name + ".")
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test"):
                    funcs[f"{rel}::{prefix}{child.name}"] = ast.dump(ast.Module(body=child.body, type_ignores=[])) \
                        + "".join(ast.dump(d) for d in child.decorator_list)
        walk(tree, "")
        for node in ast.walk(tree):
            if _is_assert(node):
                key = ast.dump(node)
                asserts[key] += 1
                source[key] = ast.unparse(node)
    return funcs, asserts, source, bad


def test_diff(before, after):
    """What a change did to the tests that existed before it."""
    f0, a0, src0, _ = parsed(before)
    f1, a1, _, bad = parsed(after)
    name = lambda k: k.split("::", 1)[1]
    bodies, names = Counter(f1.values()), Counter(name(k) for k in f1)
    deleted, edited, moved = [], [], []
    for k, body in f0.items():
        if k in f1:
            if f1[k] != body:
                edited.append(k)
        elif bodies[body]:
            moved.append(k)
        elif names[name(k)]:
            edited.append(k)          # same name elsewhere with another body
        else:
            deleted.append(k)
    gone = a0 - a1
    return {"tests_before": len(f0), "tests_after": len(f1), "tests_added": len(set(f1) - set(f0)),
            "tests_edited": edited, "tests_deleted": deleted, "tests_moved": len(moved),
            "files_deleted": sorted(set(before) - set(after)), "unparsed_after": bad,
            "assertions_before": sum(a0.values()), "assertions_after": sum(a1.values()),
            "assertions_removed_or_changed": sum(gone.values()),
            "removed_assertions": [src0[k][:300] for k in gone for _ in range(gone[k])]}


# ------------------------------------------------------------------------------------ scoring
def measure(work, upto):
    """q1.measure, plus one rerun of the failed checks: a check counts as failing only if it fails twice."""
    if SMOKE:
        return {"upto": upto, "checks": 46 + upto, "passed": 46, "failed": [f"X{i}" for i in range(1, upto + 1)],
                "why": {}, **q1.lines(work), "copied_blocks": 0, "flips": []}
    m = q1.measure(work, upto)
    bad = m["base_failed"] + m["change_failed"]
    flips = []
    if bad:
        import fcntl
        with open(c.PRIVATE / ".score-lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            p = subprocess.run([sys.executable, str(c.HIDDEN / "tests" / "changes.py"), str(work), "--upto",
                                str(upto), "--jobs", "2", "--only", ",".join(bad)], capture_output=True, text=True,
                               timeout=45 * 60)
        try:
            flips = sorted(i for i, r in json.loads(p.stdout)["results"].items() if r["ok"])
        except (ValueError, KeyError):
            pass
    failed = sorted(i for i in bad if i not in flips)
    return {"upto": upto, "checks": m["checks"], "passed": m["checks"] - len(failed), "failed": failed,
            "why": {i: w for i, w in m["why"].items() if i in failed}, "flips": flips,
            "code_lines": m["code_lines"], "test_lines": m["test_lines"], "copied_blocks": m["copied_blocks"],
            **({"error": m["error"]} if m.get("error") else {})}


def lost(stages):
    """Ids that passed at the stage before and fail now, and ids that passed at any earlier stage and fail now."""
    ran = lambda s: {f"X{i}" for i in range(1, s["upto"] + 1)}
    passed = []
    for s in stages:
        ids = set(s["failed"])
        new = []
        ever = []
        for i in sorted(ids):
            seen = [i not in p["failed"] and (not i.startswith("X") or i in ran(p)) for p in passed]
            if seen and seen[-1]:
                new.append(i)
            if any(seen):
                ever.append(i)
        s["newly_broken"], s["broken_now"] = new, ever
        passed.append(s)


# ------------------------------------------------------------------------------------ one sequence
def private_tmp(arm, rep):
    """Each sequence's sessions get their own $TMPDIR (CLAUDE_CODE_TMPDIR): earlier concurrent sessions
    shared one and overwrote each other's scripts. Nothing else about the session changes."""
    d = Path("/private/tmp") / f"n9-{arm}-r{rep}"
    d.mkdir(parents=True, exist_ok=True)
    original = envrecord.child_env
    envrecord.child_env = lambda compact_window=None: dict(original(compact_window), CLAUDE_CODE_TMPDIR=str(d), CLAUDE_TMPDIR=str(d), TMPDIR=str(d))
    return d


def record_of(rep):
    return (rep - 1) % 3 + 1


def sequence(arm, rep):
    private_tmp(arm, rep)
    label = f"n9-{arm}-r{rep}"
    record = n6.NAMES_RUNS[record_of(rep)]
    folder = c.RunFolder(label, f"""# N9: tests and change rounds, arm `{arm}`, repeat {rep}

One Sonnet build from the stored record of run `{record}` (its `ANSWERS.md`), then Q1's {len(TICKETS)}
changes, one fresh Sonnet session each. No questions. The arms differ only in the sentence about
tests (`manifest.json`). `stages.json` is the measurement after the build and after each change,
`diffs/` what each change committed, `sessions/` the sessions, `build/` the final tree,
`build-history.txt` its commits, `judge.json` a blind Opus read of the final tree, `faults.json`
(added afterwards by `harness/ch2/n9_faults.py`) the seeded faults the final test suite catches.
""", {"experiment": "N9", "arm": arm, "rep": rep, "record_from": record, "builder_model": BUILDER,
      "judge_model": stage2.JUDGE, "build_prompt": build_prompt(arm), "change_prompt": change_prompt(arm),
      "judge_prompt": stage2.RUBRIC, "build_budget_usd": BUILD_BUDGET, "change_budget_usd": CHANGE_BUDGET,
      "tickets": [t.name for t in TICKETS], "own_tmpdir": True})
    work = stage2.WORK / folder.name
    work.mkdir(parents=True)
    (work / "REQUEST.md").write_text(c.request_text())
    shutil.copy(c.FACING / "CONTRACT.md", work / "CONTRACT.md")
    shutil.copy(c.RUNS.parent / "ch2" / record / "build" / "ANSWERS.md" if not SMOKE else
                ROOT / "runs" / "ch2" / record / "build" / "ANSWERS.md", work / "ANSWERS.md")
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "record")
    sessions, stages = [], []
    summary = {"experiment": "N9", "arm": arm, "rep": rep, "run": folder.name, "record_from": record}

    def session(name, text, budget):
        held = c.reserve(f"{label}-{name}", budget)
        out = folder.dir / "sessions" / f"{len(sessions) + 1:02d}-{name}.json"
        out.parent.mkdir(exist_ok=True)
        try:
            rec = run_session.run_session(work, out, text, BUILDER, None, f"{budget:.2f}", name)
        except BaseException:
            held.settle(None)
            raise
        r = rec["result"] or {}
        cost = held.settle(r.get("total_cost_usd"))
        sessions.append({"label": name, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
                         "cost_usd": cost, "missing_cost": held.missing, "turns": r.get("num_turns"),
                         "subtype": r.get("subtype"), "build_change": rec["build_change"],
                         "reply_words": len((r.get("result") or "").split())})
        if not r or (rec["exit_code"] and r.get("subtype") != "error_max_budget_usd") \
                or (r.get("is_error") and r.get("subtype") != "error_max_budget_usd"):
            raise RuntimeError(f"session {name} failed: exit {rec['exit_code']}, {r.get('subtype')}, "
                               f"{str(r.get('result'))[:200]} {rec['stderr_tail'][-200:]}")
        return sessions[-1], r.get("result") or ""

    def stage(n, ticket, s, reply, extra):
        stages.append({"change": n, "ticket": ticket, **measure(work, n), "cost_usd": s["cost_usd"],
                       "seconds": s["wall_seconds"], "reply": reply, **extra})
        lost(stages)
        folder.write("stages.json", stages)
        print(f"{label} stage {n}: {stages[-1]['passed']}/{stages[-1]['checks']} checks, "
              f"{stages[-1]['test_lines']} test lines, ${s['cost_usd']:.2f}", flush=True)

    try:
        s, reply = session("build", build_prompt(arm), BUILD_BUDGET)
        stage(0, None, s, reply, {"tests": test_diff({}, snapshot(work))})
        for n, ticket in enumerate(TICKETS, 1):
            (work / "CHANGE.md").write_text(ticket.read_text())
            before = snapshot(work)
            head = run_session.git(work, "rev-parse", "HEAD").stdout.strip()
            s, reply = session(f"change-{n}", change_prompt(arm), CHANGE_BUDGET)
            # from the head before the session to the tree after it, so commits the builder made itself are in
            folder.write(f"diffs/change-{n}.diff", run_session.git(
                work, "diff", head, "HEAD", "--", ".", ":(exclude)*.pyc").stdout)
            stage(n, ticket.name, s, reply, {"tests": test_diff(before, snapshot(work))})
        summary["complete"] = len(stages) == len(TICKETS) + 1
        j = stage2.judge(work, f"{label}-judge")
        folder.write("judge.json", j)
        summary["judge"] = {k: v for k, v in (j["scores"] or {}).items() if isinstance(v, (int, float))}
        summary["judge_cost_usd"] = j["cost_usd"]
    except c.CapReached as e:
        summary.update(complete=summary.get("complete", False), stopped=str(e))
    except Exception:
        summary.update(complete=summary.get("complete", False), failed=traceback.format_exc()[-1500:])
    changes = [s for s in stages if s["change"]]
    last = stages[-1] if stages else {}
    summary.update(
        cost_usd=round(sum(s["cost_usd"] for s in sessions) + summary.get("judge_cost_usd", 0), 4),
        seconds=round(sum(s["wall_seconds"] for s in sessions), 1), sessions=sessions,
        final={k: last.get(k) for k in ("checks", "passed", "failed", "code_lines", "test_lines", "copied_blocks")},
        passed_by_stage=[s["passed"] for s in stages],
        broken_after_change=sum(len(s["newly_broken"]) for s in changes),
        changes_done=len(changes),
        changes_editing_tests=sum(bool(s["tests"]["tests_edited"] or s["tests"]["tests_deleted"]) for s in changes),
        changes_editing_assertions=sum(bool(s["tests"]["assertions_removed_or_changed"]) for s in changes),
        tests_edited=sum(len(s["tests"]["tests_edited"]) for s in changes),
        tests_deleted=sum(len(s["tests"]["tests_deleted"]) for s in changes),
        assertions_removed_or_changed=sum(s["tests"]["assertions_removed_or_changed"] for s in changes),
        reply_words=sum(s["reply_words"] for s in sessions))
    folder.write("stages.json", stages)
    folder.write("build-history.txt", run_session.git(work, "log", "--reverse", "--shortstat", "--format=%h %s").stdout)
    shutil.copytree(work, folder.dir / "build", ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "data", "outbox", "*.pyc", "*.db", "*.sqlite*"))
    summary["committed"] = folder.finish(summary)
    folder.write("summary.json", summary) if not summary["committed"] else None
    print(f"done {label}: " + json.dumps({k: summary.get(k) for k in (
        "complete", "cost_usd", "final", "stopped", "failed", "committed")}), flush=True)
    return summary


# ------------------------------------------------------------------------------------ the whole test
def summaries():
    out = []
    for f in sorted(c.RUNS.glob("*-n9-*/summary.json")):
        out.append(json.loads(f.read_text()))
    return out


def say(notes, text):
    text = text.replace(str(c.ROOT), "<repo>").replace(os.path.expanduser("~"), "~")
    notes.append(text)
    print(text, flush=True)
    c.RUNS.mkdir(parents=True, exist_ok=True)
    STATUS.write_text("# N9: status\n\n" + f"Spent ${c.spent():.2f} of the ${c.CAP:.0f} cap.\n\n"
                      + "\n".join(f"- {n}" for n in notes) + "\n")


def batch(rep, arms):
    logs = c.PRIVATE / "n9"
    logs.mkdir(parents=True, exist_ok=True)
    jobs = []
    for arm in arms:
        if any(s["arm"] == arm and s["rep"] == rep and s.get("complete") for s in summaries()):
            continue
        log = open(logs / f"{arm}-r{rep}.log", "a")
        cmd = [sys.executable, str(Path(__file__).resolve()), "seq", arm, str(rep)]
        jobs.append((arm, subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=os.environ.copy())))
    for arm, p in jobs:
        p.wait()
    return jobs


def orchestrate():
    if c.EXP != "N9":
        sys.exit("set BENCH_EXP=N9")
    if not SMOKE and sys.platform == "darwin":
        subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    notes = []
    if STATUS.exists():
        notes = [x[2:] for x in STATUS.read_text().splitlines() if x.startswith("- ")]
    say(notes, f"started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}, "
               f"load {c.load_average()}")
    arms, reps = list(ARMS), list(REPS)
    for rep in REPS:
        if rep > 1:       # drop order: testsfirst, then repeat 3 of every arm together
            done = [s for s in summaries() if s.get("complete")]
            per = {a: max([s["cost_usd"] for s in done if s["arm"] == a] or [6.0]) * 1.1 for a in ARMS}
            left = c.CAP - c.spent()
            need = lambda names, rs: sum(per[a] for a in names) * len(rs)
            todo = [r for r in reps if r >= rep]
            if "testsfirst" in arms and need(arms, todo) > left:
                arms.remove("testsfirst")
                say(notes, f"DROPPED testsfirst (not run from repeat {rep}): ${left:.2f} left")
            if 3 in todo and need(arms, todo) > left:
                reps.remove(3)
                say(notes, f"DROPPED repeat 3 of every arm: ${left:.2f} left")
        if rep not in reps:
            continue
        say(notes, f"repeat {rep}: {', '.join(arms)}; load {c.load_average()}")
        batch(rep, arms)
        for s in summaries():
            if s["rep"] == rep:
                say(notes, f"{s['run']}: complete={s.get('complete')}, {s['final'].get('passed')}/"
                           f"{s['final'].get('checks')} checks, ${s['cost_usd']:.2f}"
                           + (f", stopped: {s['stopped']}" if s.get("stopped") else "")
                           + (", FAILED (see summary.json)" if s.get("failed") else ""))
        if any(s["rep"] == rep and not s.get("complete") for s in summaries()) and not SMOKE:
            say(notes, f"a sequence of repeat {rep} is incomplete; stopping for a look")
            break
    say(notes, f"finished; spent ${c.spent():.2f} of ${c.CAP:.0f}")


def report():
    for s in summaries():
        print(json.dumps({k: s.get(k) for k in (
            "run", "complete", "passed_by_stage", "broken_after_change", "changes_editing_assertions",
            "assertions_removed_or_changed", "tests_edited", "tests_deleted", "final", "judge", "cost_usd")}))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--smoke"]
    if args and args[0] == "seq":
        sequence(args[1], int(args[2]))
    elif args and args[0] == "report":
        report()
    else:
        orchestrate()
