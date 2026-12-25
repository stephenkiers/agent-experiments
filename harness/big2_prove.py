#!/usr/bin/env python3
"""BIG2's proofs by edit: every seeded fault must trip the checks it names, and every equivalent
rewrite must still pass them. No model call.

usage: big1p_prove.py <reference-tree> [--json out.json] [--only faults|rewrites]

An edit file is {"note": "...", "only": ["T01a"], "edits": [{"file", "old", "new"}]}; each `old` must
occur exactly once. They live in hidden/ch2/big2/faults/ and hidden/ch2/big2/rewrites/."""
import argparse, json, os, shutil, sys, tempfile
from pathlib import Path

HIDDEN = Path(os.environ.get("BIG1_KIT") or Path(__file__).resolve().parent.parent / "hidden" / "ch2" / "big2").resolve()
sys.path.insert(0, str(HIDDEN))
sys.dont_write_bytecode = True
import checks  # noqa: E402


def apply(tree, spec, dest):
    shutil.copytree(tree, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", "data", "tests"))
    for e in spec["edits"]:
        path = dest / e["file"]
        if "old" not in e or not e["old"]:
            if path.exists():
                return f"{e['file']}: a new-file edit, but the file is there"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(e["new"])
            continue
        text = path.read_text()
        if text.count(e["old"]) != 1:
            return f"{e['file']}: `old` occurs {text.count(e['old'])} times"
        path.write_text(text.replace(e["old"], e["new"]))
    return None


def prove(tree, kind, trees=None):
    want_fail = kind == "faults"
    out = {}
    for f in sorted((HIDDEN / kind).glob("*.json")):
        tmp = Path(tempfile.mkdtemp(prefix="club-prove-"))
        try:
            spec = json.loads(f.read_text())
            base = tree
            if spec.get("at"):      # a check due only up to a reversal is proved on the tree just before it
                if not trees:
                    out[f.stem] = {"ok": False, "why": "spec has `at` but no --trees", "only": spec.get("only")}
                    continue
                base = Path(trees) / f"{int(spec['at']):02d}"
            problem = apply(base, spec, tmp / "build")
            if problem:
                out[f.stem] = {"ok": False, "why": problem, "only": spec.get("only")}
                continue
            res = checks.run(tmp / "build", only=set(spec["only"]), jobs=4)
            wrong = res["passed"] if want_fail else res["failed"]
            missing = sorted(set(spec["only"]) - set(res["results"]))
            out[f.stem] = {"ok": not wrong and not missing, "only": spec["only"],
                           "why": "" if not wrong and not missing else
                           f"{'still passed' if want_fail else 'failed'}: {wrong} {missing}",
                           "results": {k: v["why"][:200] for k, v in res["results"].items()}}
        except (OSError, KeyError, ValueError) as e:
            out[f.stem] = {"ok": False, "why": f"{type(e).__name__}: {e}"}
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tree")
    ap.add_argument("--json")
    ap.add_argument("--trees", help="folder of per-ticket trees (NN/) of the reference build, for specs with `at`")
    ap.add_argument("--only", choices=("faults", "rewrites"))
    a = ap.parse_args()
    all_checks = checks.load()
    report = {k: prove(Path(a.tree).resolve(), k, a.trees) for k in ("faults", "rewrites") if a.only in (None, k)}
    bad = {k: {n: r["why"] for n, r in v.items() if not r["ok"]} for k, v in report.items()}
    tripped = {c for r in report.get("faults", {}).values() if r["ok"] for c in r["only"]}
    rewritten = {c for r in report.get("rewrites", {}).values() if r["ok"] for c in r["only"]}
    summary = {"checks": len(all_checks),
               "faults": len(report.get("faults", {})), "rewrites": len(report.get("rewrites", {})),
               "untripped": sorted(set(all_checks) - tripped),
               "wording_or_export_without_rewrite": sorted(n for n, f in all_checks.items() if f.tags and n not in rewritten),
               "bad": bad}
    if a.json:
        Path(a.json).write_text(json.dumps({"summary": summary, **report}, indent=1) + "\n")
    print(json.dumps(summary, indent=1))
    return 0 if not any(bad.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
