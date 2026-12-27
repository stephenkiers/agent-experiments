#!/usr/bin/env python3
"""CHAIN1: prove the hidden checks. Every check must pass on the reference build, and every check
must fail on its own seeded fault (faults.py). Prints a table and exits non-zero if either fails.

usage: verify.py [--jobs 6] [--only T2-03,T2-04] [--also]

--also runs every check against every fault (slow) and lists what else each fault trips.
The work is done on scratch copies outside this repository; the reference is not touched.
Needs the toolbox Postgres (python3 harness/hi1/toolbox.py db-up). No model is called."""
import argparse, queue, secrets, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import run_checks  # noqa: E402
from faults import FAULTS  # noqa: E402

REFERENCE = HERE.parent / "reference"
SKIP = shutil.ignore_patterns("node_modules", "dist", ".git", "*.backup.json")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--only", default="")
    ap.add_argument("--also", action="store_true")
    a = ap.parse_args(argv)
    only = {c.strip() for c in a.only.split(",") if c.strip()}
    ids = [c[0] for c in run_checks.lib.CHECKS]
    problems = []
    by_check = {}
    for f in FAULTS:
        by_check.setdefault(f[0], []).append(f)
    for i in ids:
        if len(by_check.get(i, [])) != 1:
            problems.append(f"{i}: has {len(by_check.get(i, []))} faults, wants exactly 1")
    for i in by_check:
        if i not in ids:
            problems.append(f"{i}: a fault for a check that does not exist")
    for check_id, file, find, put, what in FAULTS:
        n = (REFERENCE / file).read_text().count(find)
        if n != 1:
            problems.append(f"{check_id}: the text to change is in {file} {n} times, wants exactly 1")

    # Scratch: one node_modules above the copies, so every copy finds the packages without a link.
    scratch = run_checks.WORK / "verify-scratch" / f"{time.strftime('%m%d%H%M%S')}-{secrets.token_hex(3)}"
    scratch.mkdir(parents=True)
    try:
        shutil.copytree(run_checks.toolbox.TEMPLATE / "node_modules", scratch / "node_modules", symlinks=True)
        clean = scratch / "clean"
        shutil.copytree(REFERENCE, clean, ignore=SKIP)
        ref = run_checks.run(clean, only=only or None, jobs=a.jobs, in_place=True)
        on_reference = {c["id"]: c for c in ref["checks"]}
        if not ref["build_ok"]:
            problems.append("the reference does not build: " + ref["build_detail"])

        workers = queue.Queue()
        for n in range(a.jobs):
            shutil.copytree(REFERENCE, scratch / f"w{n}", ignore=SKIP)
            workers.put(scratch / f"w{n}")

        def with_fault(fault):
            check_id, file, find, put, what = fault
            tree = workers.get()
            path = tree / file
            original = path.read_text()
            try:
                path.write_text(original.replace(find, put, 1))
                r = run_checks.run(tree, only=None if a.also else {check_id}, jobs=1, in_place=True)
            finally:
                path.write_text(original)
                workers.put(tree)
            own = [c for c in r["checks"] if c["id"] == check_id]
            others = [c["id"] for c in r["checks"] if not c["passed"] and c["id"] != check_id]
            return check_id, r["build_ok"], (own[0] if own else None), others

        todo = [f for f in FAULTS if (not only or f[0] in only) and f[0] in ids]
        with ThreadPoolExecutor(a.jobs) as pool:
            on_fault = {r[0]: r for r in pool.map(with_fault, todo)}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    what_of = {f[0]: f[4] for f in FAULTS}
    print(f"{'check':7} {'reference':10} {'own fault':10} fault")
    ref_pass = fault_fail = 0
    shown = [i for i in ids if not only or i in only]
    for i in shown:
        r = on_reference.get(i)
        ref_ok = bool(r and r["passed"])
        ref_pass += ref_ok
        if not ref_ok:
            problems.append(f"{i}: fails on the reference: {r['detail'] if r else 'not run'}")
        f = on_fault.get(i)
        if f is None:
            caught, word = False, "NO FAULT"
        elif not f[1]:
            caught, word = False, "NO BUILD"
            problems.append(f"{i}: its fault breaks the build, so it proves nothing")
        else:
            caught = f[2] is not None and not f[2]["passed"]
            word = "fails" if caught else "PASSES"
            if not caught:
                problems.append(f"{i}: passes on its own fault ({what_of.get(i)})")
        fault_fail += caught
        line = f"{i:7} {'passes' if ref_ok else 'FAILS':10} {word:10} {what_of.get(i, '')}"
        if a.also and f and f[3]:
            line += f"  [also trips {len(f[3])}: {' '.join(f[3][:6])}{' ...' if len(f[3]) > 6 else ''}]"
        print(line)
    print()
    print(f"checks: {len(shown)}   pass on the reference: {ref_pass}/{len(shown)}   fail on their own fault: {fault_fail}/{len(shown)}")
    for p in problems:
        print("PROBLEM " + run_checks.tilde(p))
    print("VERIFY OK" if not problems else f"VERIFY FAILED ({len(problems)} problems)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
