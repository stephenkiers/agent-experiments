#!/usr/bin/env python3
"""Run every variant against the meals checks.

usage: run_variants.py [--only M1,M7] [--jobs 3] [--keep]

A variant is a folder `<id>-wrong[N]` or `<id>-alt[N]` holding `edits.json`:
  {"note": "...", "edits": [{"file", "old", "new"} | {"move": [from, to]}, ...], "only": ["M5", ...]}
`file` is relative to the build root (so `club/meals.py`), `old` must occur exactly once in it.
`only` (optional) lists the decisions to run; the default is the variant's own id.

For each variant: a temporary copy of golden plus reference, the edits applied, then
`checks.py --only <ids>`. A `-wrong` variant (the likeliest wrong reading of the decision) must make
its own decision fail; an `-alt` variant (a right reading shaped differently) must make every
decision it runs pass. The unmodified reference must pass everything first. Exit 0 only if all hold."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOMAIN = HERE.parent
GOLDEN = DOMAIN.parent.parent / "signup" / "golden"
REFERENCE = DOMAIN / "reference"
CHECKS = DOMAIN / "checks.py"
IGNORE = shutil.ignore_patterns("__pycache__", ".git")


def build(dest):
    shutil.copytree(GOLDEN, dest, ignore=IGNORE)
    shutil.copytree(REFERENCE, dest, ignore=IGNORE, dirs_exist_ok=True)


def apply(root, edits):
    for edit in edits:
        if "move" in edit:
            src, dst = (root / p for p in edit["move"])
            src.rename(dst)
            continue
        path = root / edit["file"]
        text = path.read_text()
        n = text.count(edit["old"])
        if n != 1:
            raise SystemExit(f"{edit['file']}: the text to replace occurs {n} times, not once:\n{edit['old']}")
        path.write_text(text.replace(edit["old"], edit["new"]))


def run_checks(root, ids):
    out = Path(tempfile.mkdtemp(prefix="meals-variant-out-")) / "r.json"
    proc = subprocess.run([sys.executable, str(CHECKS), str(root), "--only", ",".join(ids), "--jobs", "2",
                           "--json", str(out)], capture_output=True, text=True, check=False)
    try:
        return json.loads(out.read_text())["results"]
    except (OSError, ValueError, KeyError):
        raise SystemExit(f"checks.py gave no result for {ids}: {proc.stderr[-400:]}")
    finally:
        shutil.rmtree(out.parent, ignore_errors=True)


def judge(folder):
    """Returns (name, ok, line)."""
    name = folder.name
    spec = json.loads((folder / "edits.json").read_text())
    own = name.split("-")[0]
    wrong = "-wrong" in name
    ids = spec.get("only") or [own]
    tmp = Path(tempfile.mkdtemp(prefix="meals-variant-"))
    try:
        root = tmp / "b"
        build(root)
        apply(root, spec["edits"])
        results = run_checks(root, ids)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if wrong:
        r = results[own]
        ok = not r["passed"]
        line = f"{'ok  ' if ok else 'BAD '} {name:12} wrong -> " + (
            f"fails ({r['tag']}): {r['why'][:90]}" if ok else "PASSES, it should fail")
    else:
        bad = [i for i in ids if not results[i]["passed"]]
        ok = not bad
        line = f"{'ok  ' if ok else 'BAD '} {name:12} alt   -> " + (
            f"passes {','.join(ids)}" if ok else "fails " + "; ".join(f"{i}: {results[i]['why'][:90]}" for i in bad))
    return name, ok, line


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated decision ids")
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    wanted = set(a.only.split(",")) if a.only else None
    tmp = Path(tempfile.mkdtemp(prefix="meals-variant-base-"))
    try:
        build(tmp / "b")
        base = run_checks(tmp / "b", _ids())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    broken = sorted(k for k, r in base.items() if not r["passed"])
    print(f"{'ok  ' if not broken else 'BAD '} reference unmodified: " +
          ("all pass" if not broken else f"fails {broken}"))
    folders = sorted(p for p in HERE.iterdir() if (p / "edits.json").is_file()
                     and (not wanted or p.name.split("-")[0] in wanted))
    with ThreadPoolExecutor(max(1, a.jobs)) as pool:
        judged = list(pool.map(judge, folders))
    for _, _, line in judged:
        print(line)
    bad = [n for n, ok, _ in judged if not ok]
    print(f"{len(judged) - len(bad)} of {len(judged)} variants behave as expected"
          + (f"; unexpected: {', '.join(bad)}" if bad else ""))
    return 1 if bad or broken else 0


def _ids():
    sys.path.insert(0, str(DOMAIN))
    import checks
    return list(checks.CHECKS)


if __name__ == "__main__":
    sys.exit(main())
