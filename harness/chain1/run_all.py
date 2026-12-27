#!/usr/bin/env python3
"""CHAIN1: the whole night. Safe to run again: it carries on where it stopped.

usage: BENCH_EXP=CHAIN1 BENCH_CAP=250 python3 harness/chain1/run_all.py [--streams haiku,sonnet] [--no-after]

Order: haiku, sonnet, experts, opus. Within a stream the `none` and the `adr` chain run at the same
time. The opus pair starts only if at least $90 is left under the cap. A chain that fails at t1 is
kept and run once more under the next chain number. Then, for every finished chain: the change
probe, the two blind reads, and the tables (MEASURES.md, QUESTIONS-PARKED.md), rebuilt from the run
folders.

It refuses to start unless the hidden checks' own verification is clean (hidden/chain1/verify.py,
or hidden/chain1/faults/verify.py: exit code 0), the tickets are all there, the toolbox template
exists and its database is up.

Progress is appended to runs/chain1/STATUS-CHAIN1.md; each child's output goes to runs/chain1/logs/."""
import argparse, json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chainlib as k  # noqa: E402
from chainlib import c, toolbox  # noqa: E402
import score, questions  # noqa: E402,E401

HERE = Path(__file__).resolve().parent
OPUS_NEEDS = 90.0
RERUNS = 1                          # a cell whose chain failed at t1 gets this many more chains
VERIFY = ("verify.py", "faults/verify.py")
EXIT = {0: "finished", 2: "stopped", 3: "failed at t1", 4: "stopped for cost"}


def add(path, text):
    """Append text to a file, home paths shortened."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(k.tilde(text))


def status(runs, line):
    add(Path(runs) / "STATUS-CHAIN1.md", f"- {time.strftime('%Y-%m-%d %H:%M:%S')} {line}\n")
    print(k.tilde(line), flush=True)


def child(runs, name, script, *args):
    """One of this folder's scripts as its own process, with the ledger's settings put back (lib drops
    them from this process so that no session sees them; a child of ours is not a session). Its output
    is appended to logs/<name>.log with home paths shortened. Returns the exit code."""
    r = subprocess.run([sys.executable, str(HERE / script), *map(str, args)], capture_output=True, text=True,
                       cwd=c.ROOT, env={**os.environ, **k.KEPT})
    add(Path(runs) / "logs" / f"{name}.log",
        f"--- {k.now()} {script} {' '.join(map(str, args))} (exit {r.returncode})\n{r.stdout}{r.stderr}\n")
    return r.returncode


def verify():
    """(clean, what was said). The other half of the harness owns the script; a clean result is exit 0."""
    script = next((k.HIDDEN / v for v in VERIFY if (k.HIDDEN / v).exists()), None)
    if not script:
        return False, "no verify.py under hidden/chain1/"
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, cwd=c.ROOT)
    return r.returncode == 0, f"{script.relative_to(k.HIDDEN)} exit {r.returncode}: {(r.stdout + r.stderr).strip()[-400:]}"


def preflight():
    """Everything that would waste the night if found out later. Returns the problems, [] when ready."""
    bad = []
    if "BENCH_EXP" not in k.KEPT or "BENCH_CAP" not in k.KEPT:
        bad.append("BENCH_EXP and BENCH_CAP must both be set (BENCH_EXP=CHAIN1 BENCH_CAP=250)")
    if not shutil.which("claude"):
        bad.append("claude is not on PATH")
    missing = [n for n in ["CONTRACT.md", "PROBE.md"] + [f"T{t}.md" for t in range(1, 10)] if not (k.FACING / n).exists()]
    if missing:
        bad.append(f"agent-facing/chain1 lacks {', '.join(missing)}")
    if not (k.HIDDEN / "run_checks.py").exists():
        bad.append("hidden/chain1/run_checks.py is not there")
    if not (toolbox.TEMPLATE / "node_modules").is_dir():
        bad.append("the toolbox template is not built: python3 harness/hi1/toolbox.py build")
    elif not toolbox.db_running():
        bad.append(f"{toolbox.CONTAINER} is not running: python3 harness/hi1/toolbox.py db-up")
    if len(k.adr_files()) != 10:
        bad.append(f"decisions.md gives {len(k.adr_files())} records, not 10")
    if not bad:                      # the slow one last, and only when the rest is right
        clean, said = verify()
        if not clean:
            bad.append(f"the hidden checks are not verified clean ({said})")
    return bad


def state(folder):
    f = Path(folder) / "chain.json"
    return json.loads(f.read_text())["status"] if f.exists() else None


def next_chain(runs, stream, form):
    """(chain number, folder) to run or carry on for a cell, or None when there is nothing to do: it is
    finished, it was stopped for its cost (the owner decides), or it has failed at t1 as often as allowed."""
    for n in range(1, RERUNS + 2):
        folder = Path(runs) / f"{stream}-{form}-{n}"
        s = state(folder)
        if s in ("finished", "stopped_cost"):
            return None
        if s != "failed":
            return n, folder
    return None


def cell(runs, stream, form, run=child):
    """One cell until its chain is finished, stopped, or has failed at t1 as often as allowed."""
    while True:
        todo = next_chain(runs, stream, form)
        if not todo:
            return
        n, folder = todo
        status(runs, f"{folder.name}: start")
        code = run(runs, folder.name, "chain.py", "--stream", stream, "--form", form, "--chain", n, "--out", folder)
        rec = json.loads((folder / "chain.json").read_text()) if (folder / "chain.json").exists() else {}
        status(runs, f"{folder.name}: {EXIT.get(code, f'exit {code}')}; {rec.get('sessions_finished', 0)} sessions, "
                     f"${rec.get('cost_usd', 0):.2f}" + (f"; {rec.get('stopped')}" if rec.get("stopped") else ""))
        if code != 3:
            return


def left():
    return c.CAP - c.spent()


def chains(runs, streams, run=child, left=left):
    for stream in streams:
        if stream == "opus" and left() < OPUS_NEEDS:
            status(runs, f"opus: not started, ${left():.2f} left under the cap (needs ${OPUS_NEEDS:.0f})")
            continue
        with ThreadPoolExecutor(len(k.FORMS)) as pool:
            jobs = [pool.submit(cell, runs, stream, form, run) for form in k.FORMS]
        for j in jobs:
            if j.exception():
                status(runs, f"{stream}: driver error: {type(j.exception()).__name__}: {j.exception()}")


def after_one(runs, folder, run=child):
    """The probe, then the two blind reads, on one finished chain. Each skips itself when already done."""
    for name, script, args, done in (("probe", "probe.py", [], folder / "probe" / "result.json"),
                                     ("reader 1", "blind.py", ["--reader", 1], folder / "blind" / "reader-1.json"),
                                     ("reader 2", "blind.py", ["--reader", 2], folder / "blind" / "reader-2.json")):
        if done.exists():
            continue
        code = run(runs, f"{folder.name}-after", script, "--run", folder, *args)
        status(runs, f"{folder.name}: {name} {'done' if done.exists() else f'not done (exit {code})'}")


def after(runs, run=child):
    done = [p for p in sorted(Path(runs).iterdir()) if state(p) == "finished"]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda p: after_one(runs, p, run), done))
    tables(runs)


def tables(runs):
    """The derived files, rebuilt whole from the run folders."""
    (Path(runs) / "MEASURES.md").write_text(k.tilde(score.report(runs)) + "\n")
    (Path(runs) / "QUESTIONS-PARKED.md").write_text(questions.report(runs))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--streams", default=",".join(k.STREAMS), help="which streams, in the night's order")
    ap.add_argument("--no-after", action="store_true", help="chains only: no probes, blind reads or tables")
    ap.add_argument("--runs", default=str(k.RUNS))
    a = ap.parse_args(argv)
    streams = [s for s in k.STREAMS if s in a.streams.split(",")]
    runs = Path(a.runs).resolve()
    problems = preflight()
    if problems:
        sys.exit("not started:\n" + "\n".join(f"  - {p}" for p in problems))
    runs.mkdir(parents=True, exist_ok=True)
    if shutil.which("caffeinate"):   # keep the Mac awake for as long as this process lives
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    status(runs, f"night started: streams {', '.join(streams)}; ${left():.2f} left of ${c.CAP:.0f} ({c.EXP})")
    chains(runs, streams)
    if not a.no_after:
        after(runs)
    status(runs, f"night ended: ${left():.2f} left of ${c.CAP:.0f}")


if __name__ == "__main__":
    main()
