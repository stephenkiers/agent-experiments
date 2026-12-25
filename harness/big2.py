#!/usr/bin/env python3
"""BIG2 (queue/tests/130-BIG2.md): build and probe BIG1-2's instrument. Every model call goes through
here (via big1p's Part), so the ledger holds each session's whole limit and refuses to pass the cap.

usage: big2.py env | stop | <part> ...      (parts are added below)

Run with BENCH_EXP=BIG2 BENCH_CAP=250 BENCH_LEDGER=<repo>/private/ch2-spend.jsonl."""
import json, os, shutil, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import big1p as b  # noqa: E402  (pops the BENCH_* variables after common has read them)
import common as c  # noqa: E402
import run_session  # noqa: E402

LAYERS = c.ROOT / "experiments" / "devtools-exemption-speed" / "layers"
FACING = c.ROOT / "agent-facing" / "ch2" / "big2"
HIDDEN = c.ROOT / "hidden" / "ch2" / "big2"
PROMPTS = HERE / "big2_prompts"
MODEL = "claude-sonnet-5-5"       # builders: the full id, never an alias


class Part(b.Part):
    def __init__(self, part, about, manifest):
        self.folder = c.RunFolder(f"big2-{part}", f"# BIG2: {part}\n\n{about}\n\nSpec: `queue/tests/130-BIG2.md`. Harness: `harness/big2.py`.\n",
                                  {"experiment": "BIG2", "part": part, "cap_usd": c.CAP, **manifest})
        self.log = c.StepLog(self.folder.dir)
        self.rows, self.n = [], 0


def prompt_file(name):
    return (PROMPTS / name).read_text()


def env():
    folder = c.RunFolder("big2-environment", "BIG2: machine record and load sampler for the whole test.\n", {"experiment": "BIG2"})
    out = subprocess.run([sys.executable, str(LAYERS / "env.py")], capture_output=True, text=True).stdout
    folder.write("environment.json", out)
    proc = subprocess.Popen([sys.executable, str(LAYERS / "sampler.py"), "run", str(folder.dir / "load.jsonl"), "--every", "10"],
                            start_new_session=True)
    folder.write("sampler.pid", str(proc.pid))
    print(folder.dir, proc.pid)


def stop_sampler():
    for d in sorted((c.ROOT / "runs/ch2").glob("*big2-environment")):
        pid = (d / "sampler.pid").read_text().strip() if (d / "sampler.pid").exists() else None
        if pid:
            try:
                os.killpg(int(pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError, ValueError):
                pass
            print("stopped sampler", pid)


QUOTA = {
    "31-60": "Quota for tickets 31 to 60 (30 tickets): state FOUR new standing rules, each once, in tickets 31 to 40 (each a plain rule beginning from now on, everywhere observable from outside, and each one applying in at least five places by ticket 60, such as the export, mails, who is told, how money is rounded, whose date is used, what a member may see); then FIVE standing-rule dependents (tickets 51 to 60, depending on a rule stated in 31 to 40 or in AUTHOR-NOTES.md, not restating it), THREE ripples and THREE quiet traps, and no reversals. The rest are ordinary but hard tickets that also create places where the new rules apply.",
    "61-90": "Quota for tickets 61 to 90 (30 tickets): FIVE standing-rule dependents (rules from 01 to 30 or from 31 to 60, at least 20 earlier), EIGHT reversals (two each of the four rules stated in tickets 31 to 40 in your predecessor's notes, each at least 25 tickets after the rule), FIVE ripples and FIVE quiet traps; the other seven are ordinary but hard.",
}


def tickets2(first, last, budget="8"):
    first, last, budget = int(first), int(last), float(budget)
    key = f"{first}-{last}"
    notes = f"NOTES-{first}-{last}.md"
    before = first - 1
    extra = "" if first == 31 else (f"NOTES-31-60.md holds the notes the author of tickets 31 to 60 wrote (rules stated, places, retention checks); "
                                    "reversals must use the rules stated in tickets 31 to 40 and named there.")
    ret = "two" if first == 61 else "one or two"
    prompt = prompt_file("tickets2.md").format(first=f"{first:02d}", last=f"{last:02d}", before=f"{before:02d}", quota=QUOTA[key],
                                               notes=notes, retention=ret, extra_inputs=extra)
    p = Part(f"tickets-{first:02d}", f"Opus writes tickets {first} to {last}.", {"budget_usd": budget, "prompt": prompt})
    work = p.work()
    b.copy(HIDDEN / "reference30", work / "service")
    for name, src in b.CONTRACTS.items():
        b.copy(src, work / name)
    b.copy(FACING / "tickets", work / "tickets")
    b.copy(HIDDEN / "AUTHOR-NOTES.md", work / "AUTHOR-NOTES.md")
    if first > 31:
        b.copy(HIDDEN / "NOTES-31-60.md", work / "NOTES-31-60.md")
    p.session(work, f"tickets-{first:02d}", prompt, "opus", budget)
    new = sorted((work / "tickets").glob("*.md"))
    new = [t for t in new if first <= int(t.name[:2]) <= last]
    for t in new:
        b.copy(t, FACING / "tickets" / t.name)
        b.copy(t, p.folder.dir / "tickets" / t.name)
    if (work / notes).exists():
        b.copy(work / notes, HIDDEN / notes)
        b.copy(work / notes, p.folder.dir / notes)
    return p.finish({"tickets": [t.name for t in new], "work": work.name})


def chain(name, base, first, last, window, per_session="1.5", total="40", out_trees=True):
    """One fresh Sonnet session per ticket, in order, on one tree. The tree after each ticket is kept
    in the run folder under trees/. Used for the reference build."""
    first, last, window, per_session, total = int(first), int(last), int(window), float(per_session), float(total)
    base = Path(base).resolve()
    p = Part(name, f"One fresh Sonnet session per ticket, tickets {first} to {last}, on {base.name}.",
             {"budget_usd": total, "per_session_usd": per_session, "compact_window": window, "model": MODEL,
              "prompt": prompt_file("change.md"), "first": first, "last": last, "base": str(base.relative_to(c.ROOT))})
    work = p.work()
    b.copy(base, work)
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "base")
    done = []
    for t in sorted((FACING / "tickets").glob("*.md")):
        n = int(t.name[:2])
        if not first <= n <= last:
            continue
        if sum(r["cost_usd"] for r in p.rows) + per_session > total:
            print(f"budget reached before ticket {n}", flush=True)
            break
        b.copy(t, work / "CHANGE.md")
        p.session(work, f"t{n:02d}", prompt_file("change.md"), MODEL, per_session, window)
        (work / "CHANGE.md").unlink()
        run_session.git(work, "add", "-A")
        run_session.git(work, "commit", "-qm", f"after {n:02d}")
        b.copy(work, p.folder.dir / "trees" / f"{n:02d}")
        done.append(n)
    return p.finish({"tickets_done": done, "work": work.name})


PARTS = {"tickets2": tickets2, "chain": chain}


def main():
    cmd = sys.argv[1]
    if cmd == "env":
        return env()
    if cmd == "stop":
        return stop_sampler()
    if c.EXP != "BIG2":
        sys.exit("set BENCH_EXP=BIG2, BENCH_CAP=250 and BENCH_LEDGER")
    try:
        return PARTS[cmd](*sys.argv[2:])
    except c.CapReached as e:
        print(f"stopped at the cap: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
