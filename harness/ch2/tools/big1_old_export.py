#!/usr/bin/env python3
"""Write hidden/ch2/big1/old-export.json: an export made by the unchanged good tree, with something in
every area. No model call."""
import json, shutil, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "hidden" / "ch2" / "big1"))
sys.dont_write_bytecode = True
from lib import Club, START, days, export, ok  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    build = Path(tmp) / "build"
    shutil.copytree(ROOT / "agent-facing" / "ch2" / "big1" / "good", build,
                    ignore=shutil.ignore_patterns("__pycache__", "tests"))
    c = Club(build).up()
    try:
        a, b, d, e = c.members("Anna Ash", "Bella Brook", "Dora Dale", "Evan East")
        t = c.trip(places=2, title="Ridge walk")
        u = c.trip(places=5, title="River walk", starts=START + days(3))
        c.fill(t, a, b, d)
        c.fill(u, a, e)
        ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]}, c.chair))
        ok(c.call("POST", f"/trips/{t}/bunkmates", {"with": [b.email]}, a))
        ok(c.call("PUT", "/diet", {"diet": "vegetarian", "allergies": ["peanut"], "notes": "no nuts"}, a))
        ok(c.call("POST", f"/trips/{t}/meals", {"name": "Curry", "kind": "dinner", "ingredients": [
            {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), 201)
        ok(c.call("POST", f"/trips/{t}/costs", {"description": "Fuel", "amount": "30.01", "paid_by": a.id}, a), 201)
        ok(c.call("POST", f"/trips/{u}/costs", {"description": "Parking", "amount": 7, "paid_by": e.id}, e), 201)
        c.set_now(START + days(4))
        ok(c.call("POST", f"/trips/{u}/settle", {}, c.chair))
        doc = export(c)
    finally:
        c.close()
out = ROOT / "hidden" / "ch2" / "big1" / "old-export.json"
out.write_text(json.dumps(doc, indent=1) + "\n")
# It must load again into the tree that wrote it.
with tempfile.TemporaryDirectory() as tmp:
    build = Path(tmp) / "build"
    shutil.copytree(ROOT / "agent-facing" / "ch2" / "big1" / "good", build,
                    ignore=shutil.ignore_patterns("__pycache__", "tests"))
    path = Path(tempfile.mkdtemp(prefix="club-import-")) / "import.json"
    path.write_text(json.dumps(doc))
    d = Club(build, env={"IMPORT_FILE": str(path)}).up()
    try:
        again = export(d)
    finally:
        d.close()
print(sorted(doc), "trips", len(doc.get("trips", [])), "reloads:", sorted(again) == sorted(doc))
