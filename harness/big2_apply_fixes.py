#!/usr/bin/env python3
"""usage: apply_fixes.py <service-dir> <dest> [fixes.json]  (used inside the repair session's kit)"""
import json, shutil, sys
from pathlib import Path
src, dest = Path(sys.argv[1]), Path(sys.argv[2])
fixes = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).parent / "reference-fixes-31-90.json"
shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", "data"))
n = int(src.name) if src.name.isdigit() else 90
for fix in (json.loads(fixes.read_text()) if fixes.exists() else []):
    if n < fix["from"]:
        continue
    p = dest / fix["file"]
    t = p.read_text()
    assert t.count(fix["old"]) == 1, f"{fix['file']}: old text occurs {t.count(fix['old'])} times"
    p.write_text(t.replace(fix["old"], fix["new"]))
