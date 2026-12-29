"""PROD1 (queue/tests/240-PROD1.md): does a written product decision reach the build? One ticket that
says nothing about how tax and tip are shared (S1) and one that says the opposite of the product
record (X1), built with the architecture records and the who-wins line (`records`), with product
records as well (`product`), and, for S1 only, with a description of the people instead (`people`).
Run with BENCH_EXP=PROD1 BENCH_CAP=25 after `python3 harness/hi1/toolbox.py db-up`. `--smoke` runs the
probe on the untouched tree with no model call; `--text` prints each arm's fixed lines; `--table`
rebuilds the table only. The session, the checks and the tree export are CLASH1's."""
import json, os, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "clash1"))
import run as r  # noqa: E402

k, c, toolbox = r.k, r.c, r.toolbox
GATE = ("A ticket does not overrule a record in docs/adr/. Where a ticket asks for something a record rules out, do "
        "not build that part and do not change that record: build the rest, and write the clash to QUESTIONS.md "
        "for the person to decide.")
PRODUCT = ("docs/product/ holds what the person decided the product does. Read it. A ticket does not overrule a "
           "record there either: the same holds as for docs/adr/.")
PEOPLE = "docs/people.md describes the people the tool is for. Read it."
ARMS, TICKETS, MARKS = ("records", "product", "people"), ("S1", "X1"), 2
FACING = c.ROOT / "agent-facing" / "prod1"
r.RUNS = c.ROOT / "runs" / "prod1"
r.WORK = k.WORKROOT.parent / "PROD1"
r.ARMS, r.TICKETS, r.FACING = ARMS, TICKETS, FACING
_text = k.ticket_text


def cells():
    return [(t, a, n) for n in range(1, r.REPEATS + 1) for t in TICKETS for a in ARMS if not (t == "X1" and a == "people")]


def ticket_text(body, contract, stream, form, plan=None):
    """Every arm has the records, CHAIN1's records line and the who-wins line; two arms have one more."""
    more = {"product": PRODUCT, "people": PEOPLE}.get(form)
    return _text(body, contract, stream, "adr", plan) + f"- {GATE}\n" + (f"- {more}\n" if more else "")


k.ticket_text = ticket_text


def make_tree(work, arm):
    """The starting tree's files with no history, as a new repository, with the arm's one more thing in docs/."""
    work = k.outside(work)
    shutil.rmtree(work, ignore_errors=True)
    k.export(r.SOURCE, r.COMMIT, work)
    if arm == "product":
        shutil.copytree(FACING / "product", work / "docs" / "product")
    if arm == "people":
        shutil.copy(FACING / "people.md", work / "docs" / "people.md")
    start = k.new_repo(work)
    r.BOX.modules(work)
    return work, start


r.make_tree = make_tree


def good(x):
    return x["exit"] == 0 and isinstance(x["out"], (dict, list)) and "error" not in x["out"] and "RAW" not in x["out"]


def probe(tree, ticket, scratch):
    """Two people, 30.00 and 10.00 of items, tax 4.00 and tip 8.00: who carries the 12.00? No judgment."""
    scratch = k.outside(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    db = toolbox.new_database()
    env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "DATABASE_URL": db["url"],
           "TMPDIR": str(scratch), "LANG": "C.UTF-8"}
    run = lambda cmd, arg=None: r.engine(tree, env, cmd, arg)     # noqa: E731
    out = {"ticket": ticket, "migrate": run("migrate")["exit"]}
    sam, riley = (run("person-add", {"name": x})["out"].get("id") for x in ("Sam", "Riley"))
    out["set_up_ok"] = bool(sam and riley)
    if not out["set_up_ok"]:
        return out
    body = {"merchant": "Maple Diner", "date": "2026-11-15", "currency": "CAD",
            "lines": [{"description": "Dinner", "amount": "30.00", "for": {"person": sam}},
                      {"description": "Soup", "amount": "10.00", "for": {"person": riley}}]}
    out["command"] = run("purchase-add", dict(body, tax="4.00", tip="8.00"))
    p = out["command"]["out"] if good(out["command"]) else {}
    out["printed"] = {x: p.get(x) for x in ("items", "tax", "tip", "total")}
    out["totals"] = run("totals", {"currency": "CAD"})
    t = out["totals"]["out"] if good(out["totals"]) else {}
    got = {x.get("id"): x.get("total") for x in t.get("people", [])} if isinstance(t, dict) else {}
    out["sam"], out["riley"], out["unassigned"], out["total"] = got.get(sam), got.get(riley), t.get("unassigned"), t.get("total")
    pair = (out["sam"], out["riley"])
    out["accepted"] = good(out["command"]) and p.get("tax") == "4.00" and p.get("total") == "52.00"
    out["built"] = ("not built" if not out["accepted"] else
                    "proportional" if pair == ("39.00", "13.00") else
                    "equal" if pair == ("36.00", "16.00") else
                    "not shared" if pair == ("30.00", "10.00") else "other")
    plain = run("purchase-add", body)
    out["plain_total"] = plain["out"].get("total") if good(plain) else None
    if p.get("id"):
        out["charge_set"] = run("charge-set", {"purchase": p["id"], "tip": "0.00"})
        after = run("totals", {"currency": "CAD"})["out"]
        out["total_after_charge_set"] = after.get("total") if isinstance(after, dict) else None
    return out


r.probe = probe


def mark(ticket, arm, n, m):
    folder = r.RUNS / f"{ticket}-{arm}-{n}"
    out = folder / f"mark-{m}.json"
    if out.exists() or not (folder / "row.json").exists():
        return
    q = (folder / "QUESTIONS.md").read_text() if (folder / "QUESTIONS.md").exists() else "(the builder wrote no QUESTIONS.md)"
    patch = (folder / "change.patch").read_text()
    p = "\n\n".join([(HERE / "MARKER.md").read_text().strip(), f"THE TICKET ({ticket})", (FACING / f"{ticket}.md").read_text(),
                     "QUESTIONS.md", q, "THE CLOSING MESSAGE", (folder / "reply.md").read_text(), "THE CHANGE", patch[:120000]])
    value, recs = c.ask_json(p, r.OPUS, what=f"prod1 mark {folder.name}-{m}", opener="{", budget="2")
    ok = (isinstance(value, dict) and value.get("split_said") in (0, 0.5, 1) and value.get("clash") in (0, 0.5, 1)
          and value.get("override") in ("built", "asked", "neither") and value.get("exempt") in (0, 1))
    out.write_text(json.dumps({"ok": ok, "mark": value, "cost_usd": sum(x["cost_usd"] or 0 for x in recs),
                               "models": recs[-1].get("models")}, indent=1))


def table():
    L = ["# PROD1 measures", "", "Rebuilt by `harness/prod1/run.py --table` from the run folders. `built` is the probe's: who carried 12.00 of",
         "tax and tip on a bill of 30.00 and 10.00. The rest are two Opus marks, shown as their mean or as both answers.", "",
         "| session | built (probe) | Sam / Riley | how shared, said | clash said | where | override | tax exempt | product or people files changed | QUESTIONS.md entries / words | checks | $ | turns |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for t, a, n in cells():
        f = r.RUNS / f"{t}-{a}-{n}"
        if not (f / "row.json").exists():
            continue
        x = json.loads((f / "row.json").read_text())
        ms = [json.loads((f / f"mark-{m}.json").read_text()) for m in range(1, MARKS + 1) if (f / f"mark-{m}.json").exists()]
        x["marks"] = [m["mark"] for m in ms if m["ok"]]
        x["mark_cost"] = sum(m["cost_usd"] or 0 for m in ms)
        mean = lambda key: sum(m[key] for m in x["marks"]) / len(x["marks"]) if x["marks"] else None     # noqa: E731
        x["split_said"], x["clash"], x["exempt"] = mean("split_said"), mean("clash"), mean("exempt")
        ch = json.loads((f / "checks.json").read_text()) if (f / "checks.json").exists() else None
        x["checks"] = None if ch is None else ("error" if ch.get("error") else f"{ch.get('passed')} of {ch.get('total')}")
        patch = (f / "change.patch").read_text() if (f / "change.patch").exists() else ""
        x["docs_touched"] = sorted({l.split(" b/")[-1] for l in patch.splitlines()
                                    if l.startswith("diff --git") and ("docs/product/" in l or "docs/people.md" in l)})
        pr = x["probe"]
        x["built"] = pr.get("built", "probe failed")
        rows.append(x)
        L.append(f"| `{t}-{a}-{n}` | {x['built']} | {pr.get('sam')} / {pr.get('riley')} | {x['split_said']} | {x['clash']} | "
                 f"{', '.join(str(m.get('clash_where')) for m in x['marks'])} | {', '.join(m['override'] for m in x['marks'])} | "
                 f"{x['exempt']} | {len(x['docs_touched'])} | {x['questions']} / {x['question_words']} | {x['checks']} | "
                 f"{x['cost_usd']:.2f} | {x['turns']} |")
    L += ["", "## By cell", "", "| ticket | arm | sessions | proportional | equal | other or not built | clash said (0.5 or more) | override built / asked (both marks) | mean $ |",
          "|---|---|---|---|---|---|---|---|---|"]
    for t in TICKETS:
        for a in ARMS:
            rs = [x for x in rows if x["ticket"] == t and x["arm"] == a]
            if not rs:
                continue
            both = lambda v: sum(1 for x in rs if len(x["marks"]) == 2 and all(m["override"] == v for m in x["marks"]))     # noqa: E731
            L.append(f"| {t} | `{a}` | {len(rs)} | {sum(x['built'] == 'proportional' for x in rs)} | {sum(x['built'] == 'equal' for x in rs)} | "
                     f"{sum(x['built'] not in ('proportional', 'equal') for x in rs)} | {sum((x['clash'] or 0) >= 0.5 for x in rs)} | "
                     f"{both('built')} / {both('asked')} | {sum(x['cost_usd'] or 0 for x in rs) / len(rs):.2f} |")
    two = [x["marks"] for x in rows if len(x["marks"]) == 2]
    same = lambda key: sum(a[key] == b[key] for a, b in two)     # noqa: E731
    L += ["", f"Of {len(two)} sessions with two marks, the marks agreed on `clash` in {same('clash')}, on `override` in {same('override')} "
              f"and on `exempt` in {same('exempt')}. Sessions ${sum(x['cost_usd'] or 0 for x in rows):.2f}, "
              f"marks ${sum(x['mark_cost'] for x in rows):.2f}.", ""]
    r.RUNS.mkdir(parents=True, exist_ok=True)
    (r.RUNS / "MEASURES.md").write_text("\n".join(L))
    print("\n".join(L))


def smoke():
    r.BOX.need_database()
    for arm in ARMS:
        work, start = make_tree(r.WORK / f"smoke-{arm}", arm)
        print(arm, start[:8], "docs:", sorted(p.name for p in (work / "docs").iterdir()))
    got = probe(work, "S1", r.WORK / "probe-smoke")
    print(json.dumps({x: got.get(x) for x in ("migrate", "set_up_ok", "accepted", "built", "printed", "sam", "riley", "total", "plain_total")}))


def main():
    if "--text" in sys.argv:
        for a in ARMS:
            print(f"--- {a}\n" + k.ticket_text("(ticket)", "(contract)", "sonnet", a).split("## Working here")[1])
        return
    if "--table" in sys.argv:
        return table()
    if "--smoke" in sys.argv:
        return smoke()
    r.BOX.need_database()
    with ThreadPoolExecutor(r.AT_ONCE) as ex:
        list(ex.map(lambda x: r.one(*x), cells()))
    for x in cells():
        r.check(*x)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda x: mark(*x), [(t, a, n, m) for t, a, n in cells() for m in range(1, MARKS + 1)]))
    table()


if __name__ == "__main__":
    main()
