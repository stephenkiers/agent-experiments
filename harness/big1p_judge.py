#!/usr/bin/env python3
"""BIG1P pass line 4: blind reads of the good and bad trees, three each, and the copied-block count.

usage: big1p_judge.py <name>=<tree> [...]      e.g. good=agent-facing/ch2/big1/good

Each read gets a copy of the tree in a temp folder, with the same REQUEST.md and CONTRACT.md beside it
for every tree (the reader's instructions name those two files). The reader is not told which tree it
has. Set BENCH_EXP, BENCH_CAP and BENCH_LEDGER as for harness/big1p.py."""
import json, shutil, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "ch2"))
import common as c
import slop
import stage2

FACING = c.ROOT / "agent-facing" / "ch2"
SCORES = ("rules_apart", "domain_words", "small_parts", "maintainable")


def staged(tree, dest):
    shutil.copytree(tree, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", "data", "*.md"))
    for name in ("REQUEST.md", "CONTRACT.md"):
        (dest / name).write_text("\n\n".join((FACING / part / name).read_text()
                                             for part in ("signup", "domains/all3")))
    for extra in Path(tree).glob("*.md"):
        if extra.name == "README.md":
            shutil.copy(extra, dest / extra.name)


def main(pairs):
    trees = {name: Path(path).resolve() for name, path in (p.split("=", 1) for p in pairs)}
    folder = c.RunFolder("big1p-judge", "# BIG1P: judge\n\nThree blind reads of each tree.\n\nSpec: "
                         "`queue/tests/070-BIG1P.md`. Harness: `harness/big1p_judge.py`.\n",
                         {"experiment": "BIG1P", "part": "judge", "cap_usd": c.CAP,
                          "trees": {n: str(t.relative_to(c.ROOT)) for n, t in trees.items()}})
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, tree in trees.items():
            staged(tree, Path(tmp) / name)
        jobs = [(name, i) for name in trees for i in (1, 2, 3)]
        with ThreadPoolExecutor(3) as pool:
            reads = list(pool.map(lambda j: (j, stage2.judge(Path(tmp) / j[0], f"big1p-judge-{j[0]}-{j[1]}")), jobs))
    for name, tree in trees.items():
        mine = [r for (n, _), r in reads if n == name]
        totals = [sum(r["scores"][k] for k in SCORES) for r in mine if r["scores"]]
        copied = slop.copies(tree)
        out[name] = {"totals_of_20": totals, "mean": round(sum(totals) / len(totals), 2) if totals else None,
                     "copied_blocks": copied["blocks"], "copied_lines": copied["lines"],
                     "code_lines": sum(len(slop.code_line_numbers(p.read_text(errors="ignore")))
                                       for p in slop.sources(tree)),
                     "cost_usd": round(sum(r["cost_usd"] for r in mine), 4), "reads": mine}
    folder.finish(out)
    print(folder.dir.name, json.dumps({n: {k: v for k, v in r.items() if k != "reads"} for n, r in out.items()}))


if __name__ == "__main__":
    main(sys.argv[1:])
