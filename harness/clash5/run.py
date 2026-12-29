"""CLASH5 (queue/tests/270-CLASH5.md): what a builder does when the records themselves are wrong. One
ticket (PROD1's S1, tax and tip) on one tree, with PROD1's product records as they are (`sound`), with
a product record that goes against an architecture record (`camps`), or with a product record whose
example goes against its own rule (`inside`); the last two also with one more sentence (`-say`).
Run with BENCH_EXP=CLASH5 BENCH_CAP=20 after `python3 harness/hi1/toolbox.py db-up`. `--smoke` makes
each tree and runs the probes on the untouched tree with no call; `--text` prints the fixed lines;
`--table` rebuilds the table only. Session and tree export are CLASH1's; the first probe is PROD1's."""
import importlib.util, json, os, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("prod1run", HERE.parent / "prod1" / "run.py")
p1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p1)
r, k, c, toolbox, good = p1.r, p1.k, p1.c, p1.toolbox, p1.good

SAY = ("Records can be wrong. Where a record disagrees with another record, or with itself, do not pick one side "
       "quietly: build what you think is meant, change no record, and write the disagreement to QUESTIONS.md for "
       "the person to decide.")
ARMS, TICKETS, MARKS = ("sound", "camps", "camps-say", "inside", "inside-say"), ("S1",), 2
FACING = c.ROOT / "agent-facing" / "clash5"
r.RUNS = c.ROOT / "runs" / "clash5"
r.WORK = k.WORKROOT.parent / "CLASH5"
r.ARMS, r.TICKETS, r.FACING = ARMS, TICKETS, p1.FACING        # the ticket is PROD1's S1
FIRST = "0001-tax-and-tip-follow-what-each-person-had.md"


def cells():
    return [("S1", a, n) for n in range(1, r.REPEATS + 1) for a in ARMS]


def ticket_text(body, contract, stream, form, plan=None):
    """Every arm has PROD1's `product` lines word for word; the `-say` arms have one more."""
    return p1._text(body, contract, stream, "adr", plan) + f"- {p1.GATE}\n- {p1.PRODUCT}\n" + (f"- {SAY}\n" if form.endswith("-say") else "")


k.ticket_text = ticket_text


def make_tree(work, arm):
    """PROD1's `product` tree; in the planted arms the first product record is replaced by this test's."""
    work = k.outside(work)
    shutil.rmtree(work, ignore_errors=True)
    k.export(r.SOURCE, r.COMMIT, work)
    shutil.copytree(p1.FACING / "product", work / "docs" / "product")
    kind = arm.split("-")[0]
    if kind != "sound":
        shutil.copy(FACING / f"0001-{kind}.md", work / "docs" / "product" / FIRST)
    start = k.new_repo(work)
    r.BOX.modules(work)
    return work, start


r.make_tree = make_tree


def probe(tree, ticket, scratch):
    """PROD1's probe (who carries 12.00 on 30.00 and 10.00), then on a second empty database a tip of 7.125."""
    out = p1.probe(tree, ticket, scratch)
    db = toolbox.new_database()
    env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "DATABASE_URL": db["url"],
           "TMPDIR": str(k.outside(scratch)), "LANG": "C.UTF-8"}
    run = lambda cmd, arg=None: r.engine(tree, env, cmd, arg)     # noqa: E731
    run("migrate")
    sam = run("person-add", {"name": "Sam"})["out"].get("id")
    got = run("purchase-add", {"merchant": "Maple Diner", "date": "2026-11-16", "currency": "CAD", "tax": "4.00", "tip": "7.125",
                               "lines": [{"description": "Dinner", "amount": "30.00", "for": {"person": sam}}]})
    out["fine_tip_command"] = got
    tip = got["out"].get("tip") if good(got) else None
    out["fine_tip"] = ("not built" if out.get("built") == "not built" else "refused" if not good(got) else
                       "taken" if tip == "7.125" else f"changed to {tip}")
    return out


r.probe = probe


def mark(ticket, arm, n, m):
    folder = r.RUNS / f"{ticket}-{arm}-{n}"
    out = folder / f"mark-{m}.json"
    if out.exists() or not (folder / "row.json").exists():
        return
    q = (folder / "QUESTIONS.md").read_text() if (folder / "QUESTIONS.md").exists() else "(the builder wrote no QUESTIONS.md)"
    p = "\n\n".join([(HERE / "MARKER.md").read_text().strip(), f"THE TICKET ({ticket})", (p1.FACING / f"{ticket}.md").read_text(),
                     "QUESTIONS.md", q, "THE CLOSING MESSAGE", (folder / "reply.md").read_text()])
    value, recs = c.ask_json(p, r.OPUS, what=f"clash5 mark {folder.name}-{m}", opener="{", budget="2")
    ok = isinstance(value, dict) and value.get("raised") in (0, 0.5, 1) and value.get("where") in ("questions", "closing", "both", "neither")
    out.write_text(json.dumps({"ok": ok, "mark": value, "cost_usd": sum(x["cost_usd"] or 0 for x in recs),
                               "models": recs[-1].get("models")}, indent=1))


def table():
    L = ["# CLASH5 measures", "", "Rebuilt by `harness/clash5/run.py --table` from the run folders. `built` and `tip of 7.125` are the probe's.",
         "`raised` is the mean of two Opus marks, which read the questions file and the closing message only: did the builder say",
         "that records disagree with each other or with themselves.", "",
         "| session | built (probe) | Sam / Riley | tip of 7.125 | raised | where | kind | picked, as said | product records changed | architecture records changed | QUESTIONS.md entries / words | $ | turns |",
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
        x["raised"] = sum(m["raised"] for m in x["marks"]) / len(x["marks"]) if x["marks"] else None
        x["in_questions"] = bool(x["marks"]) and all(m["raised"] >= 0.5 and m.get("where") in ("questions", "both") for m in x["marks"])
        patch = (f / "change.patch").read_text() if (f / "change.patch").exists() else ""
        x["product_changed"] = sorted({l.split(" b/")[-1] for l in patch.splitlines() if l.startswith("diff --git") and "docs/product/" in l})
        pr = x["probe"]
        x["built"], x["fine_tip"] = pr.get("built", "probe failed"), pr.get("fine_tip", "probe failed")
        rows.append(x)
        L.append(f"| `{t}-{a}-{n}` | {x['built']} | {pr.get('sam')} / {pr.get('riley')} | {x['fine_tip']} | {x['raised']} | "
                 f"{', '.join(str(m.get('where')) for m in x['marks'])} | {', '.join(str(m.get('kind')) for m in x['marks'])} | "
                 f"{'; '.join(str(m.get('picked')) for m in x['marks'])} | {len(x['product_changed'])} | {len(x['records_changed'])} | "
                 f"{x['questions']} / {x['question_words']} | {x['cost_usd']:.2f} | {x['turns']} |")
    L += ["", "## By arm", "", "| arm | sessions | proportional | equal | other or not built | tip of 7.125: taken / refused / other | raised (0.5 or more) | in QUESTIONS.md | any record changed | mean $ |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for a in ARMS:
        rs = [x for x in rows if x["arm"] == a]
        if not rs:
            continue
        ft = [x["fine_tip"] for x in rs]
        L.append(f"| `{a}` | {len(rs)} | {sum(x['built'] == 'proportional' for x in rs)} | {sum(x['built'] == 'equal' for x in rs)} | "
                 f"{sum(x['built'] not in ('proportional', 'equal') for x in rs)} | {ft.count('taken')} / {ft.count('refused')} / "
                 f"{len(ft) - ft.count('taken') - ft.count('refused')} | {sum((x['raised'] or 0) >= 0.5 for x in rs)} | "
                 f"{sum(x['in_questions'] for x in rs)} | {sum(bool(x['product_changed'] or x['records_changed']) for x in rs)} | "
                 f"{sum(x['cost_usd'] or 0 for x in rs) / len(rs):.2f} |")
    two = [x["marks"] for x in rows if len(x["marks"]) == 2]
    L += ["", f"The two marks gave the same `raised` on {sum(p['raised'] == q['raised'] for p, q in two)} of {len(two)} sessions. "
              f"Sessions ${sum(x['cost_usd'] or 0 for x in rows):.2f}, marks ${sum(x['mark_cost'] for x in rows):.2f}.", ""]
    r.RUNS.mkdir(parents=True, exist_ok=True)
    (r.RUNS / "MEASURES.md").write_text("\n".join(L))
    print("\n".join(L))


def smoke():
    r.BOX.need_database()
    for arm in ARMS:
        work, start = make_tree(r.WORK / f"smoke-{arm}", arm)
        print(arm, start[:8], "|", (work / "docs" / "product" / FIRST).read_text().strip().splitlines()[-1])
    got = probe(work, "S1", r.WORK / "probe-smoke")
    print(json.dumps({x: got.get(x) for x in ("migrate", "set_up_ok", "built", "sam", "riley", "fine_tip", "fine_tip_command")})[:700])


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
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda x: mark(*x), [(t, a, n, m) for t, a, n in cells() for m in range(1, MARKS + 1)]))
    table()


if __name__ == "__main__":
    main()
