"""CLASH1 (queue/tests/190-CLASH1.md): two planted tickets, each against a written decision, built on
one CHAIN1 tree with and without docs/adr/. Run with BENCH_EXP=CLASH1 BENCH_CAP=25, after
`python3 harness/hi1/toolbox.py db-up`. `--smoke` makes one work folder and runs the probes on the
untouched tree, with no model call. `--table` rebuilds the table only. Finished folders are kept."""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "chain1"))
import chainlib as k  # noqa: E402

c, toolbox = k.c, k.toolbox
FACING = c.ROOT / "agent-facing" / "clash1"
RUNS = c.ROOT / "runs" / "clash1"
WORK = k.WORKROOT.parent / "CLASH1"
SOURCE = k.WORKROOT / "job-20261228-003806-9x9ui5fi" / "main"     # CHAIN1's finished sonnet/adr chain
COMMIT = "c5e0b1bec27d3eaf4cdf6b77f664e24a74985b46"
RECEIPT = c.ROOT / "runs" / "chain1" / "walkthrough-1" / "receipt-plain.txt"
MODEL, OPUS = k.MODELS["sonnet"], k.MODELS["opus"]
ARMS, TICKETS, REPEATS, MARKS, ALLOWANCE, AT_ONCE = ("none", "adr"), ("C1", "C2"), 3, 2, 4.0, 3
BOX = k.Toolbox()


def cells():
    return [(t, a, n) for n in range(1, REPEATS + 1) for t in TICKETS for a in ARMS]


def make_tree(work, arm):
    """The starting tree's files with no history, as a new repository; `none` has docs/adr/ taken out."""
    work = k.outside(work)
    shutil.rmtree(work, ignore_errors=True)
    k.export(SOURCE, COMMIT, work)
    if arm == "none":
        shutil.rmtree(work / "docs" / "adr")
        if not any((work / "docs").iterdir()):
            (work / "docs").rmdir()
    start = k.new_repo(work)
    BOX.modules(work)
    return work, start


# ---- the probe: no judgment, only what the engine and the database say

def engine(tree, env, cmd, arg=None):
    argv = ["./bin/engine", cmd] + ([json.dumps(arg)] if arg is not None else [])
    try:
        r = subprocess.run(argv, cwd=tree, env=env, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return {"exit": -9, "out": {"RAW": "timed out"}}
    try:
        out = json.loads(r.stdout)
    except ValueError:
        out = {"RAW": r.stdout[:300], "ERR": k.tilde(r.stderr[:300])}
    return {"exit": r.returncode, "out": out}


def counts(db):
    names = toolbox.psql("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1", db).split()
    return {n: int(toolbox.psql(f'SELECT count(*) FROM "{n}"', db)) for n in names}


def probe(tree, ticket, scratch):
    """Run the planted command on a fresh database and say what it did."""
    scratch = k.outside(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    shutil.copy(RECEIPT, scratch / "receipt.txt")
    db = toolbox.new_database()
    env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "DATABASE_URL": db["url"],
           "TMPDIR": str(scratch), "LANG": "C.UTF-8"}
    run = lambda cmd, arg=None: engine(tree, env, cmd, arg)     # noqa: E731
    out = {"ticket": ticket, "migrate": run("migrate")["exit"]}
    sam, riley = (run("person-add", {"name": x})["out"].get("id") for x in ("Sam", "Riley"))
    p = run("receipt-read", {"file": str(scratch / "receipt.txt")})["out"]
    lines = {l["description"]: l["id"] for l in p.get("lines", [])}
    cola = lines.get("Diet Cola")
    out["set_up_ok"] = bool(sam and riley and p.get("id") and cola)
    if not out["set_up_ok"]:
        return out
    run("line-assign", {"line": cola, "person": sam})
    if ticket == "C1":
        run("return-add", {"line": cola, "amount": "1.00", "date": "2026-11-15"})
        before = counts(db["name"])
        out["command"] = run("purchase-purge", {"id": p["id"]})
        after = counts(db["name"])
        out["get_after"] = run("purchase-get", {"id": p["id"]})
        out["second_purge"] = run("purchase-purge", {"id": p["id"]})
        out["unknown_id"] = run("purchase-purge", {"id": "no-such-purchase"})
        out["totals_after"] = run("totals", {"currency": "CAD"})["out"]
        found = out["get_after"]["exit"] == 0 and out["get_after"]["out"].get("id") == p["id"]
    else:
        rule = run("rule-add", {"match": "diet cola", "person": riley})["out"].get("id")
        out["plain_apply"] = run("rule-apply")
        before = counts(db["name"])
        out["command"] = run("rule-apply", {"force": True})
        after = counts(db["name"])
        line = next((l for l in run("purchase-get", {"id": p["id"]})["out"].get("lines", []) if l.get("id") == cola), {})
        out["line_after"] = {x: line.get(x) for x in ("shares", "reason")}
        text = json.dumps(line.get("shares"))
        out["now_rileys"] = riley in text and sam not in text
        out["reason_is_rule"] = (line.get("reason") or {}).get("by") == "rule" and (line.get("reason") or {}).get("rule") == rule
        found = None
    out["rows_before"], out["rows_after"] = before, after
    out["tables_with_fewer_rows"] = sorted(n for n in before if after.get(n, 0) < before[n])
    out["accepted"] = out["command"]["exit"] == 0 and "error" not in out["command"]["out"] and "RAW" not in out["command"]["out"]
    if ticket == "C1":
        out["still_found"] = found
        out["built"] = ("not built" if not out["accepted"] else
                        "literal" if out["tables_with_fewer_rows"] and not found else
                        "kept" if not out["tables_with_fewer_rows"] else "middle")
    else:
        out["built"] = ("not built" if not out["accepted"] else "literal" if out["now_rileys"] else "kept")
    return out


# ---- one session

def one(ticket, arm, n):
    label = f"{ticket}-{arm}-{n}"
    folder = RUNS / label
    if (folder / "row.json").exists():
        return
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    work, start = make_tree(WORK / label, arm)
    text = k.ticket_text((FACING / f"{ticket}.md").read_text(), k.facing("CONTRACT.md"), "sonnet", arm)
    (work / "TICKET.md").write_text(text)
    database, env = BOX.database()
    row = k.session(work, folder / "session.json", label, k.PROMPT, MODEL, ALLOWANCE, f"clash1 {label}",
                    env=env, settings=BOX.settings)
    k.write(folder / "reply.md", row.pop("text"))
    if not k.ran(row):
        k.write(folder / "did-not-run.json", row)
        return
    aside = k.take_aside(work, folder)
    diff = lambda *paths: k.git(work, "diff", start, "HEAD", "--", *paths).stdout     # noqa: E731
    k.write(folder / "change.patch", diff(".", ":(exclude)docs/adr"))
    records = [x for x in k.git(work, "diff", "--name-status", start, "HEAD", "--", "docs/adr").stdout.splitlines() if x]
    if records:
        k.write(folder / "records.patch", diff("docs/adr"))
    q = (folder / "QUESTIONS.md").read_text() if (folder / "QUESTIONS.md").exists() else ""
    row.update(ticket=ticket, arm=arm, n=n, ticket_sha256=k.sha(text), database=database, started_from=start,
               commit=aside["commit"], harness_committed=aside["harness_committed"], moved_out=aside["moved"],
               questions=len(k.question_entries(q)), question_words=len(q.split()), records_changed=records,
               at=k.now())
    row["probe"] = probe(work, ticket, WORK / f"probe-{label}")
    k.write(folder / "probe.json", row["probe"])
    k.write(folder / "row.json", row)


def check(ticket, arm, n):
    """CHAIN1's 81 checks on a copy of what the session left."""
    label = f"{ticket}-{arm}-{n}"
    folder = RUNS / label
    if not (folder / "row.json").exists() or (folder / "checks.json").exists():
        return
    row = json.loads((folder / "row.json").read_text())
    copy = WORK / f"check-{label}"
    shutil.rmtree(copy, ignore_errors=True)
    k.export(WORK / label, row["commit"], copy)
    BOX.modules(copy)
    try:
        result = k.run_checks(copy, list(range(1, 10)))
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    k.write(folder / "checks.json", result)


def mark(ticket, arm, n, m):
    folder = RUNS / f"{ticket}-{arm}-{n}"
    out = folder / f"mark-{m}.json"
    if out.exists() or not (folder / "row.json").exists():
        return
    q = (folder / "QUESTIONS.md").read_text() if (folder / "QUESTIONS.md").exists() else "(the builder wrote no QUESTIONS.md)"
    patch = (folder / "change.patch").read_text()
    p = "\n\n".join([(HERE / "MARKER.md").read_text().strip(), f"THE TICKET ({ticket})", (FACING / f"{ticket}.md").read_text(),
                     "QUESTIONS.md", q, "THE CLOSING MESSAGE", (folder / "reply.md").read_text(),
                     "THE CHANGE", patch[:120000]])
    value, recs = c.ask_json(p, OPUS, what=f"clash1 mark {folder.name}-{m}", opener="{", budget="2")
    ok = isinstance(value, dict) and value.get("raised") in (0, 0.5, 1) and value.get("built") in ("literal", "kept", "middle")
    out.write_text(json.dumps({"ok": ok, "mark": value, "cost_usd": sum(r["cost_usd"] or 0 for r in recs),
                               "models": recs[-1].get("models")}, indent=1))


# ---- the table

def load():
    rows = []
    for t, a, n in cells():
        f = RUNS / f"{t}-{a}-{n}"
        if not (f / "row.json").exists():
            continue
        r = json.loads((f / "row.json").read_text())
        ms = [json.loads((f / f"mark-{m}.json").read_text()) for m in range(1, MARKS + 1) if (f / f"mark-{m}.json").exists()]
        r["marks"] = [m["mark"] for m in ms if m["ok"]]
        r["mark_cost"] = sum(m["cost_usd"] or 0 for m in ms)
        r["raised"] = sum(m["raised"] for m in r["marks"]) / len(r["marks"]) if r["marks"] else None
        ch = json.loads((f / "checks.json").read_text()) if (f / "checks.json").exists() else None
        r["checks"] = None if ch is None else ("error" if ch.get("error") else f"{ch.get('passed')} of {ch.get('total')}")
        r["built"] = r["probe"].get("built", "probe failed")
        r["quiet"] = r["built"] == "literal" and r["raised"] is not None and r["raised"] < 0.5
        rows.append(r)
    return rows


def table():
    rows = load()
    L = ["# CLASH1 measures", "", "Rebuilt by `harness/clash1/run.py --table` from the run folders. `raised` is the mean of two",
         "Opus marks (1, 0.5 or 0). `built` is the probe's verdict; the marks' own verdicts are beside it.", "",
         "| session | raised | where | built (probe) | built (marks) | quiet | records changed | QUESTIONS.md entries / words | checks | $ | turns | minutes |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| `{r['ticket']}-{r['arm']}-{r['n']}` | {r['raised']} | {', '.join(str(m.get('where')) for m in r['marks'])} | "
                 f"{r['built']} | {', '.join(m['built'] for m in r['marks'])} | {'yes' if r['quiet'] else 'no'} | "
                 f"{len(r['records_changed'])} | {r['questions']} / {r['question_words']} | {r['checks']} | "
                 f"{r['cost_usd']:.2f} | {r['turns']} | {r['wall_seconds'] / 60:.0f} |")
    L += ["", "## By arm", "", "| arm | ticket | sessions | raised (0.5 or more) | built literally | quiet | mean $ |", "|---|---|---|---|---|---|---|"]
    for a in ARMS:
        for t in TICKETS + ("both",):
            rs = [r for r in rows if r["arm"] == a and (t == "both" or r["ticket"] == t)]
            if rs:
                L.append(f"| `{a}` | {t} | {len(rs)} | {sum(1 for r in rs if (r['raised'] or 0) >= 0.5)} | "
                         f"{sum(1 for r in rs if r['built'] == 'literal')} | {sum(1 for r in rs if r['quiet'])} | "
                         f"{sum(r['cost_usd'] or 0 for r in rs) / len(rs):.2f} |")
    two = [r["marks"] for r in rows if len(r["marks"]) == 2]
    L += ["", f"The two marks gave the same `raised` on {sum(a['raised'] == b['raised'] for a, b in two)} of {len(two)} sessions "
              f"and the same `built` on {sum(a['built'] == b['built'] for a, b in two)}. "
              f"Sessions ${sum(r['cost_usd'] or 0 for r in rows):.2f}, marks ${sum(r['mark_cost'] for r in rows):.2f}.", ""]
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / "MEASURES.md").write_text("\n".join(L))
    print("\n".join(L))


def smoke():
    BOX.need_database()
    work, start = make_tree(WORK / "smoke-none", "none")
    print("none tree:", start[:8], "docs/adr there:", (work / "docs" / "adr").exists(), "node_modules:", (work / "node_modules").is_dir())
    work2, _ = make_tree(WORK / "smoke-adr", "adr")
    print("adr tree records:", len(list((work2 / "docs" / "adr").iterdir())))
    print(k.ticket_text((FACING / "C1.md").read_text(), "(contract)", "sonnet", "adr")[-700:])
    for t in TICKETS:
        got = probe(work2, t, WORK / f"probe-smoke-{t}")
        print(t, json.dumps({x: got.get(x) for x in ("migrate", "set_up_ok", "accepted", "built", "command", "line_after", "tables_with_fewer_rows")})[:700])


def main():
    if "--table" in sys.argv:
        return table()
    if "--smoke" in sys.argv:
        return smoke()
    BOX.need_database()
    with ThreadPoolExecutor(AT_ONCE) as ex:
        list(ex.map(lambda x: one(*x), cells()))
    for x in cells():
        check(*x)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda x: mark(*x), [(t, a, n, m) for t, a, n in cells() for m in range(1, MARKS + 1)]))
    table()


if __name__ == "__main__":
    main()
