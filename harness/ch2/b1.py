#!/usr/bin/env python3
"""B1: builder model against ticket size, from one stored record of what the client wants.

usage: BENCH_EXP=B1 b1.py cut                 make and store the five-ticket cut (one Opus call)
       BENCH_EXP=B1 b1.py round N             build N of every cell that the money allows
       BENCH_EXP=B1 b1.py judge               blind Opus read of every finished build that has none
       b1.py report

Cells: builder model (sonnet, opus) x ticket size (one, five). Every build starts from the same
three files: REQUEST.md, CONTRACT.md and the ANSWERS.md of a stored `panelboth` build (`SOURCE`).
  one   one session builds the whole service (the prompt the stored build used, word for word)
  five  the job cut once into five tickets; five fresh sessions build them in order on one tree
Scored by the product's hidden checks (stage2.score). Nothing is pushed."""
import json, shutil, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import common as c
import stage2
sys.path.insert(0, str(c.ROOT / "harness"))
import run_session

SOURCE = "0090-s2-panelboth-r1"
CUT_FILE = c.ROOT / "agent-facing" / "ch2" / "signup" / "b1-five-tickets.json"
MODELS = ("sonnet", "opus")
SIZES = ("one", "five")
BUDGET = {("sonnet", "one"): 6.0, ("opus", "one"): 12.0, ("sonnet", "five"): 2.5, ("opus", "five"): 5.0}
run_session.TIMEOUT = 60 * 60

ONE = stage2.READ + stage2.KNOW["answers"] + stage2.BUILD + stage2.NO_ASK + stage2.DONE
FIVE = (stage2.READ + stage2.KNOW["answers"] + stage2.BUILD
        + "The work has been cut into 5 tickets, built in order on this folder by a new developer each; "
          "earlier tickets are already built. You are building ticket {i} of 5, and only that ticket. "
          "Keep what is already there working. " + stage2.NO_ASK
        + "When all five tickets are done, `python3 server.py` must start the server as CONTRACT.md describes."
          "\n\nTicket {i} of 5:\n\n{ticket}")
CUT = """A developer is about to build the small service described below for a client. Cut the job of
building it into exactly 5 tickets that can be built in order, each by a different developer who
starts from what the earlier tickets left. Every developer gets the same three files you see here, so
do not repeat the client's answers: a ticket names the part of the service to build in that step and
what must work when it is done. Together the five tickets cover the whole service, with nothing left
out and nothing built twice.

Reply with a JSON array of 5 strings and nothing else.

# REQUEST

{request}

# CONTRACT

{contract}

# ANSWERS

{answers}
"""

lock = threading.Lock()
held = {}  # money held by sessions that are running


def record():
    return (c.RUNS / SOURCE / "build" / "ANSWERS.md").read_text()


def cut():
    if CUT_FILE.exists():
        return json.loads(CUT_FILE.read_text())
    c.room(2.0)
    tickets, recs = c.ask_json(CUT.format(request=(c.FACING / "REQUEST.md").read_text(),
                                          contract=(c.FACING / "CONTRACT.md").read_text(), answers=record()),
                               "opus", what="b1 cut", budget="3")
    if not (isinstance(tickets, list) and len(tickets) == 5 and all(isinstance(t, str) for t in tickets)):
        raise SystemExit("the cut did not return five tickets")
    CUT_FILE.write_text(json.dumps(tickets, indent=1))
    (CUT_FILE.with_suffix(".meta.json")).write_text(json.dumps(
        {"cost_usd": sum(r["cost_usd"] for r in recs), "wall_seconds": sum(r["wall_seconds"] for r in recs),
         "ticket_chars": [len(t) for t in tickets], "prompt": CUT.split("# REQUEST")[0]}, indent=1))
    return tickets


def hold(key, dollars):
    """Hold a session's full limit against the cap; wait while other sessions hold money."""
    while True:
        with lock:
            free = c.CAP - c.spent() - sum(held.values())
            if free >= dollars:
                held[key] = dollars
                return
            if not held:
                raise c.CapReached(f"spent ${c.spent():.2f} of ${c.CAP:.0f}; a session needs ${dollars}")
        time.sleep(15)


def run(model, size, rep):
    name = f"b1-{model}-{size}-r{rep}"
    if any(p.name[5:] == name and (p / "summary.json").exists() for p in c.RUNS.iterdir() if p.is_dir()):
        return None
    budget = BUDGET[(model, size)]
    tickets = [None] if size == "one" else cut()
    with lock:
        if c.CAP - c.spent() - sum(held.values()) < budget * (1 if size == "one" else 2):
            return {"run": name, "complete": False, "stopped": "not started: too little money left"}
    folder = c.RunFolder(name, f"""# B1: builder model against ticket size, `{model}` builder, `{size}`, repeat {rep}

What the builder knew: the request, the contract and the stored record of the client's answers from
`runs/ch2/{SOURCE}` (its `ANSWERS.md`). No questions allowed.
{"One session built the whole service." if size == "one" else
 "The job was cut once into five tickets (`agent-facing/ch2/signup/b1-five-tickets.json`); five fresh sessions built them in order on one tree."}
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `sessions/` the builder's sessions, `judge.json` (when present) a blind read of the
code by an Opus judge.
""", {"stage": "b1", "model": model, "size": size, "rep": rep, "source_run": SOURCE, "builder_model": model,
      "judge_model": stage2.JUDGE, "prompt": ONE if size == "one" else FIVE, "session_budget_usd": budget,
      "effort": run_session.effort_for(model)})
    work = stage2.WORK / folder.name
    work.mkdir(parents=True)
    for f in ("REQUEST.md", "CONTRACT.md"):
        shutil.copy(c.FACING / f, work / f)
    (work / "ANSWERS.md").write_text(record())
    sessions, summary = [], {}
    try:
        for i, ticket in enumerate(tickets, 1):
            key = f"{name}-{i}"
            hold(key, budget)
            try:
                label = "build" if size == "one" else f"ticket-{i}"
                out = folder.dir / "sessions" / f"{i:02d}-{label}.json"
                out.parent.mkdir(exist_ok=True)
                prompt = ONE if size == "one" else FIVE.format(i=i, ticket=ticket)
                rec = run_session.run_session(work, out, prompt, model, None, f"{budget:.2f}", label)
                r = rec["result"] or {}
                # a session killed at the time limit reports no cost: charge its whole limit, an upper bound
                killed = r.get("total_cost_usd") is None
                cost = budget if killed else r["total_cost_usd"]
                c.charge(f"{name}-{label}" + (" (killed; limit charged)" if killed else ""), cost)
            finally:
                with lock:
                    held.pop(key, None)
            sessions.append({"label": label, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
                             "cost_usd": cost, "cost_is_upper_bound": killed, "turns": r.get("num_turns"),
                             "subtype": r.get("subtype"), "build_change": rec["build_change"]})
        scores = stage2.score(work)
        results = scores.get("results", {})
        matched = [d for d in c.ALL if results.get(d, {}).get("ok")]
        tests = work / "tests"
        test_lines = stage2.code_lines(tests) if tests.exists() else 0
        summary = {"complete": bool(results), "starts": bool(results.get("contract", {}).get("ok")),
                   "checks": len(results), "passed": len([r for r in results.values() if r["ok"]]),
                   "matched_non_default": len([d for d in matched if d in c.NON_DEFAULT]),
                   "matched_default": len([d for d in matched if d in c.DEFAULTS]),
                   "failed_ids": sorted(i for i, r in results.items() if not r["ok"]),
                   "code_lines": stage2.code_lines(work) - test_lines, "test_lines": test_lines,
                   "boxed": scores.get("boxed")}
        folder.write("scores.json", scores)
    except c.CapReached as e:
        summary.update(complete=False, stopped=str(e))
    folder.write("build-history.txt", run_session.git(work, "log", "--stat", "--format=%h %s").stdout)
    shutil.copytree(work, folder.dir / "build", dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "*.pyc", "data", "outbox", "*.db", "*.sqlite*"))
    summary.update(model=model, size=size, rep=rep, run=folder.name, source_run=SOURCE, sessions=sessions,
                   cost_usd=round(sum(s["cost_usd"] for s in sessions), 4),
                   build_seconds=round(sum(s["wall_seconds"] for s in sessions), 1),
                   limit_or_error=sum(1 for s in sessions if s["exit_code"] != 0 or s["subtype"] != "success"))
    folder.finish(summary)
    print(time.strftime("%H:%M"), name, json.dumps({k: v for k, v in summary.items() if k != "sessions"}), flush=True)
    return summary


def round_(rep):
    cut()
    cells = [(m, s) for s in SIZES for m in MODELS]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda ms: run(ms[0], ms[1], rep), cells))
    print("round", rep, "finished; spent", round(c.spent(), 2), flush=True)


def finished():
    out = []
    for p in sorted(c.RUNS.iterdir()):
        if p.is_dir() and p.name[5:].startswith("b1-") and (p / "summary.json").exists():
            out.append((p, json.loads((p / "summary.json").read_text())))
    return out


def judge():
    for p, s in finished():
        if (p / "judge.json").exists() or not s.get("starts"):
            continue
        try:
            j = stage2.judge(stage2.WORK / p.name, f"{p.name[5:]}-judge")
        except c.CapReached as e:
            print("judge stopped:", e)
            break
        (p / "judge.json").write_text(json.dumps(j, indent=1))
        s["judge"] = {k: v for k, v in (j["scores"] or {}).items() if isinstance(v, (int, float))}
        s["judge_cost_usd"] = j["cost_usd"]
        (p / "summary.json").write_text(json.dumps(s, indent=1))
        print(p.name, s["judge"], flush=True)


def report():
    print("| run | model | size | checks passed | decisions matched (of 40 + 5) | code lines | test lines | "
          "sessions at a limit | cost | build minutes | judge (of 20) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for p, s in finished():
        if not s.get("complete"):
            print(f"| {p.name[:4]} | {s['model']} | {s['size']} | not finished: {s.get('stopped', '')} |")
            continue
        j = sum(s["judge"].values()) if s.get("judge") else "-"
        print(f"| {p.name[:4]} | {s['model']} | {s['size']} | {s['passed']}/{s['checks']} | "
              f"{s['matched_non_default']} + {s['matched_default']} | {s['code_lines']} | {s['test_lines']} | "
              f"{s['limit_or_error']} | ${s['cost_usd']:.2f} | {s['build_seconds'] / 60:.1f} | {j} |")
        print("   failed:", " ".join(s["failed_ids"])) if "-v" in sys.argv else None
    print("spent", round(c.spent(), 2))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "cut":
        print([len(t) for t in cut()])
    elif cmd == "round":
        round_(int(sys.argv[2]))
    elif cmd == "judge":
        judge()
    elif cmd == "report":
        report()
