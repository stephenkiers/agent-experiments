#!/usr/bin/env python3
"""CHAIN1: the change probe on one finished chain's final tree.

usage: probe.py --run runs/chain1/<stream>-<form>-<N> [--allowance DOLLARS]

The final tree is cloned into a new work folder outside this repository, as it is: history, and
docs/adr/ where the chain had it. One fresh Sonnet session gets PROBE.md, the command contract and
the fixed lines every cell gets (no records line, no plan), whatever the chain's own cell was. Then
the hidden checks run for the probe (ticket 10) and for tickets 1 to 9. The record goes to
`probe/` in the run folder: cost, turns, the probe's checks, the earlier checks, and which checks
that passed after t9 no longer pass.

A probe that has its result is not run again. Run with BENCH_EXP=CHAIN1 BENCH_CAP=250."""
import argparse, json, shutil, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chainlib as k  # noqa: E402
from chainlib import c  # noqa: E402

ALLOWANCE = 6.0
AS_CELL = ("sonnet", "none")        # the fixed lines the probe gets: the plain ones


def finished_chain(run):
    """chain.json of a finished chain, and the folder its final tree is in."""
    run = Path(run).resolve()
    rec = json.loads((run / "chain.json").read_text())
    if rec["status"] != "finished":
        sys.exit(f"{run.name} is not finished ({rec['status']})")
    main = Path(rec["work"]).expanduser() / "main"
    if not (main / ".git").exists():
        sys.exit(f"the chain's final tree {k.tilde(str(main))} is gone")
    return run, rec, main


def ticket(facing=None):
    return k.ticket_text(k.facing("PROBE.md", facing), k.facing("CONTRACT.md", facing), *AS_CELL)


def probe(run, allowance=ALLOWANCE, box=None, checks=None, session=None, facing=None):
    """Run the probe on one finished chain. Returns its record (the stored one if it already ran)."""
    run, rec, main = finished_chain(run)
    out = run / "probe"
    if (out / "result.json").exists():
        return json.loads((out / "result.json").read_text())
    box, checks, session = box or k.Toolbox(), checks or k.run_checks, session or k.session
    if out.exists():                # a probe that was cut short: kept under another name
        out.rename(out.with_name(f"probe.interrupted-{time.strftime('%Y%m%d-%H%M%S')}"))
    c.room(allowance)
    k.outside(k.WORKROOT).mkdir(parents=True, exist_ok=True)
    job = Path(tempfile.mkdtemp(prefix=f"job-{time.strftime('%Y%m%d-%H%M%S')}-", dir=k.WORKROOT)).resolve()
    job.chmod(0o755)
    tree = k.clone_at(main, job / "main", rec["final_commit"])
    box.modules(tree)
    text = ticket(facing)
    (tree / "TICKET.md").write_text(text)
    database, env = box.database()
    tag = f"chain1-{rec['stream']}-{rec['form']}-{rec['chain']}-probe"
    row = session(tree, out / "session.json", "probe", k.PROMPT, k.PROBE_MODEL, allowance, tag, env=env,
                  settings=box.settings)
    k.write(out / "reply.md", row.pop("text"))
    if not k.ran(row):
        k.write(out / "did-not-run.json", row)
        sys.exit(f"the probe session did not run (exit code {row['exit_code']}); nothing is counted for it")
    aside = k.take_aside(tree, out)
    copy = job / "check"
    k.export(tree, aside["commit"], copy)
    box.modules(copy)
    try:
        result = checks(copy, list(range(1, k.PROBE_TICKET + 1)))
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    k.write(out / "checks.json", result)
    after_t9 = json.loads((run / "sessions" / "11-t9" / "result.json").read_text())["checks"]["passed_ids"]
    row.update(cell=run.name, ticket_sha256=k.sha(text), fixed_lines=k.fixed_lines(*AS_CELL), work=str(job),
               database=database, started_from=rec["final_commit"], commit=aside["commit"],
               harness_committed=aside["harness_committed"], moved_out=aside["moved"],
               questions=len(k.question_entries((out / "QUESTIONS.md").read_text() if (out / "QUESTIONS.md").exists() else "")),
               checks=k.tally(result, [k.PROBE_TICKET], after_t9), at=k.now())
    if result.get("error"):
        k.write(out / "checks-did-not-run.json", row)
        sys.exit(f"the hidden checks did not run after the probe: {result['error'][-300:]}")
    k.write(out / "result.json", row)
    return json.loads((out / "result.json").read_text())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--allowance", type=float, default=ALLOWANCE)
    a = ap.parse_args(argv)
    row = probe(a.run, a.allowance)
    ch = row["checks"]
    print(f"{row['cell']} probe: {ch['new_passed']}/{ch['new_total']} probe checks, {ch['earlier_passed']}/"
          f"{ch['earlier_total']} earlier, {len(ch['regressions'])} regressions, ${row['cost_usd']:.2f}, {row['turns']} turns")


if __name__ == "__main__":
    main()
