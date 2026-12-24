#!/usr/bin/env python3
"""BIG1 (queue/tests/040-BIG1.md): the six cells and their scoring. Every model call goes through
here, so the ledger holds each session's whole limit and refuses to pass the cap.

usage: big1.py env                          record the machine, start the load sampler
       big1.py cell <tree> <arm> [window]   tree good|bad, arm one|fine, window 180000 (default) or 1000000
       big1.py score <build-dir> <out.json> hidden checks on a finished tree
       big1.py stop                         stop the sampler this script started

Run with BENCH_EXP=BIG1 BENCH_CAP=85 BENCH_LEDGER=<repo>/private/ch2-spend.jsonl."""
import json, os, shutil, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import big1p as b  # noqa: E402  (pops the BENCH_* variables after common has read them)
import common as c  # noqa: E402
import run_session  # noqa: E402

TICKETS = b.FACING / "tickets"
LAYERS = c.ROOT / "experiments" / "devtools-exemption-speed" / "layers"
SIGNUP = c.ROOT / "hidden/ch2/signup/tests/checks.py"
ALL3 = c.ROOT / "hidden/ch2/domains/all3/checks.py"
NEW = c.ROOT / "hidden/ch2/big1/checks.py"
class Part(b.Part):
    def __init__(self, part, about, manifest):
        self.folder = c.RunFolder(part, f"# {part}\n\n{about}\n\nSpec: `queue/tests/040-BIG1.md`. Harness: `harness/big1.py`.\n",
                                  {"cap_usd": c.CAP, **manifest})
        self.log = c.StepLog(self.folder.dir)
        self.rows, self.n = [], 0


MODEL = os.environ.get("BIG1_MODEL", "sonnet")  # the alias moved from 5-5 to 5-6 inside the first cell; later cells pin the id
LIMITS = {"one": (25.0, 3 * 3600), "fine": (2.5, 40 * 60)}


def run_checks(script, build, extra=()):
    r = subprocess.run([sys.executable, "-I", str(script), str(build), *extra], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"error": (r.stdout + r.stderr)[-800:], "results": {}, "passed": [], "failed": []}


def score(build, out=None, runs=3):
    """Three scoring runs; a check counts as passed when it passed in at least two."""
    res = {"new": [], "signup": [], "all3": []}
    for _ in range(runs):
        res["new"].append(run_checks(NEW, build))
        res["signup"].append(run_checks(SIGNUP, build))
        res["all3"].append(run_checks(ALL3, build))
    summary = {}
    for k, rs in res.items():
        names = sorted({n for r in rs for n in r.get("results", {})})
        passed = [n for n in names if sum(r["results"].get(n, {}).get("ok", False) for r in rs) * 2 > len(rs)]
        summary[k] = {"total": len(names), "passed": len(passed), "failed": sorted(set(names) - set(passed)),
                      "per_run_passed": [len(r.get("passed", [])) for r in rs],
                      "why": {n: rs[0]["results"][n].get("why") for n in names if n not in passed and n in rs[0].get("results", {})}}
    # a change is skipped when none of its checks pass
    skipped = []
    for t in range(1, 31):
        ids = [n for n in sorted({n for r in res["new"] for n in r.get("results", {})}) if n.startswith(f"T{t:02d}")]
        if ids and all(n in summary["new"]["failed"] for n in ids):
            skipped.append(t)
    summary["tickets_with_every_check_failing"] = skipped
    if out:
        Path(out).write_text(json.dumps(summary, indent=1).replace(str(Path.home()), "~"))
    return summary


def code_lines(build):
    n = {"code": 0, "tests": 0}
    for p in Path(build).rglob("*.py"):
        if "__pycache__" in p.parts:
            continue
        lines = sum(1 for l in p.read_text(errors="ignore").splitlines() if l.strip() and not l.strip().startswith("#"))
        n["tests" if "tests" in p.parts else "code"] += lines
    return n


def cell(tree, arm, window):
    base = b.FACING / tree
    budget, timeout = LIMITS[arm]
    name = f"big1-{tree}-{arm}-{window // 1000}k"
    p = Part(name, f"BIG1 cell: tree `{tree}`, arm `{arm}`, auto-compact window {window}.",
               {"experiment": "BIG1", "tree": tree, "arm": arm, "compact_window": window, "model": MODEL,
                "session_limit_usd": budget, "session_limit_seconds": timeout,
                "prompt": b.prompt_file("one.md" if arm == "one" else "change.md")})
    run_session.TIMEOUT = timeout
    work = p.work()
    b.copy(base, work)
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "base")
    ended = []
    if arm == "one":
        for t in sorted(TICKETS.glob("*.md")):
            b.copy(t, work / "tickets" / t.name)
        stream = p.folder.dir / "sessions" / "01-one.stream.jsonl"
        (p.folder.dir / "sessions").mkdir(exist_ok=True)
        # Part.session does not pass a stream file, so call it through a thin wrapper
        orig = run_session.run_session
        run_session.run_session = lambda *a, **k: orig(*a, **k, stream=str(stream))
        try:
            rec = p.session(work, "one", b.prompt_file("one.md"), MODEL, budget, window)
        finally:
            run_session.run_session = orig
        ended.append({"ticket": "all", "subtype": rec["result"] and rec["result"].get("subtype"), "exit": rec["exit_code"]})
    else:
        for t in sorted(TICKETS.glob("*.md")):
            n = int(t.name[:2])
            if sum(r["cost_usd"] for r in p.rows) + budget > float(os.environ.get("BIG1_CELL_BUDGET", "30")):
                print(f"cell budget reached before ticket {n}", flush=True)
                break
            b.copy(t, work / "CHANGE.md")
            rec = p.session(work, f"t{n:02d}", b.prompt_file("change.md"), MODEL, budget, window)
            (work / "CHANGE.md").unlink()
            run_session.git(work, "add", "-A")
            run_session.git(work, "commit", "-qm", f"after {n:02d}")
            ended.append({"ticket": n, "subtype": rec["result"] and rec["result"].get("subtype"), "exit": rec["exit_code"]})
    b.copy(work, p.folder.dir / "tree")
    sc = score(work, p.folder.dir / "scores.json")
    extra = {"scores": {k: (v if k.startswith("tickets") else {kk: vv for kk, vv in v.items() if kk != "why"}) for k, v in sc.items()},
             "lines": code_lines(work), "session_ends": ended, "work": work.name,
             "sessions_over_limit": [r["label"] for r in p.rows if r["subtype"] not in ("success", None)],
             "max_peak_context": max([r["peak_context_tokens"] or 0 for r in p.rows] or [0]),
             "compactions": sum(r["compaction_count"] or 0 for r in p.rows),
             "wall_seconds": round(sum(r["wall_seconds"] for r in p.rows), 1)}
    return p.finish(extra)


def main():
    cmd = sys.argv[1]
    if cmd == "env":
        folder = c.RunFolder("big1-environment", "BIG1: machine record and load sampler for the whole test.\n",
                             {"experiment": "BIG1"})
        out = subprocess.run([sys.executable, str(LAYERS / "env.py")], capture_output=True, text=True).stdout
        folder.write("environment.json", out)
        proc = subprocess.Popen([sys.executable, str(LAYERS / "sampler.py"), "run", str(folder.dir / "load.jsonl"), "--every", "10"],
                                start_new_session=True)
        folder.write("sampler.pid", str(proc.pid))
        print(folder.dir, proc.pid)
        return 0
    if cmd == "cell":
        if c.EXP != "BIG1":
            sys.exit("set BENCH_EXP=BIG1, BENCH_CAP=85 and BENCH_LEDGER")
        try:
            return cell(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 180000)
        except c.CapReached as e:
            print(f"stopped at the cap: {e}")
            return 2
    if cmd == "score":
        print(json.dumps(score(Path(sys.argv[2]).resolve(), sys.argv[3]), indent=1)[:3000])
        return 0
    if cmd == "stop":
        os.kill(int(sys.argv[2]), signal.SIGTERM)
        return 0


if __name__ == "__main__":
    sys.exit(main())
