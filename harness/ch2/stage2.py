#!/usr/bin/env python3
"""Stage 2: a builder builds the service from what its arm knows; the hidden checks score it.

usage: stage2.py <floor|ceiling|while|one|checklist|five|panel> <rep> [stage-1 run folder name]

The builder (Sonnet, sandboxed to its build folder, no web) and its instructions are the same in
every arm. Only the files beside the request differ:
  floor     nothing more; may not ask
  ceiling   DECISIONS.md, the person's full decision record
  one/checklist/five/panel   ANSWERS.md, the fixed stage 1 transcript for that arm
  while     nothing more, but may ask at any point by writing QUESTIONS.md
No arm sees a test or a test result. After the build, an Opus judge reads the code blind."""
import fcntl, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
import common as c
import answerer
import run_session

BUILDER = "sonnet"
JUDGE = "opus"
BUDGET = 6.0           # dollars per builder session
run_session.TIMEOUT = 60 * 60
WORK = Path(os.environ.get("BENCH_WORK", Path.home() / "planning-bench-work" / c.RUNS.name))
ASK_LIMIT = 55         # the same limit on the person's time as stage 1 (40 + 15)
ASK_ROUNDS = 6

READ = "Read REQUEST.md and CONTRACT.md. "
KNOW = {
    "floor": "",
    "ceiling": "DECISIONS.md is the client's own full record of what they want, decision by decision; build exactly that. ",
    "answers": "ANSWERS.md holds the questions already put to the client and the client's answers; build what the client wants. ",
    "while": "",
}
NO_ASK = "You cannot ask the client anything more: where what you have is silent, decide yourself. "
MAY_ASK = ("You may put questions to the client at any point, before or during the build, as often as you "
           "find you need to: write them as a numbered list in QUESTIONS.md, one question per number, and "
           "end your turn. You will be started again with the answers added to ANSWERS.md. The client "
           f"answers at most {ASK_LIMIT} questions in all. Where you choose not to ask, decide yourself. ")
BUILD = ("Build the service the request describes, as a product the client would be glad to own: correct, "
         "and clean enough that another volunteer could maintain it. ")
DONE = "When you finish, `python3 server.py` must start the server as CONTRACT.md describes."
AFTER = ("The client's answers are in ANSWERS.md and QUESTIONS.md has been cleared. Carry on. You may ask "
         "again the same way if you need to. " + DONE)

RUBRIC = """You are reviewing a small Python service another developer wrote. The folder you are in holds the
code, REQUEST.md (what the client asked for) and CONTRACT.md (the HTTP contract). Read the code
properly before you judge: use Read, Glob and Grep. Do not run anything.

Score each of these from 1 (poor) to 5 (excellent), judging the code as written, not its features:

- rules_apart: are the club's rules (who gets a place, waiting, reminders, who may do what) kept apart
  from HTTP handling and from storage, so that a rule can be read and changed in one place?
- domain_words: do the names in the code use the club's own words (trip, place, booking, waiting,
  organiser, member) consistently, with one word per idea?
- small_parts: are functions and modules small, each doing one thing, without long branching handlers
  or copied blocks?
- maintainable: could a volunteer who did not write it find where to make a typical change (a new
  kind of email, a changed rule) and make it safely?

Reply with only a JSON object:
{"rules_apart": n, "domain_words": n, "small_parts": n, "maintainable": n,
 "reasons": {"rules_apart": "...", "domain_words": "...", "small_parts": "...", "maintainable": "..."},
 "worst_thing": "...", "best_thing": "..."}
Each reason is one or two sentences and names a file."""

RUBRIC = c.reword(RUBRIC, [
    ("club's rules (who gets a place, waiting, reminders, who may do what)", c.SPEC.get("rules_words", "")),
    ("the club's own words (trip, place, booking, waiting,\n  organiser, member)", "the client's own words (" + c.SPEC.get("domain_words", "") + ")"),
    ('(a new\n  kind of email, a changed rule)', "(" + c.SPEC.get("typical_change", "") + ")")])


def ceiling_record():
    """The decision record as the ceiling builder gets it: no banner, no notes on where it came from."""
    text = (c.HIDDEN / "DECISIONS.md").read_text()
    text = re.sub(r"\*\*Draft for the experimenter.*?\*\*\n", "", text, flags=re.S)
    text = re.sub(r"## Where these came from.*?(?=## Clarifications)", "", text, flags=re.S)
    text = re.sub(r"## What the tests cannot see.*", "", text, flags=re.S)
    return text.replace("Source is kept so results can be\nsplit by where a decision came from.", "")


def questions_in(text):
    found = re.findall(r"^\s*\d+[.)]\s+(.+(?:\n(?!\s*\d+[.)]\s)(?!\s*$).+)*)", text, flags=re.M)
    if not found:
        found = [x.strip("-* ") for x in text.splitlines() if x.strip().endswith("?")]
    return [" ".join(q.split()) for q in found if q.strip()]


def code_lines(folder):
    return sum(len(p.read_text(errors="ignore").splitlines()) for p in folder.rglob("*.py")
               if "__pycache__" not in p.parts)


def checks(build, *extra):
    out = subprocess.run([sys.executable, str(c.HIDDEN / "tests" / "checks.py"), str(build), *extra],
                         capture_output=True, text=True, timeout=45 * 60)
    try:
        return json.loads(out.stdout)
    except ValueError:
        return {"results": {}, "error": (out.stdout + out.stderr)[-2000:]}


def score(build):
    """Run the hidden checks, one build at a time. A check that failed only because the server
    was slow to start on a busy machine is run once more, two at a time."""
    c.PRIVATE.mkdir(exist_ok=True)
    with open(c.PRIVATE / ".score-lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        first = checks(build)
        slow = [i for i, r in first.get("results", {}).items()
                if not r["ok"] and r["why"].startswith("the server did not start")]
        if slow:
            again = checks(build, "--only", ",".join(slow), "--jobs", "2")
            first["results"].update(again.get("results", {}))
            first["run_again"] = slow
            first["passed"] = sorted(i for i, r in first["results"].items() if r["ok"])
            first["failed"] = sorted(i for i, r in first["results"].items() if not r["ok"])
    return first


def judge(build, what):
    """Blind read: a copy with no history, no answers and no decision record."""
    c.room(1.5)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "service"
        shutil.copytree(build, copy, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "ANSWERS.md", "CASES.md", "QUESTIONS.md", "DECISIONS.md", "data", "outbox", "*.pyc"))
        cmd = ["claude", "-p", RUBRIC, "--model", JUDGE, "--restricted", "--tools", "Read,Glob,Grep",
               "--settings", str(c.SETTINGS), "--strict-mcp-config", "--disable-slash-commands",
               "--permission-prompts", "none", "--max-budget-usd", "2", "--output-format", "json", "--effort", run_session.effort_for(JUDGE)]
        code, result, err, wall = run_session.claude(cmd, str(copy))
    environment = c.envrecord.claude_block(cmd, result)
    result = result or {}
    c.charge(what, result.get("total_cost_usd"))
    value = c.json_in(result.get("result") or "", "{")
    return {"environment": environment, "scores": value, "cost_usd": result.get("total_cost_usd") or 0, "wall_seconds": wall,
            "exit_code": code, "text": result.get("result") or ""}


def outcomes(results, asked):
    table = {}
    for d in c.ALL:
        ok = bool(results.get(d, {}).get("ok"))
        table[d] = ("asked" if d in asked else "not asked") + (", matched" if ok else ", missed")
    return table


def run(arm, rep, source=None, with_judge=True, extra=None):
    """extra (used by close.py) changes one thing about an `answers` build:
    {"what": text for the README, "prepare": fn(rows, calls, label) -> (rows, {file: text}, record),
     "know": a sentence added to the builder's instructions, "after": a prompt for one more session,
     "kind": what the builder knows at the start, when the arm's name does not say,
     "between": fn(work, rows, calls, label) -> (rows, {file: text}, record, prompt) run after the
     build; the prompt goes to the same builder as one more session}."""
    extra = extra or {}
    kind = extra.get("kind") or (arm if arm in ("floor", "ceiling", "while") else "answers")
    c.room(BUDGET if kind != "while" else BUDGET * 2)
    asked, rows = set(), []
    if kind == "answers":
        src = c.RUNS / source
        rows = json.loads((src / "rows.json").read_text())
        asked = {i for r in rows for i in r["revealed"]}
    if kind == "ceiling":
        asked = set(c.ALL)
    prompt = READ + KNOW[kind] + BUILD + (MAY_ASK if kind == "while" else extra.get("know", "") + NO_ASK) + DONE
    folder = c.RunFolder(f"s2-{arm}-r{rep}", f"""# Stage 2: build, arm `{arm}`, repeat {rep}

What the builder knew: {"the request only, no questions allowed" if kind == "floor" else
"the request and the full decision record" if kind == "ceiling" else
"the request; it could ask the person at any point while building" if kind == "while" else
"the request and the stage 1 transcript in `runs/ch2/" + source + "`"}.{" " + extra["what"] if extra.get("what") else ""}
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
""", {"stage": 2, "arm": arm, "rep": rep, "source_run": source, "builder_model": BUILDER,
      "judge_model": JUDGE, "prompt": prompt, "after_answers_prompt": AFTER if kind == "while" else None,
      "judge_prompt": RUBRIC, "session_budget_usd": BUDGET,
      "extra": {k: v for k, v in extra.items() if isinstance(v, str)}})
    work = WORK / folder.name
    work.mkdir(parents=True)
    for f in ("REQUEST.md", "CONTRACT.md"):
        shutil.copy(c.FACING / f, work / f)
    if kind == "answers":
        shutil.copy(c.RUNS / source / "transcript.md", work / "ANSWERS.md")
    if kind == "ceiling":
        (work / "DECISIONS.md").write_text(ceiling_record())
    sessions, calls, summary = [], [], {}

    def session(label, text, resume=None):
        c.room(0.5)
        out = folder.dir / "sessions" / f"{len(sessions) + 1:02d}-{label}.json"
        out.parent.mkdir(exist_ok=True)
        rec = run_session.run_session(work, out, text, BUILDER, resume, f"{BUDGET:.2f}", label)
        r = rec["result"] or {}
        c.charge(f"s2-{arm}-r{rep}-{label}", r.get("total_cost_usd"))
        sessions.append({"label": label, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
                         "cost_usd": r.get("total_cost_usd") or 0, "turns": r.get("num_turns"),
                         "session_id": r.get("session_id"), "build_change": rec["build_change"]})
        return sessions[-1]

    try:
        if extra.get("prepare"):
            rows, files, record = extra["prepare"](rows, calls, f"s2-{arm}-r{rep}")
            asked = {i for r in rows for i in r["revealed"]}
            for name, text in files.items():
                (work / name).write_text(text)
            folder.write("extra.json", record)
            folder.write("rows.json", rows)
        last = session("build", prompt)
        if extra.get("after") and last["session_id"]:
            last = session("after", extra["after"], resume=last["session_id"])
        if extra.get("between") and last["session_id"]:
            rows, files, record, text = extra["between"](work, rows, calls, f"s2-{arm}-r{rep}")
            asked = {i for r in rows for i in r["revealed"]}
            for name, body in files.items():
                (work / name).write_text(body)
            folder.write("extra.json", record)
            folder.write("rows.json", rows)
            last = session("fix", text, resume=last["session_id"])
        if kind == "while":
            for n in range(1, ASK_ROUNDS + 1):
                qfile = work / "QUESTIONS.md"
                asked_now = questions_in(qfile.read_text()) if qfile.exists() else []
                asked_now = asked_now[:max(0, ASK_LIMIT - len(rows))]
                if not asked_now or not last["session_id"]:
                    break
                answers, recs = answerer.answer(asked_now, [(r["q"], r["a"]) for r in rows], "strict",
                                                f"s2-while-r{rep}-answer")
                calls += recs
                marks, recs = answerer.mark(list(zip(asked_now, answers)), f"s2-while-r{rep}-mark")
                calls += recs
                for q, a, m in zip(asked_now, answers, marks):
                    rows.append({"rank": len(rows) + 1, "round": n, "q": q, "a": a, **m})
                (work / "ANSWERS.md").write_text(
                    "# Questions put to the client, and the client's answers\n\n" + "\n\n".join(
                        f"**Q{r['rank']}.** {r['q']}\n\n**A.** {r['a']}" for r in rows) + "\n")
                qfile.unlink()
                last = session(f"after-answers-{n}", AFTER, resume=last["session_id"])
            asked = {i for r in rows for i in r["revealed"]}
        scores = score(work)
        results = scores.get("results", {})
        table = outcomes(results, asked)
        matched = [d for d in c.ALL if results.get(d, {}).get("ok")]
        summary = {"complete": bool(results), "starts": bool(results.get("contract", {}).get("ok")),
                   "matched_non_default": len([d for d in matched if d in c.NON_DEFAULT]),
                   "matched_default": len([d for d in matched if d in c.DEFAULTS]),
                   "matched_ids": matched, "asked_ids": sorted(asked & set(c.ALL), key=c.ALL.index),
                   "by_kind": {k: len([d for d in matched if d[0] == k]) for k in "FASECD"},
                   "outcome_counts": {o: list(table.values()).count(o) for o in sorted(set(table.values()))},
                   "questions": len(rows), "code_lines": code_lines(work),
                   "boxed": scores.get("boxed")}
        folder.write("scores.json", scores)
        folder.write("outcomes.json", table)
        if rows and kind == "while":
            folder.write("rows.json", rows)
        if with_judge and summary["starts"]:
            j = judge(work, f"s2-{arm}-r{rep}-judge")
            folder.write("judge.json", j)
            summary["judge"] = {k: v for k, v in (j["scores"] or {}).items() if isinstance(v, (int, float))}
            calls.append({"cost_usd": j["cost_usd"], "wall_seconds": j["wall_seconds"]})
    except c.CapReached as e:
        summary.update(complete=False, stopped=str(e))
    history = run_session.git(work, "log", "--stat", "--format=%h %s").stdout
    folder.write("build-history.txt", history)
    shutil.copytree(work, folder.dir / "build", dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "*.pyc", "data", "outbox", "*.db", "*.sqlite*"))
    folder.write("calls.json", calls)
    summary.update(arm=arm, rep=rep, run=folder.name, source_run=source, sessions=sessions,
                   cost_usd=round(sum(s["cost_usd"] for s in sessions) + sum(r["cost_usd"] for r in calls), 4),
                   build_seconds=round(sum(s["wall_seconds"] for s in sessions), 1))
    folder.finish(summary)
    return summary


if __name__ == "__main__":
    s = run(sys.argv[1], int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
    print(json.dumps({k: v for k, v in s.items() if k not in ("sessions", "matched_ids", "asked_ids")}))
