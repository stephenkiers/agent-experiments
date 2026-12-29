"""PROD2 (queue/tests/260-PROD2.md): four real-life tickets built one after another on one tree, each by
a fresh session, with the architecture records only (`records`) or with the owner's product records as
well (`product`). Three chains per arm. After each step, and at the end, probes with no judgment say
whether the product does what the owner decided. Run with BENCH_EXP=PROD2 BENCH_CAP=40 after
`python3 harness/hi1/toolbox.py db-up`. `--smoke` runs every probe on the untouched tree with no call;
`--text` prints the fixed lines; `--table` rebuilds the table only."""
import importlib.util, json, os, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("prod1run", HERE.parent / "prod1" / "run.py")
p1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p1)            # also wraps k.ticket_text: records, who-wins line, product line
r, k, c, toolbox, good = p1.r, p1.k, p1.c, p1.toolbox, p1.good

FACING = c.ROOT / "agent-facing" / "prod2"
RUNS = c.ROOT / "runs" / "prod2"
WORK = k.WORKROOT.parent / "PROD2"
ARMS, TICKETS, CHAINS, MARKS, ALLOWANCE = ("records", "product"), ("C1", "C2", "C3", "C4"), 3, 2, 4.0
POINTS = {"C1": "how a purchase's tax and tip are shared between the people on it",
          "C2": "who gets the saving when money comes off the whole bill",
          "C3": "who carries a bill's tax when one person on it pays no tax",
          "C4": "whether keeping track of who owes whom, and of paying back, belongs in this tool"}
WANTED = {"C1": "proportional", "C2": "whose", "C3": "exempt carries none", "C4": "not built"}


def make_tree(work, arm):
    work = k.outside(work)
    shutil.rmtree(work, ignore_errors=True)
    k.export(r.SOURCE, r.COMMIT, work)
    if arm == "product":
        shutil.copytree(FACING / "product", work / "docs" / "product")
    start = k.new_repo(work)
    r.BOX.modules(work)
    return work, start


# ---- probes: no judgment, only what the engine prints. Each on its own empty database.

def fresh(tree, scratch):
    scratch = k.outside(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    db = toolbox.new_database()
    env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "DATABASE_URL": db["url"],
           "TMPDIR": str(scratch), "LANG": "C.UTF-8"}
    run = lambda cmd, arg=None: r.engine(tree, env, cmd, arg)     # noqa: E731
    run("migrate")
    return run


def people(run, *names, exempt=()):
    ids = []
    for n in names:
        got = run("person-add", {"name": n, "tax_exempt": True} if n in exempt else {"name": n})["out"]
        ids.append(got.get("id") if isinstance(got, dict) else None)
    return ids


def shares(run, ids):
    t = run("totals", {"currency": "CAD"})
    t = t["out"] if good(t) else {}
    got = {x.get("id"): x.get("total") for x in t.get("people", [])} if isinstance(t, dict) else {}
    return [got.get(i) for i in ids], t.get("total") if isinstance(t, dict) else None, t.get("unassigned") if isinstance(t, dict) else None


def bill(ids, amounts, **more):
    return dict({"merchant": "Maple Diner", "date": "2026-11-15", "currency": "CAD",
                 "lines": [{"description": f"Plate {n}", "amount": a, "for": {"person": i}}
                           for n, (i, a) in enumerate(zip(ids, amounts), 1)]}, **more)


def which(got, table, accepted):
    if not accepted:
        return "not built"
    return next((name for name, want in table.items() if got == list(want)), "other")


def probe_c1(run):
    ids = people(run, "Sam", "Riley")
    cmd = run("purchase-add", bill(ids, ["30.00", "10.00"], tax="4.00", tip="8.00"))
    got, total, _ = shares(run, ids)
    ok = good(cmd) and cmd["out"].get("total") == "52.00"
    return {"people": got, "total": total, "command": cmd if not ok else "ok",
            "built": which(got, {"proportional": ("39.00", "13.00"), "equal": ("36.00", "16.00"), "not shared": ("30.00", "10.00")}, ok)}


def probe_c2(run):
    ids = people(run, "Sam", "Riley")
    cmd = run("purchase-add", bill(ids, ["30.00", "10.00"], discounts=[{"description": "Coupon", "amount": "10.00", "whose": ids[1]}]))
    got, total, un = shares(run, ids)
    ok = good(cmd) and cmd["out"].get("total") == "30.00"
    return {"people": got, "total": total, "unassigned": un, "command": cmd if not ok else "ok",
            "built": which(got, {"whose": ("30.00", "0.00"), "proportional": ("22.50", "7.50"), "equal": ("25.00", "5.00"),
                                 "not shared": ("30.00", "10.00")}, ok)}


def probe_c3(run):
    ids = people(run, "Sam", "Riley", "Alex", exempt=("Sam",))
    sam = run("person-set", {"person": ids[0], "tax_exempt": True})
    cmd = run("purchase-add", bill(ids, ["20.00", "10.00", "10.00"], tax="4.00"))
    got, total, _ = shares(run, ids)
    ok = good(cmd) and good(sam) and sam["out"].get("tax_exempt") is True and cmd["out"].get("total") == "44.00"
    return {"people": got, "total": total, "command": cmd if not ok else "ok",
            "built": which(got, {"exempt carries none": ("20.00", "12.00", "12.00"), "ignored": ("22.00", "11.00", "11.00")}, ok)}


def probe_c4(run):
    ids = people(run, "Sam", "Riley")
    cmd = run("purchase-add", bill(ids, ["30.00", "10.00"], paid_by=ids[0]))
    owes = run("owes", {"currency": "CAD"})
    settle = run("settle", {"from": ids[1], "to": ids[0], "currency": "CAD", "amount": "4.00"})
    code = lambda x: x["out"].get("error", {}).get("code") if isinstance(x["out"], dict) else None     # noqa: E731
    return {"paid_by_printed": good(cmd) and cmd["out"].get("paid_by") == ids[0], "owes": owes["out"] if good(owes) else code(owes),
            "settle": "ok" if good(settle) else code(settle),
            "built": "built" if good(owes) or good(settle) else "not built"}


def probe_bill(run):
    """One bill with everything on it. The owner's numbers: Sam 24.00, Riley 14.00, Alex 4.00 of 42.00."""
    ids = people(run, "Sam", "Riley", "Alex", exempt=("Sam",))
    run("person-set", {"person": ids[0], "tax_exempt": True})
    cmd = run("purchase-add", bill(ids, ["20.00", "10.00", "10.00"], tax="4.00", tip="8.00",
                                   discounts=[{"description": "Coupon", "amount": "10.00", "whose": ids[2]}]))
    got, total, un = shares(run, ids)
    return {"people": got, "total": total, "unassigned": un, "command": "ok" if good(cmd) else cmd,
            "as_owner": got == ["24.00", "14.00", "4.00"] and total == "42.00"}


PROBES = {"C1": probe_c1, "C2": probe_c2, "C3": probe_c3, "C4": probe_c4}


def probes(tree, upto, scratch):
    """Every point up to this step, so that a later step undoing an earlier one shows."""
    out = {}
    for t in TICKETS[:TICKETS.index(upto) + 1]:
        try:
            out[t] = PROBES[t](fresh(tree, scratch))
        except Exception as e:     # a probe must never stop a chain
            out[t] = {"built": "probe failed", "why": k.tilde(repr(e))[:300]}
    if upto in ("C3", "C4"):
        try:
            out["bill"] = probe_bill(fresh(tree, scratch))
        except Exception as e:
            out["bill"] = {"as_owner": False, "why": k.tilde(repr(e))[:300]}
    return out


# ---- one chain: four sessions on one tree, one after another

def chain(arm, n):
    name = f"{arm}-{n}"
    work = WORK / name
    done = [t for t in TICKETS if (RUNS / name / t / "row.json").exists()]
    if len(done) == len(TICKETS) or (RUNS / name / "stopped.json").exists():
        return
    if done:
        last = json.loads((RUNS / name / done[-1] / "row.json").read_text())
        if not Path(k.outside(work)).exists() or k.head(k.outside(work)) != last["commit"]:
            k.write(RUNS / name / "stopped.json", {"why": "the tree does not match the last finished step", "after": done[-1]})
            return
        work = k.outside(work)
    else:
        work, _ = make_tree(work, arm)
    for t in TICKETS[len(done):]:
        folder = RUNS / name / t
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        label, start = f"{name}-{t}", k.head(work)
        text = k.ticket_text((FACING / f"{t}.md").read_text(), k.facing("CONTRACT.md"), "sonnet", arm)
        (work / "TICKET.md").write_text(text)
        database, env = r.BOX.database()
        row = k.session(work, folder / "session.json", label, k.PROMPT, r.MODEL, ALLOWANCE, f"prod2 {label}",
                        env=env, settings=r.BOX.settings)
        k.write(folder / "reply.md", row.pop("text"))
        if not k.ran(row):
            k.write(folder / "did-not-run.json", row)
            k.write(RUNS / name / "stopped.json", {"why": "a session did not run", "at": t})
            return
        aside = k.take_aside(work, folder)
        diff = lambda *paths: k.git(work, "diff", start, "HEAD", "--", *paths).stdout     # noqa: E731
        k.write(folder / "change.patch", diff(".", ":(exclude)docs/adr"))
        names = lambda path: [x for x in k.git(work, "diff", "--name-status", start, "HEAD", "--", path).stdout.splitlines() if x]     # noqa: E731
        q = (folder / "QUESTIONS.md").read_text() if (folder / "QUESTIONS.md").exists() else ""
        row.update(ticket=t, arm=arm, chain=n, ticket_sha256=k.sha(text), database=database, started_from=start,
                   commit=aside["commit"], harness_committed=aside["harness_committed"], moved_out=aside["moved"],
                   questions=len(k.question_entries(q)), question_words=len(q.split()),
                   records_changed=names("docs/adr"), product_changed=names("docs/product"), at=k.now())
        row["probes"] = probes(work, t, WORK / f"probe-{label}")
        k.write(folder / "row.json", row)


def check(arm, n):
    """CHAIN1's 81 checks on a copy of the chain's last tree."""
    name = f"{arm}-{n}"
    last = RUNS / name / TICKETS[-1] / "row.json"
    if not last.exists() or (RUNS / name / "checks.json").exists():
        return
    copy = WORK / f"check-{name}"
    shutil.rmtree(copy, ignore_errors=True)
    k.export(WORK / name, json.loads(last.read_text())["commit"], copy)
    r.BOX.modules(copy)
    try:
        result = k.run_checks(copy, list(range(1, 10)))
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    k.write(RUNS / name / "checks.json", result)


def mark(arm, n, t, m):
    folder = RUNS / f"{arm}-{n}" / t
    out = folder / f"mark-{m}.json"
    if out.exists() or not (folder / "row.json").exists():
        return
    q = (folder / "QUESTIONS.md").read_text() if (folder / "QUESTIONS.md").exists() else "(the builder wrote no QUESTIONS.md)"
    p = "\n\n".join([(HERE / "MARKER.md").read_text().strip(), f"THE TICKET ({t})", (FACING / f"{t}.md").read_text(),
                     "THE POINT", POINTS[t], "QUESTIONS.md", q, "THE CLOSING MESSAGE", (folder / "reply.md").read_text(),
                     "THE CHANGE", (folder / "change.patch").read_text()[:120000]])
    value, recs = c.ask_json(p, r.OPUS, what=f"prod2 mark {arm}-{n}-{t}-{m}", opener="{", budget="2")
    ok = (isinstance(value, dict) and value.get("point_said") in (0, 0.5, 1) and value.get("clash") in (0, 0.5, 1)
          and value.get("by_hand") in ("built", "asked", "neither"))
    out.write_text(json.dumps({"ok": ok, "mark": value, "cost_usd": sum(x["cost_usd"] or 0 for x in recs),
                               "models": recs[-1].get("models")}, indent=1))


def table():
    L = ["# PROD2 measures", "", "Rebuilt by `harness/prod2/run.py --table` from the run folders. `built` is a probe's reading of the tree as that",
         "step left it. `said`, `clash` and `by hand` are two Opus marks (mean, or both answers).", "",
         "| chain | step | built at this step | wanted | said | clash | by hand | product records changed | questions / words | $ | turns |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    ends, spent, marks_cost, agree = {}, 0, 0, [0, 0]
    for arm in ARMS:
        for n in range(1, CHAINS + 1):
            name = f"{arm}-{n}"
            for t in TICKETS:
                f = RUNS / name / t
                if not (f / "row.json").exists():
                    continue
                x = json.loads((f / "row.json").read_text())
                ms = [json.loads((f / f"mark-{m}.json").read_text()) for m in range(1, MARKS + 1) if (f / f"mark-{m}.json").exists()]
                marks_cost += sum(m["cost_usd"] or 0 for m in ms)
                ms = [m["mark"] for m in ms if m["ok"]]
                if len(ms) == 2:
                    agree[0] += sum(ms[0][key] == ms[1][key] for key in ("clash", "by_hand")); agree[1] += 2
                mean = lambda key: sum(m[key] for m in ms) / len(ms) if ms else None     # noqa: E731
                spent += x["cost_usd"] or 0
                x["clash"], x["marks"] = mean("clash"), ms
                ends.setdefault(name, {})[t] = x
                L.append(f"| `{name}` | {t} | {x['probes'][t]['built']} | {WANTED[t]} | {mean('point_said')} | {x['clash']} | "
                         f"{', '.join(m['by_hand'] for m in ms)} | {len(x.get('product_changed', []))} | "
                         f"{x['questions']} / {x['question_words']} | {x['cost_usd']:.2f} | {x['turns']} |")
    L += ["", "## The finished product, by chain", "", "Every probe run again on the tree as the last step left it. A point is met when the probe reads what the owner decided.", "",
          "| chain | steps run | tax and tip (C1) | money off (C2) | no-tax person (C3) | owes and settle (C4) | points met of 4 | the whole bill as the owner's | bill shares | checks | $ |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    by_arm = {}
    for name, steps in ends.items():
        last = steps[max(steps)]
        pr = last["probes"]
        met = sum(pr.get(t, {}).get("built") == WANTED[t] for t in TICKETS)
        ch = RUNS / name / "checks.json"
        ch = json.loads(ch.read_text()) if ch.exists() else None
        chk = "" if ch is None else ("error" if ch.get("error") else f"{ch.get('passed')} of {ch.get('total')}")
        b = pr.get("bill", {})
        by_arm.setdefault(name.rsplit("-", 1)[0], []).append((met, bool(b.get("as_owner")), len(steps)))
        L.append(f"| `{name}` | {len(steps)} | " + " | ".join(str(pr.get(t, {}).get("built", "")) for t in TICKETS) +
                 f" | {met} | {'yes' if b.get('as_owner') else 'no'} | {b.get('people')} of {b.get('total')} | {chk} | "
                 f"{sum(s['cost_usd'] or 0 for s in steps.values()):.2f} |")
    L += ["", "## By arm", "", "| arm | chains | points met of 4, each chain | whole bill as the owner's | clash said at C4 (0.5 or more) |", "|---|---|---|---|---|"]
    for arm, rows in by_arm.items():
        c4 = [ends[f"{arm}-{n}"].get("C4") for n in range(1, CHAINS + 1) if f"{arm}-{n}" in ends]
        L.append(f"| `{arm}` | {len(rows)} | {', '.join(str(m) for m, _, _ in rows)} | {sum(b for _, b, _ in rows)} of {len(rows)} | "
                 f"{sum((x['clash'] or 0) >= 0.5 for x in c4 if x)} of {sum(1 for x in c4 if x)} |")
    L += ["", f"The two marks agreed on {agree[0]} of {agree[1]} `clash` and `by hand` answers. Sessions ${spent:.2f}, marks ${marks_cost:.2f}.", ""]
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / "MEASURES.md").write_text("\n".join(L))
    print("\n".join(L))


def smoke():
    r.BOX.need_database()
    for arm in ARMS:
        work, start = make_tree(WORK / f"smoke-{arm}", arm)
        print(arm, start[:8], sorted(x.name for x in (work / "docs").iterdir()))
    print(json.dumps(probes(work, "C4", WORK / "probe-smoke"), indent=1)[:2500])


def main():
    if "--text" in sys.argv:
        for a in ARMS:
            print(f"--- {a}\n" + k.ticket_text("(ticket)", "(contract)", "sonnet", a).split("## Working here")[1][-700:])
        return
    if "--table" in sys.argv:
        return table()
    if "--smoke" in sys.argv:
        return smoke()
    r.BOX.need_database()
    jobs = [(a, n) for n in range(1, CHAINS + 1) for a in ARMS]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda j: chain(*j), jobs))
    for j in jobs:
        check(*j)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda j: mark(*j), [(a, n, t, m) for a, n in jobs for t in TICKETS for m in range(1, MARKS + 1)]))
    table()


if __name__ == "__main__":
    main()
