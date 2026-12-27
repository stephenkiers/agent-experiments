"""T7: undo, redo, backup, restore. (No gifts or second reader here: T7 is built beside T6 and T8.)"""
import json
from .lib import check, eq, expect, shares


@check("T7-01", "an undone purchase leaves the list, the search, the totals and the counts; purchase-get still prints it")
def _(s):
    ana = s.person("Ana")
    a = s.purchase([("Tea", "4.00", {"person": ana})], date="2026-03-10")
    b = s.purchase([("Lamp", "30.00", {"person": ana}), ("Bread", "3.50")], date="2026-03-12")
    c = s.purchase([("Rice", "6.00")], date="2026-03-14")
    eq([x["undone"] for x in s.ok("purchase-list")], [False, False, False], "undone on new purchases")
    out = s.ok("undo", {"purchase": b["id"], "why": "entered on the wrong day"})
    eq([out["kind"], out["id"], out["undone"]], ["purchase", b["id"], True], "undo prints")
    eq(s.ids(), [a["id"], c["id"]], "purchase-list")
    eq(s.ids("purchase-search", {}), [a["id"], c["id"]], "purchase-search")
    eq(s.ok("purchase-count", {})["count"], 2, "purchase-count")
    eq(s.totals(), {"total": "10.00", "unassigned": "6.00", ana: "4.00"}, "totals")
    g = s.get(b["id"])
    eq([g["id"], g["undone"], g["total"]], [b["id"], True, "33.50"], "purchase-get of the undone purchase")
    eq([(x["id"], x["undone"]) for x in s.ok("purchase-list", {"include_undone": True})], [(a["id"], False), (b["id"], True), (c["id"], False)], "purchase-list with include_undone")


@check("T7-02", "redo brings a purchase back; undo and redo refuse what does not fit")
def _(s):
    ana = s.person("Ana")
    a = s.purchase([("Tea", "4.00", {"person": ana})], date="2026-03-10")
    b = s.purchase([("Lamp", "30.00", {"person": ana}), ("Bread", "3.50")], date="2026-03-12")
    s.err("redo", {"purchase": b["id"]}, "conflict")
    s.ok("undo", {"purchase": b["id"]})
    s.err("undo", {"purchase": b["id"]}, "conflict")
    out = s.ok("redo", {"purchase": b["id"]})
    eq([out["kind"], out["id"], out["undone"]], ["purchase", b["id"], False], "redo prints")
    eq(s.ids(), [a["id"], b["id"]], "purchase-list after redo")
    eq(s.totals(), {"total": "37.50", "unassigned": "3.50", ana: "34.00"}, "totals after redo")
    eq(s.get(b["id"])["undone"], False, "undone after redo")
    s.err("redo", {"purchase": b["id"]}, "conflict")
    s.err("undo", {"purchase": "no-such-purchase"}, "not_found")
    s.err("undo", {"rule": a["id"]}, "not_found")
    s.err("undo", {}, "invalid_input")
    s.err("undo", {"purchase": a["id"], "rule": "x"}, "invalid_input")
    eq(s.ids(), [a["id"], b["id"]], "purchase-list after refused undos")


@check("T7-03", "an undone return no longer counts, and its amount can be returned again")
def _(s):
    ana = s.person("Ana")
    p = s.purchase([("Lamp", "30.00", {"person": ana})])
    line = p["lines"][0]["id"]
    r1 = s.ok("return-add", {"line": line, "amount": "20.00", "date": "2026-03-20"})["id"]
    r2 = s.ok("return-add", {"line": line, "amount": "5.00", "date": "2026-03-21"})["id"]
    out = s.ok("undo", {"return": r1, "why": "wrong line"})
    eq([out["kind"], out["id"], out["undone"]], ["return", r1, True], "undo prints")
    g = s.get(p["id"])
    eq([g["returned"], g["lines"][0]["returned"], s.totals()[ana]], ["5.00", "5.00", "25.00"], "returned and totals after undo")
    s.ok("return-add", {"line": line, "amount": "25.00", "date": "2026-03-22"})
    s.ok("undo", {"return": r2})
    eq(s.get(p["id"])["returned"], "25.00", "returned after a second undo")
    s.ok("redo", {"return": r2})
    eq([s.get(p["id"])["returned"], s.totals()[ana]], ["30.00", "0.00"], "returned and totals after redo")
    s.err("undo", {"return": "no-such-return"}, "not_found")


@check("T7-04", "an undone rule leaves rule-list and assigns nothing more; what it assigned stays")
def _(s):
    ana = s.person("Ana")
    r = s.ok("rule-add", {"match": "bread", "person": ana})["id"]
    r2 = s.ok("rule-add", {"match": "jam", "person": ana})["id"]
    p = s.purchase([("Bread", "3.50")])
    out = s.ok("undo", {"rule": r})
    eq([out["kind"], out["id"], out["undone"]], ["rule", r, True], "undo prints")
    eq([x["id"] for x in s.ok("rule-list")], [r2], "rule-list")
    q = s.purchase([("Bread", "3.50"), ("Jam", "2.00")], date="2026-03-15")
    eq([shares(l) for l in q["lines"]], [[], [("person", ana, "2.00")]], "a new purchase after the undo")
    eq(s.ok("rule-apply")["assigned"], 0, "rule-apply after the undo")
    eq(shares(s.line(p["id"])), [("person", ana, "3.50")], "the line assigned before stays")
    s.ok("redo", {"rule": r})
    eq([x["id"] for x in s.ok("rule-list")], [r, r2], "rule-list after redo")
    eq(s.ok("rule-apply")["assigned"], 1, "rule-apply after redo")


@check("T7-05", "an undone purchase is not looked at by rule-apply or rule-suggest, and nothing is a copy of it")
def _(s):
    ana = s.person("Ana")
    a = s.purchase([("Soap", "2.00"), ("Tea", "1.00", {"person": ana}), ("Tea", "1.00", {"person": ana})])
    b = s.purchase([("Tea", "1.00", {"person": ana}), ("Tea", "1.00", {"person": ana})], date="2026-03-15")
    eq(len(s.ok("rule-suggest")), 1, "rule-suggest before the undo")
    s.ok("undo", {"purchase": a["id"]})
    eq(s.ok("rule-suggest"), [], "rule-suggest after the undo")
    s.ok("rule-add", {"match": "soap", "person": ana})
    eq(s.ok("rule-apply")["assigned"], 0, "rule-apply after the undo")
    eq(shares(s.line(a["id"])), [], "the undone purchase's line")
    c = s.purchase([("Bits", "4.00")])
    eq(c["duplicate_of"], None, "a purchase like the undone one is not a copy")
    eq(s.ok("duplicate-list"), [], "duplicate-list")
    s.ok("redo", {"purchase": a["id"]})
    eq(s.ok("rule-apply")["assigned"], 1, "rule-apply after redo")


@check("T7-06", "undo-list prints what is undone now, in the order it was undone, with why")
def _(s):
    ana = s.person("Ana")
    eq(s.ok("undo-list"), [], "nothing undone")
    r = s.ok("rule-add", {"match": "bread", "person": ana})["id"]
    p = s.purchase([("Lamp", "30.00")])
    q = s.purchase([("Vase", "9.00")])
    ret = s.ok("return-add", {"line": p["lines"][0]["id"], "amount": "1.00", "date": "2026-03-20"})["id"]
    s.ok("undo", {"return": ret, "why": "wrong line"})
    s.ok("undo", {"purchase": q["id"], "why": "first try"})
    s.ok("undo", {"rule": r})
    s.ok("redo", {"purchase": q["id"]})
    s.ok("undo", {"purchase": p["id"], "why": "entered on the wrong day"})
    s.ok("undo", {"purchase": q["id"], "why": "second try"})
    eq([(x["kind"], x["id"], x["why"]) for x in s.ok("undo-list")],
       [("return", ret, "wrong line"), ("rule", r, None), ("purchase", p["id"], "entered on the wrong day"), ("purchase", q["id"], "second try")], "undo-list")
    s.ok("redo", {"rule": r})
    eq([x["kind"] for x in s.ok("undo-list")], ["return", "purchase", "purchase"], "undo-list after a redo")


def busy(s):
    """A database with a bit of everything T1 to T5 and undo can store."""
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    s.ok("rule-add", {"match": "bread", "person": ben})
    r2 = s.ok("rule-add", {"match": "jam", "project": kit})["id"]
    a = s.purchase([("Dinner", "10.00"), ("Bread", "3.50"), ("Lamp", "30.00", {"person": ana}, 2)], date="2026-03-14")
    s.ok("line-split", {"line": a["lines"][0]["id"], "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}, {"project": kit, "value": 1}]})
    s.ok("return-add", {"line": a["lines"][2]["id"], "amount": "5.00", "date": "2026-03-20"})
    ret = s.ok("return-add", {"line": a["lines"][2]["id"], "amount": "2.00", "date": "2026-03-21"})["id"]
    s.purchase([("Dinner", "43.50")], date="2026-03-14")
    c = s.purchase([("Wine", "9.00", {"person": ben})], date="2026-01-05", currency="EUR", merchant="Cellar")
    d = s.purchase([("Dinner", "43.50")], date="2026-03-14")
    s.ok("duplicate-resolve", {"purchase": d["id"], "keep": False})
    s.ok("undo", {"purchase": c["id"], "why": "not ours"})
    s.ok("undo", {"return": ret})
    s.ok("undo", {"rule": r2, "why": "too wide"})
    return a


def picture(s):
    """What a set of commands prints, for comparing two databases."""
    listed = s.ok("purchase-list", {"include_undone": True})
    return {"people": s.ok("person-list"), "projects": s.ok("project-list"), "rules": s.ok("rule-list"), "list": listed,
            "each": [s.get(p["id"]) for p in listed], "usd": s.ok("totals", {"currency": "USD"}), "eur": s.ok("totals", {"currency": "EUR"}),
            "duplicates": s.ok("duplicate-list"), "undone": s.ok("undo-list"), "count": s.ok("purchase-count", {}), "suggest": s.ok("rule-suggest")}


@check("T7-07", "backup then restore into a new database: every command prints the same, with the same ids")
def _(s):
    busy(s)
    path = str(s.tmp / "all.backup")
    eq(s.ok("backup", {"file": path}), {"file": path}, "backup prints")
    before = picture(s)
    expect(len(before["list"]) == 3 and len(before["undone"]) == 3 and len(before["duplicates"]) == 1, "the database for this check is as planned")
    t = s.fresh()
    eq(t.ok("restore", {"file": path}), {"ok": True}, "restore prints")
    after = picture(t)
    for key in before:
        eq(after[key], before[key], f"{key} after restore")


@check("T7-08", "after a restore the engine goes on working: redo, new purchases, order added")
def _(s):
    a = busy(s)
    path = str(s.tmp / "all.backup")
    s.ok("backup", {"file": path})
    t = s.fresh()
    t.ok("restore", {"file": path})
    undone = t.ok("undo-list")
    t.ok("redo", {"purchase": undone[0]["id"]})
    t.ok("redo", {"rule": undone[2]["id"]})
    cy = t.person("Cy")
    eq([p["name"] for p in t.ok("person-list")], ["Ana", "Ben", "Cy"], "person-list after adding to a restored database")
    p = t.purchase([("Jam", "2.00"), ("Bread", "1.00")], date="2026-03-14")
    eq(t.ids()[-1], p["id"], "a new purchase on the same date comes last")
    expect(p["id"] not in [x["id"] for x in s.ok("purchase-list", {"include_undone": True})], "a new id is not one that was restored")
    eq([len(l["shares"]) for l in p["lines"]], [1, 1], "restored rules assign new lines")
    eq(t.ok("totals", {"currency": "EUR"})["total"], "9.00", "totals in EUR after redo")
    t.err("return-add", {"line": a["lines"][2]["id"], "amount": "25.01", "date": "2026-03-25"}, "conflict")
    t.ok("return-add", {"line": a["lines"][2]["id"], "amount": "25.00", "date": "2026-03-25"})


@check("T7-09", "restore is for a new database only; bad files are refused; backup writes over a file")
def _(s):
    busy(s)
    path = str(s.tmp / "all.backup")
    with open(path, "w") as f:
        f.write("old words")
    s.ok("backup", {"file": path})
    before = picture(s)
    s.err("restore", {"file": path}, "conflict")
    eq(picture(s), before, "the database after a refused restore")
    t = s.fresh()
    t.person("Zed")
    t.err("restore", {"file": path}, "conflict")
    eq([p["name"] for p in t.ok("person-list")], ["Zed"], "a database with one person after a refused restore")
    u = s.fresh()
    u.err("restore", {"file": str(s.tmp / "nothing-here.backup")}, "not_found")
    u.err("restore", {"file": s.write("words.txt", "these are just words\n")}, "invalid_input")
    u.err("restore", {"file": s.write("other.json", json.dumps({"people": "many"}))}, "invalid_input")
    u.err("restore", {}, "invalid_input")
    eq([u.ok("person-list"), u.ok("purchase-list", {"include_undone": True})], [[], []], "the database stays empty")
    eq(u.ok("restore", {"file": path}), {"ok": True}, "restore after refused files")
    eq(picture(u), before, "the restored database")
