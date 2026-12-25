#!/usr/bin/env python3
"""BIG2 (queue/tests/130-BIG2.md): build and probe BIG1-2's instrument. Every model call goes through
here (via big1p's Part), so the ledger holds each session's whole limit and refuses to pass the cap.

usage: big2.py env | stop | <part> ...      (parts are added below)

Run with BENCH_EXP=BIG2 BENCH_CAP=250 BENCH_LEDGER=<repo>/private/ch2-spend.jsonl."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, time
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


def kit(work):
    """The check registry and helpers, laid out as under hidden/ch2/."""
    for name in ("lib.py", "checks.py", "old-export.json"):
        b.copy(HIDDEN / name, work / "kit/big2" / name)
    b.copy(HIDDEN / "checks", work / "kit/big2/checks")
    for name in ("club.py", "changes.py", "old-export.json"):
        b.copy(c.ROOT / "hidden/ch2/signup/tests" / name, work / "kit/signup/tests" / name)


def author_inputs(work, tree):
    b.copy(tree, work / "service")
    for name, src in b.CONTRACTS.items():
        b.copy(src, work / name)
    b.copy(FACING / "tickets", work / "tickets")
    for n in ("AUTHOR-NOTES.md", "NOTES-31-60.md", "NOTES-61-90.md"):
        if (HIDDEN / n).exists():
            b.copy(HIDDEN / n, work / n)


def checks2(first, last, budget="8"):
    first, last, budget = int(first), int(last), float(budget)
    name = f"t{first:02d}_{last:02d}.py"
    prompt = prompt_file("checks2.md").format(first=first, last=last, only=",".join(f"T{n:02d}" for n in range(first, last + 1)))
    p = Part(f"checks-{first:02d}", f"Opus writes the checks for tickets {first} to {last}.", {"budget_usd": budget, "prompt": prompt})
    work = p.work()
    author_inputs(work, HIDDEN / "reference30")
    kit(work)
    p.session(work, f"checks-{first:02d}", prompt, "opus", budget)
    out = work / "kit/big2/checks" / name
    if out.exists():
        b.copy(out, p.folder.dir / name)
        b.copy(out, HIDDEN / "checks" / name)
    return p.finish({"written": out.exists(), "work": work.name})


def proof2(kind, first, last, tree, budget="8"):
    """Opus writes seeded faults (one per check of tickets first..last) or equivalent rewrites (all
    wording/export checks) against the reference tree."""
    first, last, budget, tree = int(first), int(last), float(budget), Path(tree).resolve()
    if kind == "faults":
        prompt = prompt_file("faults2.md").format(first=first, last=last)
    else:
        sys.path.insert(0, str(HIDDEN))
        import checks as runner
        names = ", ".join(sorted(n for n, f in runner.load().items() if f.tags and first <= f.ticket <= last))
        prompt = prompt_file("rewrites2.md").format(names=names)
    p = Part(f"{kind}-{first:02d}", f"Opus writes {kind} for checks of tickets {first} to {last}.",
             {"budget_usd": budget, "prompt": prompt, "base": str(tree.relative_to(c.ROOT))})
    work = p.work()
    author_inputs(work, tree)
    kit(work)
    b.copy(HERE / "big2_prove.py", work / "kit/big2/prove.py")
    b.copy(tree.parent, work / "kit/big2/trees")   # the reference as it stood after each ticket, fixes applied
    (work / "kit/big2" / kind).mkdir()
    p.session(work, f"{kind}-{first:02d}", prompt, "opus", budget)
    for f in sorted((work / "kit/big2" / kind).glob("*.json")):
        b.copy(f, p.folder.dir / kind / f.name)
        b.copy(f, HIDDEN / kind / f.name)
    for f in sorted((work / "kit/big2").glob("*.md")):
        b.copy(f, p.folder.dir / f.name)
    return p.finish({"written": len(list((work / "kit/big2" / kind).glob("*.json"))), "work": work.name})


def bad2(budget="15", base=None, prompt_name="bad2.md"):
    """Opus aims the degradation at the tickets (design 4.3), starting from the good tree after ticket 30."""
    budget = float(budget)
    prompt = prompt_file(prompt_name)
    p = Part("bad", "Opus writes the bad tree, aimed at the tickets.", {"budget_usd": budget, "prompt": prompt, "base": base or "good"})
    work = p.work()
    b.copy(Path(base).resolve() if base else FACING / "good", work / "service")
    for name, src in b.CONTRACTS.items():
        b.copy(src, work / name)
    b.copy(FACING / "tickets", work / "tickets")
    for n in ("AUTHOR-NOTES.md", "NOTES-31-60.md", "NOTES-61-90.md"):
        if (HIDDEN / n).exists():
            b.copy(HIDDEN / n, work / n)
    p.session(work, "bad", prompt, "opus", budget)
    b.copy(work / "service", p.folder.dir / "tree")
    for f in work.glob("*.md"):
        if f.name not in b.CONTRACTS and not f.name.startswith(("NOTES-", "AUTHOR")):
            b.copy(f, p.folder.dir / f.name)
    shutil.rmtree(FACING / "bad", ignore_errors=True)
    b.copy(work / "service", FACING / "bad")
    return p.finish({"work": work.name})


def score_commits(work, out, jobs=10, only=None):
    """Score every commit of a probe build with the checks due at its ticket (checks.py --commit N).
    A commit's ticket is the number in its message ("after 07"); the last commit for a ticket counts."""
    sys.path.insert(0, str(HIDDEN))
    import checks as runner
    log = run_session.git(work, "log", "--reverse", "--format=%H %s").stdout.splitlines()
    by_ticket = {}
    for line in log:
        h, _, msg = line.partition(" ")
        m = re.search(r"\b(\d{1,2})\b", msg)
        if m and 1 <= int(m.group(1)) <= 90:
            by_ticket[int(m.group(1))] = h
    rows, names = {}, runner.load()
    for n in sorted(by_ticket):
        if only and n not in only:
            continue
        tmp = Path(tempfile.mkdtemp(prefix="club-commit-"))
        try:
            run_session.git(work, "worktree", "add", "-q", "--detach", str(tmp / "tree"), by_ticket[n])
            res = runner.run(tmp / "tree", commit=n, jobs=jobs)
        finally:
            run_session.git(work, "worktree", "remove", "--force", str(tmp / "tree"))
            shutil.rmtree(tmp, ignore_errors=True)
        rows[n] = {"commit": by_ticket[n], "due": len(res["results"]), "failed": res["failed"],
                   "retention_due": sum(names[k].retention for k in res["results"]),
                   "retention_failed": [k for k in res["failed"] if names[k].retention]}
        print(n, rows[n]["due"], len(rows[n]["failed"]), len(rows[n]["retention_failed"]), flush=True)
    Path(out).write_text(json.dumps({"tickets_committed": sorted(by_ticket), "missing": [n for n in range(1, 91) if n not in by_ticket],
                                     "per_commit": rows}, indent=1))
    return rows


def probe(tree, window="180000"):
    """One build of `one` on a tree, per-ticket commits, scored at every commit and at the end."""
    window = int(window)
    budget, timeout = float(os.environ.get("BIG2_PROBE_LIMIT", "50")), 6 * 3600
    base = FACING / tree
    name = f"probe-{tree}-one-{window // 1000}k"
    p = Part(name, f"Probe build (not a BIG1-2 result): tree `{tree}`, one session, window {window}.",
             {"tree": tree, "arm": "one", "compact_window": window, "model": MODEL, "session_limit_usd": budget,
              "prompt": prompt_file("one.md")})
    run_session.TIMEOUT = timeout
    work = p.work()
    b.copy(base, work)
    run_session.git(work, "init", "-q", "-b", "main")
    run_session.git(work, "add", "-A")
    run_session.git(work, "commit", "-qm", "base")
    b.copy(FACING / "tickets", work / "tickets")
    (p.folder.dir / "sessions").mkdir(exist_ok=True)
    stream = p.folder.dir / "sessions" / "01-one.stream.jsonl"
    orig = run_session.run_session
    run_session.run_session = lambda *a, **k: orig(*a, **k, stream=str(stream))
    try:
        rec = p.session(work, "one", prompt_file("one.md"), MODEL, budget, window)
    finally:
        run_session.run_session = orig
    b.copy(work, p.folder.dir / "tree")
    score_commits(work, p.folder.dir / "per-commit.json")
    return p.finish({"work": work.name, "subtype": rec["result"] and rec["result"].get("subtype")})


def ref_failures(trees, out=None, jobs=10, with_fixes=True):
    """Checks that fail on the final reference (trees/90, fixes applied) and, for checks written with
    until=M, on trees/(M-1). Free: no model call."""
    sys.path.insert(0, str(HERE))
    import big2_reference as ref
    sys.path.insert(0, str(HIDDEN))
    import checks as runner
    trees = Path(trees)
    names = runner.load()
    res = {"final": {}, "until": {}}
    tmp = Path(tempfile.mkdtemp(prefix="club-ref-"))
    try:
        last = ref.build(trees / "90", tmp / "90") if with_fixes else trees / "90"
        r = runner.run(last, jobs=jobs)
        res["final"] = {"due": len(r["results"]), "failed": {n: r["results"][n]["why"][:300] for n in r["failed"]}}
        for n, f in sorted(names.items()):
            if f.until:
                m = f.until - 1
                d = trees / f"{m:02d}"
                if with_fixes:
                    d = tmp / f"{m:02d}"
                    if not d.exists():
                        ref.build(trees / f"{m:02d}", d)
                rr = runner.run(d, only={n}, jobs=1)
                res["until"][n] = {"at": m, "ok": rr["results"][n]["ok"], "why": rr["results"][n]["why"][:300]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if out:
        Path(out).write_text(json.dumps(res, indent=1))
    return res


def repair(trees, budget="12"):
    budget, trees = float(budget), Path(trees).resolve()
    prompt = prompt_file("repair2.md")
    p = Part("repair", "Opus repairs the checks and the reference after the first scoring.", {"budget_usd": budget, "prompt": prompt})
    work = p.work()
    author_inputs(work, trees / "90")
    kit(work)
    b.copy(HERE / "big2_apply_fixes.py", work / "kit/big2/apply_fixes.py")
    b.copy(trees, work / "kit/big2/trees")
    fails = ref_failures(trees, with_fixes=True)
    (work / "kit/big2/failures.json").write_text(json.dumps(fails, indent=1))
    p.session(work, "repair", prompt, "opus", budget)
    for f in sorted((work / "kit/big2/checks").glob("*.py")):
        if (HIDDEN / "checks" / f.name).read_text() != f.read_text():
            b.copy(f, HIDDEN / "checks" / f.name)
            b.copy(f, p.folder.dir / "checks" / f.name)
    fx = work / "kit/big2/reference-fixes-31-90.json"
    if fx.exists():
        b.copy(fx, HIDDEN / fx.name)
        b.copy(fx, p.folder.dir / fx.name)
    for f in sorted((work / "kit/big2").glob("*.md")):
        b.copy(f, p.folder.dir / f.name)
    b.copy(work / "kit/big2/failures.json", p.folder.dir / "failures-before.json")
    return p.finish({"work": work.name})


PARTS = {"tickets2": tickets2, "chain": chain, "checks2": checks2, "proof2": proof2, "bad2": bad2, "probe": probe, "repair": repair}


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
