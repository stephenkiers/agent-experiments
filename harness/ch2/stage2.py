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
import json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import common as c
import answerer
import run_session
import scoring

BUILDER = "sonnet"
JUDGE = "opus"
BUDGET = 6.0           # dollars per builder session
# The most one build may cost (all its sessions): a session is given what is left of this, never more than
# BUDGET, and a build with less than MIN_SESSION left stops there. BENCH_BUILD_CEILING changes it.
BUILD_CEILING = float(os.environ.get("BENCH_BUILD_CEILING", "5.0"))
MIN_SESSION = 0.5
run_session.TIMEOUT = 60 * 60
WORK = Path(os.environ.get("BENCH_WORK", Path.home() / "planning-bench-work" / c.RUNS.name))
ASK_LIMIT = 55         # the same limit on the person's time as stage 1 (40 + 15)
ASK_ROUNDS = 6
JUDGE_ON = os.environ.get("BENCH_JUDGE") == "1"   # the blind code read is off unless asked for

if c.DOMAIN:
    READ = ("Read REQUEST.md, CONTRACT.md, BASE-CONTRACT.md and BASE-NOTES.md. This folder already holds a working "
            "service (BASE-NOTES.md says what is in it): extend that service to do what the request asks. Do not "
            "build it again from scratch, and keep everything it already does working. ")
else:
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

# Product-neutral: the questions name no product's own words, so one rubric reads every product.
RUBRIC = """You are reviewing a small Python service another developer wrote. The folder you are in holds the
code, REQUEST.md (what the client asked for) and CONTRACT.md (the HTTP contract). Read the code
properly before you judge: use Read, Glob and Grep. Do not run anything.

Score each of these from 1 (poor) to 5 (excellent), judging the code as written, not its features:

- rules_apart: are the service's business rules (who gets what, who may do what, when people are told)
  kept apart from HTTP handling and from storage, so that a rule can be read and changed in one place?
- domain_words: do the names in the code use the client's own words consistently, with one word per idea?
- small_parts: are functions and modules small, each doing one thing, without long branching handlers
  or copied blocks?
- maintainable: could a volunteer who did not write it find where to make a typical change (a new
  kind of message, a changed rule) and make it safely?

Reply with only a JSON object:
{"rules_apart": n, "domain_words": n, "small_parts": n, "maintainable": n,
 "reasons": {"rules_apart": "...", "domain_words": "...", "small_parts": "...", "maintainable": "..."},
 "worst_thing": "...", "best_thing": "..."}
Each reason is one or two sentences and names a file."""

# What a decision record may not say to a builder: anything about how the bench works.
BENCH_WORDS = re.compile(r"never shown|experimenter|\bbench\b|hidden (?:checks|tests)|checks\.py|under test|by luck|"
                         r"only match|as a control|split by where|\.\./|hidden/|DECISIONS\.md|\"asked how\"|answerer|ceiling arm", re.I)
DROP_SECTIONS = re.compile(r"^(how to read|where these came from|what the tests cannot see)", re.I)
DROP_COLUMNS = {"check", "checks", "test", "tests", "viewpoint", "source", "asked how", "kind"}


def _cells(line):
    return [x.strip() for x in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def _strip_columns(lines):
    """A markdown table (its lines) without the columns that say how a decision is tested or asked."""
    head = [h.lower() for h in _cells(lines[0])]
    drop = {i for i, h in enumerate(head) if h in DROP_COLUMNS}
    if not drop:
        return lines
    return ["| " + " | ".join(x for i, x in enumerate(_cells(line)) if i not in drop) + " |" for line in lines]


def ceiling_record(text=None):
    """The decision record as the ceiling builder gets it: the decisions and nothing about the bench. Drops
    the banner and any paragraph or line that talks about the experimenter, the checks or how decisions
    are asked for (BENCH_WORDS); the sections on how to read the table, where decisions came from and
    what the tests cannot see; and the Check/Test/Viewpoint/Source/Asked-how/Kind columns. A record with
    none of these comes out as it went in."""
    text = (c.HIDDEN / "DECISIONS.md").read_text() if text is None else text
    out, skipping = [], False
    for block in re.split(r"\n\s*\n", text):
        lines = block.splitlines()
        if lines and lines[0].startswith("#"):
            skipping = bool(DROP_SECTIONS.match(lines[0].lstrip("# ").strip()))
        if skipping:
            continue
        if lines and lines[0].startswith("#"):
            lines[0] = re.sub(r"\s*\(control\)\s*$", "", lines[0])
        # a table: strip columns, drop rows that name the bench
        if lines and lines[0].lstrip().startswith("|"):
            lines = _strip_columns(lines)
        elif any(BENCH_WORDS.search(x) for x in lines) and not lines[0].startswith("#"):
            continue                # a paragraph that talks about the bench is dropped whole
        out.append("\n".join(lines))
    return re.sub(r"\n{3,}", "\n\n", "\n\n".join(x for x in out if x.strip())).strip() + "\n"


def questions_in(text):
    found = re.findall(r"^\s*\d+[.)]\s+(.+(?:\n(?!\s*\d+[.)]\s)(?!\s*$).+)*)", text, flags=re.M)
    if not found:
        found = [x.strip("-* ") for x in text.splitlines() if x.strip().endswith("?")]
    return [" ".join(q.split()) for q in found if q.strip()]


def code_lines(folder):
    return sum(len(p.read_text(errors="ignore").splitlines()) for p in folder.rglob("*.py")
               if "__pycache__" not in p.parts)


ROOT_SIGNUP_CHECKS = c.ROOT / "hidden" / "ch2" / "signup" / "tests" / "checks.py"


def tags():
    """{id: "shape" | "behaviour"} from product.json `tags`, for checks that print none."""
    return dict(c.SPEC.get("tags", {}))


def checks(build, *extra):
    """One run of the product's own check script, in the old shape ({"results": {id: {ok, why}}})."""
    script = c.HIDDEN / "checks.py" if c.DOMAIN else c.HIDDEN / "tests" / "checks.py"
    return scoring.run_checks(script, build, extra, jobs=scoring.JOBS, tags=tags())


def score(build, runs=None, jobs=None, steplog=None):
    """Score a build: the product's checks, and for a condition product the base's 46 as well, each run
    `runs` times (3) with `jobs` checks at a time (2) under one machine-wide lock. Returns the old shape
    (`results`: id -> {ok} by majority of runs) plus `domain`, `base` (each: ids, matched, flips, infra,
    first, retries) and the run log with load averages."""
    c.PRIVATE.mkdir(parents=True, exist_ok=True)
    own = c.HIDDEN / "checks.py" if c.DOMAIN else c.HIDDEN / "tests" / "checks.py"
    out = scoring.score_build(build, {"domain": own, "base": ROOT_SIGNUP_CHECKS if c.DOMAIN else None},
                              runs, jobs, tags(), steplog, lock_dir=c.PRIVATE)
    dom = out["scripts"].get("domain", {"ids": {}, "matched": []})
    out["results"] = {i: {"ok": r["matched"], "why": r["why"], "flip": r["flip"], "tag": r["tag"]}
                      for i, r in dom["ids"].items()}
    out["passed"] = dom["matched"]
    out["failed"] = sorted(i for i in dom["ids"] if i not in dom["matched"])
    out["boxed"] = dom.get("boxed")
    out["retries"] = dom.get("retries")
    return out


def judge(build, what):
    """Blind read: a copy with no history, no answers and no decision record."""
    held = c.reserve(what, 2.0)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "service"
        shutil.copytree(build, copy, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "ANSWERS.md", "CASES.md", "QUESTIONS.md", "DECISIONS.md", "data", "outbox", "*.pyc"))
        cmd = ["claude", "-p", RUBRIC, "--model", JUDGE, "--restricted", "--tools", "Read,Glob,Grep",
               "--settings", str(c.SETTINGS), "--strict-mcp-config", "--disable-slash-commands",
               "--permission-prompts", "none", "--max-budget-usd", "2", "--output-format", "json", "--effort", run_session.effort_for(JUDGE)]
        try:
            code, result, err, wall = run_session.claude(cmd, str(copy))
        except BaseException:
            held.settle(None)
            raise
        environment = c.envrecord.claude_block(cmd, result)
    result = result or {}
    cost = held.settle(result.get("total_cost_usd"))
    value = c.json_in(result.get("result") or "", "{")
    return {"environment": environment, "scores": value, "cost_usd": cost, "wall_seconds": wall, "missing_cost": held.missing,
            "exit_code": code, "text": result.get("result") or ""}


def outcomes(results, asked):
    table = {}
    for d in c.ALL:
        ok = bool(results.get(d, {}).get("ok"))
        table[d] = ("asked" if d in asked else "not asked") + (", matched" if ok else ", missed")
    return table


class BuildCeiling(c.CapReached):
    """One build has used what it was allowed."""


def telemetry(rec, allowance, cost):
    """What a builder session can tell us about its own size: turns, tokens (the cache-read count is the
    best available stand-in for how large its context grew), whether it ran into its budget, and whether a
    compaction shows in the record (the CLI does not report one directly, so None means not observable)."""
    r = rec.get("result") or {}
    usage = r.get("usage") or {}
    blob = json.dumps(r)
    return {"turns": r.get("num_turns"), "usage": usage,
            "context_tokens_proxy": (usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0)
            + (usage.get("cache_creation_input_tokens") or 0) or None,
            "hit_budget": bool(r.get("subtype") == "error_max_budget_usd" or (allowance and cost >= 0.98 * allowance)),
            "compaction": True if "compact" in blob.lower() else None,
            "stop_reason": r.get("subtype") or r.get("stop_reason")}


def seed_from_base(work):
    """A condition product is built on the base service: copy it in and commit it, so every change the
    builder makes shows against the base in the build's history."""
    shutil.copytree(c.BASE, work, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git"))
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "base service")


def run(arm, rep, source=None, with_judge=None, extra=None):
    """extra (used by close.py) changes one thing about an `answers` build:
    {"what": text for the README, "prepare": fn(rows, calls, label) -> (rows, {file: text}, record),
     "know": a sentence added to the builder's instructions, "after": a prompt for one more session,
     "kind": what the builder knows at the start, when the arm's name does not say,
     "between": fn(work, rows, calls, label) -> (rows, {file: text}, record, prompt) run after the
     build; the prompt goes to the same builder as one more session}.
    with_judge: None = BENCH_JUDGE=1 decides (off by default)."""
    extra = extra or {}
    with_judge = JUDGE_ON if with_judge is None else with_judge
    kind = extra.get("kind") or (arm if arm in ("floor", "ceiling", "while") else "answers")
    c.room(min(BUDGET, BUILD_CEILING) if kind != "while" else min(BUDGET * 2, BUILD_CEILING))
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
"the request and the stage 1 transcript in `runs/" + c.RUNS.name + "/" + source + "`"}.{" " + extra["what"] if extra.get("what") else ""}
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check (each run, retries and flips), `outcomes.json` one of four outcomes per decision,
`steps.jsonl` one line per build session and score run with wall time, cost and the 1-minute load
average before and after, `sessions/` the builder's sessions. `judge.json` (a blind read of the code by an
Opus judge) is there only when the judge was switched on.
""", {"stage": 2, "arm": arm, "rep": rep, "source_run": source, "builder_model": BUILDER,
      "judge_model": JUDGE if with_judge else None, "prompt": prompt,
      "after_answers_prompt": AFTER if kind == "while" else None,
      "judge_prompt": RUBRIC if with_judge else None, "session_budget_usd": BUDGET,
      "build_ceiling_usd": BUILD_CEILING, "product": c.PRODUCT, "built_on_base": c.DOMAIN,
      "score_runs": scoring.RUNS, "score_jobs": scoring.JOBS,
      "extra": {k: v for k, v in extra.items() if isinstance(v, str)}})
    steplog = c.StepLog(folder.dir, os.environ.get("BENCH_STEPLOG"))
    work = WORK / folder.name
    work.mkdir(parents=True)
    if c.DOMAIN:
        seed_from_base(work)
    (work / "REQUEST.md").write_text(c.request_text())
    shutil.copy(c.FACING / "CONTRACT.md", work / "CONTRACT.md")
    # the domain's own NOTES.md and VISION.md are the experimenter's; a builder never gets them
    if kind == "answers":
        shutil.copy(c.RUNS / source / "transcript.md", work / "ANSWERS.md")
    if kind == "ceiling":
        (work / "DECISIONS.md").write_text(ceiling_record())
    sessions, calls, summary = [], [], {}
    spent_build = [0.0]

    def session(label, text, resume=None):
        remaining = BUILD_CEILING - spent_build[0]
        if remaining < MIN_SESSION:
            raise BuildCeiling(f"this build has used ${spent_build[0]:.2f} of its ${BUILD_CEILING:.2f}; "
                               f"{label} not started")
        allowance = round(min(BUDGET, remaining), 2)
        held = c.reserve(f"s2-{arm}-r{rep}-{label}", allowance)   # the whole allowance, held before the session starts
        out = folder.dir / "sessions" / f"{len(sessions) + 1:02d}-{label}.json"
        out.parent.mkdir(exist_ok=True)
        with steplog.step(f"build-{label}", allowance=allowance) as box:
            try:
                rec = run_session.run_session(work, out, text, BUILDER, resume, f"{allowance:.2f}", label)
            except BaseException:
                held.settle(None)
                raise
            r = rec["result"] or {}
            cost = held.settle(r.get("total_cost_usd"))
            spent_build[0] += cost
            tel = telemetry(rec, allowance, cost)
            box.update(cost_usd=cost, missing_cost=held.missing, turns=tel["turns"], hit_budget=tel["hit_budget"])
        sessions.append({"label": label, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
                         "cost_usd": cost, "missing_cost": held.missing, "allowance_usd": allowance,
                         "turns": r.get("num_turns"), "session_id": r.get("session_id"),
                         "build_change": rec["build_change"], **{k: v for k, v in tel.items() if k != "turns"}})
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
    except BuildCeiling as e:
        summary.update(build_aborted=True, stopped=str(e))
    except c.CapReached as e:
        summary.update(complete=False, stopped=str(e), build_aborted=True)
    scores = {}
    try:
        with steplog.step("score") as box:
            scores = score(work, steplog=steplog)
            box["runs"] = scores["runs"]
        results = scores.get("results", {})
        base_tab = scores.get("scripts", {}).get("base", {"ids": {}, "matched": [], "flips": [], "infra": []})
        table = outcomes(results, asked)
        matched = [d for d in c.ALL if results.get(d, {}).get("ok")]
        new_domain = [d for d in matched if d in c.NON_DEFAULT and d not in c.CROSS]
        base_ids = base_tab["ids"]
        contract = results.get("contract") or base_ids.get("contract") or {}
        starts = bool(contract.get("ok", contract.get("matched"))) if contract else bool(results)
        summary.update({"complete": bool(results) and not summary.get("build_aborted"), "starts": starts,
                   "matched_non_default": len([d for d in matched if d in c.NON_DEFAULT]),
                   "matched_new_domain": len(new_domain),
                   "matched_cross": len([d for d in matched if d in c.CROSS]),
                   "matched_default": len([d for d in matched if d in c.DEFAULTS]),
                   "matched_ids": matched, "asked_ids": sorted(asked & set(c.ALL), key=c.ALL.index),
                   "by_kind": c.count_by_kind(matched),
                   "shape_behaviour": {t: len([d for d in new_domain if (results[d].get("tag") or "untagged") == t])
                                       for t in sorted({results[d].get("tag") or "untagged" for d in new_domain})},
                   "base_checks": len(base_ids),
                   "base_regressions": sorted(i for i in base_ids if not base_ids[i]["matched"]),
                   "base_flips": base_tab["flips"], "base_infra": base_tab["infra"],
                   "flips": sorted(i for i, r in results.items() if r.get("flip")),
                   "infra_failures": sorted(scores["scripts"]["domain"]["infra"]) if scores.get("scripts") else [],
                   "outcome_counts": {o: list(table.values()).count(o) for o in sorted(set(table.values()))},
                   "questions": len(rows), "code_lines": code_lines(work),
                   "boxed": scores.get("boxed")})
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
                   build_cost_usd=round(spent_build[0], 4),
                   missing_cost=any(s.get("missing_cost") for s in sessions),
                   build_seconds=round(sum(s["wall_seconds"] for s in sessions), 1),
                   turns=sum(s.get("turns") or 0 for s in sessions),
                   hit_budget=any(s.get("hit_budget") for s in sessions),
                   compaction=("seen" if any(s.get("compaction") for s in sessions) else "not observable"),
                   score_wall_seconds=round(sum(r["wall_seconds"] for r in scores.get("run_log", [])), 1),
                   load=[(r["load_before"], r["load_after"]) for r in scores.get("run_log", [])][:6])
    folder.finish(summary)
    return summary


if __name__ == "__main__":
    s = run(sys.argv[1], int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
    print(json.dumps({k: v for k, v in s.items() if k not in ("sessions", "matched_ids", "asked_ids")}))
