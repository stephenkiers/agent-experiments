"""Walk-through of one made-up diner receipt through four CHAIN1 final builds.
Run after the results, not a counted run. See CHAIN1-WALKTHROUGH.md."""
import json, os, subprocess, sys
S = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("BENCH_REPO", os.getcwd())  # run from the bench root; copy this folder outside the repository first
CELLS = {"sonnet-none": "003806-3jk1u5v7", "sonnet-adr": "003806-9x9ui5fi",
         "opus-none": "013712-laddhncn", "opus-adr": "013712-0qowkkcm"}
def walk(cell, job):
    tree = os.path.expanduser(f"~/planning-bench-work/CHAIN1/job-20261228-{job}/main")
    out = subprocess.run([sys.executable, f"{REPO}/harness/hi1/toolbox.py", "db-new"], capture_output=True, text=True).stdout.strip()
    url = out.splitlines()[-1]
    try: url = json.loads(url).get("url", url)
    except Exception: pass
    env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "DATABASE_URL": url, "TMPDIR": S, "LANG": "C.UTF-8"}
    log = []
    def run(step, cmd, arg=None):
        argv = ["./bin/engine", cmd] + ([json.dumps(arg)] if arg is not None else [])
        r = subprocess.run(argv, cwd=tree, env=env, capture_output=True, text=True, timeout=60)
        try: val = json.loads(r.stdout)
        except Exception: val = {"RAW": r.stdout[:300], "ERR": r.stderr[:300]}
        log.append({"step": step, "cmd": cmd, "arg": arg, "exit": r.returncode, "out": val})
        return val
    run("migrate", "migrate")
    sam = run("person", "person-add", {"name": "Sam"})["id"]
    riley = run("person", "person-add", {"name": "Riley"})["id"]
    p = run("1 read receipt with 0.00 lines", "receipt-read", {"file": f"{S}/receipt-plain.txt"})
    if "error" in p:
        p = run("1b read receipt without 0.00 lines", "receipt-read", {"file": f"{S}/receipt-plain-nozero.txt"})
    L = {}
    for l in p["lines"]: L.setdefault(l["description"], []).append(l["id"])
    nb = L.get("No Beverage", [])
    for d, who in [("Diet Cola", sam), ("Split Decision Breakfast", sam), ("Vanilla Cola Float", riley),
                   ("Country Omelette", riley), ("Cinnamon Pancakes add-on", riley)]:
        run("2 assign " + d, "line-assign", {"line": L[d][0], "person": who})
    if nb:
        run("2 assign 0.00 line", "line-assign", {"line": nb[0], "person": sam})
        run("2 split 0.00 line", "line-split", {"line": nb[1], "by": "share", "parts": [{"person": sam, "value": 1}, {"person": riley, "value": 1}]})
    parts = [{"person": sam, "value": 2398}, {"person": riley, "value": 2966}]
    run("3 split tax by what each ate", "line-split", {"line": L["Taxes"][0], "by": "share", "parts": parts})
    run("3 split tip by what each ate", "line-split", {"line": L["Tip"][0], "by": "share", "parts": parts})
    run("4 totals", "totals", {"currency": "CAD"})
    d = run("5 same receipt again, other layout", "receipt-read", {"file": f"{S}/receipt-columns.txt", "reader": "columns"})
    run("5 duplicate-list", "duplicate-list")
    if "id" in d:
        run("5 say it was a mistake", "duplicate-resolve", {"purchase": d["id"], "keep": False})
        run("5 get the removed one", "purchase-get", {"id": d["id"]})
        run("5 resolve it a second time", "duplicate-resolve", {"purchase": d["id"], "keep": False})
        run("5 return on removed one", "return-add", {"line": d["lines"][0]["id"], "amount": "1.00", "date": "2026-11-16"})
    run("5 totals after", "totals", {"currency": "CAD"})
    run("6 pancakes comped", "return-add", {"line": L["Cinnamon Pancakes add-on"][0], "amount": "3.98", "date": "2026-11-15"})
    r = run("6 5.00 of tip handed back", "return-add", {"line": L["Tip"][0], "amount": "5.00", "date": "2026-11-15"})
    run("6 totals", "totals", {"currency": "CAD"})
    run("7 tip now all Sam's (after the return)", "line-assign", {"line": L["Tip"][0], "person": sam})
    run("7 totals", "totals", {"currency": "CAD"})
    run("8 omelette is a gift to Riley", "gift-mark", {"line": L["Country Omelette"][0], "to": riley, "occasion": "birthday"})
    run("8 gift-year", "gift-year", {"year": 2026, "currency": "CAD"})
    run("9 undo purchase", "undo", {"purchase": p["id"], "why": "wrong card"})
    run("9 totals while undone", "totals", {"currency": "CAD"})
    run("9 change a line while undone", "line-assign", {"line": L["Diet Cola"][0], "person": riley})
    run("9 gift-year while undone", "gift-year", {"year": 2026, "currency": "CAD"})
    run("9 redo", "redo", {"purchase": p["id"]})
    run("9 totals at end", "totals", {"currency": "CAD"})
    run("10 final purchase", "purchase-get", {"id": p["id"]})
    json.dump({"sam": sam, "riley": riley, "log": log}, open(f"{S}/out-{cell}.json", "w"), indent=1)
for c, j in CELLS.items():
    try: walk(c, j); print(c, "ok")
    except Exception as e: print(c, "FAILED", repr(e))
