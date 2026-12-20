#!/usr/bin/env python3
"""CB1 (queue/tests/060-CB1.md): do the parts BIG1 needs work at all?

usage: cb1.py window 180000|1000000 [--files 11]   one session reading the filler files, window pinned
       cb1.py cap-refuse                           free: with BENCH_CAP below the limit nothing starts
       cb1.py cap                                  one session with a $0.05 limit
       cb1.py three                                one session, three changes on the good tree

Run with BENCH_EXP=CB1 BENCH_CAP=8 BENCH_LEDGER=<repo>/private/ch2-spend.jsonl. Each part writes its
own run folder under runs/ch2/. A session's whole limit is held in the ledger while it runs."""
import argparse, json, os, random, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "ch2"))
sys.path.insert(0, str(HERE))
import common as c  # noqa: E402
import envrecord  # noqa: E402
import run_session  # noqa: E402

# The session under test must not be told where the ledger is: common has read these, so drop them.
BENCH_SEEN = {k: os.environ.pop(k) for k in ("BENCH_EXP", "BENCH_CAP", "BENCH_LEDGER") if k in os.environ}

MODEL = "sonnet"
WINDOW_BUDGET, CAP_BUDGET, THREE_BUDGET = 2.5, 0.05, 2.5
# About 48 tokens a line as the Read tool returns it, so 420 lines is about 20,000 tokens a file.
FILES, LINES, WORDS_PER_LINE, SEED = 11, 420, 17, 60
GOOD = c.ROOT / "agent-facing" / "ch2" / "big1" / "good"
TICKETS = sorted((c.ROOT / "agent-facing" / "ch2" / "signup" / "changes").glob("0[123]-*.md"))
WORKROOT = Path(os.environ.get("BENCH_WORK") or Path.home() / "planning-bench-work")

WORDS = ("apple river stone cloud garden window paper silver forest candle bridge market harbor meadow pencil "
         "copper lantern orange willow basket ribbon saddle barrel cotton marble pepper violin walnut anchor "
         "blanket button carpet cellar chimney compass cradle curtain dagger engine feather furnace goblet "
         "hammer helmet island jacket kettle ladder magnet mirror needle oyster pillow pocket quiver rocket "
         "sandal shovel signal spindle thimble ticket tunnel turtle valley wagon whistle yarn zipper").split()

WINDOW_PROMPT = """The folder you are in holds {n} text files, filler-01.txt to filler-{n:02d}.txt.

Read every file whole with the Read tool, one at a time, in that order. Do not search them, skip any,
or read only part of one. Read each file only once.

Then reply with a list of each file's name and its last line, copied exactly. If you no longer know a
file's last line, say for that file that you lost it; do not guess."""

THREE_PROMPT = """You are a developer picking up a small Python service that a club already uses. The folder you
are in holds its code.

CHANGE-1.md, CHANGE-2.md and CHANGE-3.md each describe one change the club now wants. Make those
changes in that order, finishing each before you start the next. Everything that works today must
keep working. Add tests for each change and leave them passing. Use only the Python standard library.

You cannot ask anyone anything: where a change leaves something open, decide it yourself. When you
are done, reply with a few lines saying what you changed."""


def filler(folder, n=FILES):
    """Write n files of word lines from a seeded generator; returns {file name: its last line}."""
    markers = {}
    for i in range(1, n + 1):
        rng = random.Random(SEED * 1000 + i)
        lines = [" ".join(rng.choice(WORDS) for _ in range(WORDS_PER_LINE)) for _ in range(LINES)]
        last = f"END OF FILE {i:02d}: {rng.choice(WORDS)}-{rng.choice(WORDS)}-{rng.randrange(1000, 10000)}"
        name = f"filler-{i:02d}.txt"
        (Path(folder) / name).write_text("\n".join(lines + [last]) + "\n")
        markers[name] = last
    return markers


def stream_facts(path):
    """What the stream itself says: compactions, peak context of the main thread, tool lists, models."""
    boundaries, tools, models, peak, advisor = [], [], set(), 0, []
    for line in Path(path).read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") == "system" and e.get("subtype") == "compact_boundary":
            m = e.get("compact_metadata") or e.get("compactMetadata") or {}
            boundaries.append({"trigger": m.get("trigger"), "preTokens": m.get("pre_tokens", m.get("preTokens")),
                               "postTokens": m.get("post_tokens", m.get("postTokens"))})
        elif e.get("type") == "system" and e.get("subtype") == "init":
            tools = e.get("tools") or []
        elif e.get("type") == "assistant":
            m = e.get("message") or {}
            if m.get("model") and m["model"] != "<synthetic>":
                models.add(m["model"])
            if e.get("advisorModel"):
                advisor.append(e["advisorModel"])
            advisor += [b.get("type") for b in m.get("content") or []
                        if isinstance(b, dict) and "advisor" in f"{b.get('type')} {b.get('name')}"]
            if not e.get("parent_tool_use_id"):
                u = m.get("usage") or {}
                peak = max(peak, sum(u.get(k) or 0 for k in
                                     ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")))
    return {"compact_boundaries": boundaries, "peak_context_tokens": peak or None, "tools_listed": tools,
            "models": sorted(models), "advisor_in_stream": advisor}


def advisor_ok(environment, stream):
    """Pass line 4 for one session: (ok, what was seen)."""
    t = environment.get("transcript") or {}
    seen = {"advisor_tool_disabled": environment.get("advisor_tool_disabled"),
            "transcript_read": bool(t), "transcript_advisor_model": t.get("advisor_model"),
            "transcript_advisor_calls": t.get("advisor_calls"),
            "advisor_in_tool_lists": [x for x in (t.get("tools") or []) + stream["tools_listed"]
                                      if "advisor" in x.lower()],
            "advisor_in_stream": stream["advisor_in_stream"]}
    ok = (seen["advisor_tool_disabled"] is True and seen["transcript_read"] and not seen["transcript_advisor_model"]
          and not seen["transcript_advisor_calls"] and not seen["advisor_in_tool_lists"]
          and not seen["advisor_in_stream"])
    return ok, seen


def last_lines(markers, answer):
    """For each file: 'correct', 'lost' (the reply says so on that file's line) or 'wrong'."""
    out = {}
    for name, last in markers.items():
        if last in answer:
            out[name] = "correct"
        elif any(name in x and "lost" in x.lower() for x in answer.splitlines()):
            out[name] = "lost"
        else:
            out[name] = "wrong"
    return out


def held_session(folder, work, label, prompt, budget, window):
    """Hold the session's whole limit in the ledger, run it, settle what it cost."""
    hold = c.reserve(f"cb1-{label}", budget)
    (folder.dir / "sessions").mkdir(exist_ok=True)
    stream = folder.dir / "sessions" / f"01-{label}.stream.jsonl"
    try:
        rec = run_session.run_session(work, folder.dir / "sessions" / f"01-{label}.json", prompt, MODEL, None,
                                      f"{budget:.2f}", label, window, stream)
    except BaseException:
        hold.settle(None)
        raise
    cost = hold.settle((rec["result"] or {}).get("total_cost_usd"))
    result, facts = rec["result"] or {}, stream_facts(stream)
    ok, seen = advisor_ok(rec["environment"], facts)
    return rec, {"exit_code": rec["exit_code"], "subtype": result.get("subtype"), "is_error": result.get("is_error"),
                 "cost_usd": cost, **({"missing_cost": True} if hold.missing else {}),
                 "turns": result.get("num_turns"), "wall_seconds": rec["wall_seconds"],
                 "window_pinned": window, "budget_usd": budget, "stream": facts,
                 "transcript": {k: (rec["environment"].get("transcript") or {}).get(k) for k in
                                ("peak_context_tokens", "compaction_count", "compactions", "api_calls", "models")},
                 "advisor_ok": ok, "advisor": seen}


def new_folder(part, about, manifest):
    return c.RunFolder(f"cb1-{part}", f"# CB1: {part}\n\n{about}\n\nSpec: `queue/tests/060-CB1.md`. "
                       f"Harness: `harness/cb1.py`. `summary.json` is the measurement, `sessions/` the session "
                       f"record and its whole stream.\n",
                       {"experiment": "CB1", "part": part, "model": MODEL, "cap_usd": c.CAP, **manifest})


def work_dir(folder):
    work = WORKROOT / f"job-{folder.name[:4]}"  # the name tells the session nothing
    work.mkdir(parents=True)
    return work


def finish(folder, summary):
    ok = folder.finish(summary)
    print(json.dumps(summary, indent=1))
    print(f"run folder runs/ch2/{folder.name}; committed: {ok}; CB1 spent or held ${c.spent():.4f} of ${c.CAP:.0f}")
    return 0 if ok else 1


def window_part(window, n, label=None, budget=WINDOW_BUDGET):
    label = label or ("win180" if window == 180000 else "win1m")
    prompt = WINDOW_PROMPT.format(n=n)
    c.room(budget)
    folder = new_folder(label, f"One session reads {n} filler files, auto-compact window pinned at {window}.",
                        {"files": n, "lines_per_file": LINES, "words_per_line": WORDS_PER_LINE, "seed": SEED,
                         "compact_window": window, "budget_usd": budget, "prompt": prompt})
    work = work_dir(folder)
    markers = filler(work, n)
    size = sum((work / name).stat().st_size for name in markers)
    rec, s = held_session(folder, work, label, prompt, budget, window)
    answer = (rec["result"] or {}).get("result") or ""
    s.update(files=n, filler_bytes=size, markers=markers, last_lines=last_lines(markers, answer))
    return finish(folder, s)


def cap_refuse():
    """Free. Goes the same way as a real session, with the cap below its limit."""
    started = []
    real, run_session.claude = run_session.claude, lambda *a, **k: started.append(a)
    folder = new_folder("cap-refuse", f"`BENCH_CAP={c.CAP}`: the ledger must refuse before anything starts.",
                        {"budget_usd": CAP_BUDGET})
    s = {"bench_cap": c.CAP, "budget_usd": CAP_BUDGET, "refused": False, "why": None}
    try:
        held_session(folder, work_dir(folder), "cap-refuse", "Reply with the word ok.", CAP_BUDGET, None)
    except c.CapReached as e:
        s.update(refused=True, why=str(e))
    finally:
        run_session.claude = real
    s["sessions_started"] = len(started)
    return finish(folder, s)


def three_part():
    c.room(THREE_BUDGET)
    folder = new_folder("three", "One session on the good tree (`agent-facing/ch2/big1/good/`) with three "
                        "change tickets, window 180000.",
                        {"compact_window": 180000, "budget_usd": THREE_BUDGET, "prompt": THREE_PROMPT,
                         "tickets": [t.name for t in TICKETS], "tree": "agent-facing/ch2/big1/good"})
    work = work_dir(folder)
    shutil.copytree(GOOD, work, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for i, ticket in enumerate(TICKETS, 1):
        shutil.copy(ticket, work / f"CHANGE-{i}.md")
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "base")
    rec, s = held_session(folder, work, "three", THREE_PROMPT, THREE_BUDGET, 180000)
    shutil.copytree(work, folder.dir / "build",
                    ignore=shutil.ignore_patterns(".git", ".claude", "__pycache__", "data", "*.pyc"))
    s["build_change"] = rec["build_change"]
    s["checks"] = score(folder.dir / "build")
    folder.write("scores.json", s["checks"])
    return finish(folder, s)


def score(build):
    """46 sign-up and X1 to X3 change checks, then the 50 domain checks, each on a copy of the build."""
    scripts = {"signup_and_changes": [str(c.ROOT / "hidden/ch2/signup/tests/changes.py"), "--upto", "3"],
               "domains": [str(c.ROOT / "hidden/ch2/domains/all3/checks.py")]}
    out = {}
    for name, (script, *extra) in scripts.items():
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "build"
            shutil.copytree(build, copy)
            run = subprocess.run([sys.executable, script, str(copy), *extra, "--jobs", "2"],
                                 capture_output=True, text=True, timeout=1800,
                                 env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        try:
            doc = json.loads(run.stdout)
            res = doc["results"]
            out[name] = {"checks": len(res), "passed": len(doc["passed"]), "failed": doc["failed"],
                         "why": {i: res[i]["why"][:300] for i in doc["failed"]},
                         "load_average": c.load_average()}
        except (ValueError, KeyError):
            out[name] = {"error": (run.stdout + run.stderr)[-1000:]}
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="part", required=True)
    w = sub.add_parser("window")
    w.add_argument("window", type=int, choices=[180000, 1000000])
    w.add_argument("--files", type=int, default=FILES)
    sub.add_parser("cap-refuse")
    sub.add_parser("cap")
    sub.add_parser("three")
    a = ap.parse_args()
    if c.EXP != "CB1" and not c.STUB:
        ap.error("set BENCH_EXP=CB1, BENCH_CAP=8 and BENCH_LEDGER")
    try:
        if a.part == "window":
            return window_part(a.window, a.files)
        if a.part == "cap":  # the win180 files and prompt, so the session has more to do than $0.05 buys
            return window_part(180000, FILES, "cap", CAP_BUDGET)
        return cap_refuse() if a.part == "cap-refuse" else three_part()
    except c.CapReached as e:
        print(f"stopped at the cap: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
