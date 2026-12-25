#!/usr/bin/env python3
"""BIG2's reference tree with the repair fixes on it. Run folders are left as written.

usage: big2_reference.py <snapshot-dir NN> <dest>   (fixes with from <= NN are applied; one that does not
apply is an error when NN is 90, else skipped)"""
import json, shutil, sys
from pathlib import Path

FIXES = [Path(__file__).resolve().parent.parent / "hidden" / "ch2" / "big2" / n for n in ("reference-fixes-31-90.json",)]  # reference30 already has the 01-30 fixes


def build(snapshot, dest, fixes=None):
    snapshot, dest = Path(snapshot), Path(dest)
    n = int(snapshot.name)
    shutil.copytree(snapshot, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", "data"))
    for f in fixes or FIXES:
        if not Path(f).exists():
            continue
        for fix in json.loads(Path(f).read_text()):
            if n < fix["from"]:
                continue
            path = dest / fix["file"]
            text = path.read_text() if path.exists() else ""
            if text.count(fix["old"]) != 1:
                if n == 90:
                    raise SystemExit(f"{n}: {fix['file']}: `{fix['old'][:60]}` occurs {text.count(fix['old'])} times")
                continue
            path.write_text(text.replace(fix["old"], fix["new"]))
    return dest


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
