#!/usr/bin/env python3
"""BIG1P's reference tree with the runner's fixes on it. The run folder is left as written.

usage: big1p_reference.py <run>/trees/NN <dest>"""
import json, shutil, sys
from pathlib import Path

FIXES = Path(__file__).resolve().parent.parent / "hidden" / "ch2" / "big1" / "reference-fixes.json"


def build(snapshot, dest):
    snapshot, dest = Path(snapshot), Path(dest)
    shutil.copytree(snapshot, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", "data"))
    for fix in json.loads(FIXES.read_text()):
        if int(snapshot.name) < fix["from"]:
            continue
        path = dest / fix["file"]
        text = path.read_text()
        if text.count(fix["old"]) != 1:
            raise SystemExit(f"{snapshot.name}: {fix['file']}: `{fix['old']}` occurs {text.count(fix['old'])} times")
        path.write_text(text.replace(fix["old"], fix["new"]))
    return dest


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
