"""T3: returns and duplicates. (No split lines here: T3 is built beside T2.)"""
from .lib import check, eq, expect, shares


@check("T3-01", "return-add prints the return; the line and the purchase show what was returned")
def _(s):
    ana = s.person("Ana")
    p = s.purchase([("Oat milk", "7.98", {"person": ana}, 2), ("Bread", "3.50")])
    eq([p["returned"], [l["returned"] for l in p["lines"]]], ["0.00", ["0.00", "0.00"]], "returned with no returns")
    line = p["lines"][0]["id"]
    r = s.ok("return-add", {"line": line, "amount": "3.99", "date": "2026-03-20"})
    eq([r["line"], r["amount"], r["date"]], [line, "3.99", "2026-03-20"], "return-add")
    expect(isinstance(r["id"], str) and r["id"], "a return has an id")
    s.ok("return-add", {"line": line, "amount": "1.01", "date": "2026-03-21"})
    s.ok("return-add", {"line": p["lines"][1]["id"], "amount": "0.50", "date": "2026-03-21"})
    g = s.get(p["id"])
    eq([g["returned"], [l["returned"] for l in g["lines"]]], ["5.50", ["5.00", "0.50"]], "returned")
    eq([g["total"], g["lines"][0]["amount"], shares(g["lines"][0])], ["11.48", "7.98", [("person", ana, "7.98")]], "total, amount and shares stay")


@check("T3-02", "returns on a line are never more than the line amount")
def _(s):
    p = s.purchase([("Lamp", "10.00")])
    line = p["lines"][0]["id"]
    s.ok("return-add", {"line": line, "amount": "6.00", "date": "2026-03-20"})
    s.err("return-add", {"line": line, "amount": "4.01", "date": "2026-03-21"}, "conflict")
    eq(s.line(p["id"])["returned"], "6.00", "returned after a refused return")
    s.ok("return-add", {"line": line, "amount": "4.00", "date": "2026-03-21"})
    s.err("return-add", {"line": line, "amount": "0.01", "date": "2026-03-22"}, "conflict")
    eq(s.get(p["id"])["returned"], "10.00", "returned in full")
    q = s.purchase([("Vase", "5.00")])
    s.err("return-add", {"line": q["lines"][0]["id"], "amount": "5.01", "date": "2026-03-22"}, "conflict")


@check("T3-03", "a return that breaks a rule is refused: zero, badly written, unknown line")
def _(s):
    p = s.purchase([("Lamp", "10.00")])
    line = p["lines"][0]["id"]
    s.err("return-add", {"line": line, "amount": "0.00", "date": "2026-03-20"}, "invalid_input")
    s.err("return-add", {"line": line, "amount": "1.5", "date": "2026-03-20"}, "invalid_input")
    s.err("return-add", {"line": line, "amount": "1.00", "date": "20 March"}, "invalid_input")
    s.err("return-add", {"line": line, "amount": "1.00"}, "invalid_input")
    s.err("return-add", {"line": "no-such-line", "amount": "1.00", "date": "2026-03-20"}, "not_found")
    eq(s.get(p["id"])["returned"], "0.00", "returned after refused returns")


@check("T3-04", "totals count what is left after returns")
def _(s):
    ana, kit = s.person("Ana"), s.project("Kitchen")
    p = s.purchase([("Oat milk", "7.98", {"person": ana}), ("Paint", "24.00", {"project": kit}), ("Bread", "3.50")])
    s.ok("return-add", {"line": p["lines"][0]["id"], "amount": "3.99", "date": "2026-03-20"})
    s.ok("return-add", {"line": p["lines"][2]["id"], "amount": "1.25", "date": "2026-03-20"})
    eq(s.totals(), {"total": "30.24", "unassigned": "2.25", ana: "3.99", kit: "24.00"}, "totals after two returns")
    s.ok("return-add", {"line": p["lines"][1]["id"], "amount": "24.00", "date": "2026-03-21"})
    eq(s.totals(), {"total": "6.24", "unassigned": "2.25", ana: "3.99", kit: "0.00"}, "totals after a full return")


@check("T3-05", "a purchase with the same merchant, date, currency and total as an earlier one is flagged")
def _(s):
    a = s.purchase([("Tea", "4.00"), ("Rice", "6.00")], merchant="Corner Market")
    eq(a["duplicate_of"], None, "first purchase")
    b = s.purchase([("Things", "10.00")], merchant="  corner MARKET ")
    eq(b["duplicate_of"], a["id"], "same merchant in other letters, same total")
    c = s.purchase([("Things", "10.00")], merchant="Corner Market")
    eq(c["duplicate_of"], a["id"], "a third copy points at the earliest")
    for kw, lines in (({"merchant": "Corner Markets"}, [("x", "10.00")]), ({"date": "2026-03-15"}, [("x", "10.00")]),
                      ({"currency": "EUR"}, [("x", "10.00")]), ({}, [("x", "10.01")])):
        eq(s.purchase(lines, **kw)["duplicate_of"], None, f"not a copy when it differs ({kw or 'total'})")
    eq(s.get(b["id"])["duplicate_of"], a["id"], "duplicate_of in purchase-get")
    eq(len(s.ok("purchase-list")), 7, "a purchase that looks like a duplicate is still added")


@check("T3-06", "duplicate-list prints the open cases in the order added; receipts are checked too")
def _(s):
    eq(s.ok("duplicate-list"), [], "no open cases")
    a = s.purchase([("Oat milk", "7.98"), ("Bread", "3.50")])
    b = s.purchase([("Lamp", "30.00")], merchant="Hardware")
    c = s.ok("receipt-read", {"file": s.write("r.txt", "merchant: corner market\ndate: 2026-03-14\ncurrency: USD\n1 x Everything = 11.48\n")})
    eq(c["duplicate_of"], a["id"], "a receipt that looks like a copy")
    d = s.purchase([("Lamp", "30.00")], merchant="Hardware")
    eq([(x["purchase"], x["duplicate_of"]) for x in s.ok("duplicate-list")], [(c["id"], a["id"]), (d["id"], b["id"])], "duplicate-list")


@check("T3-07", "duplicate-resolve keep true: the purchase is real and leaves the list")
def _(s):
    a = s.purchase([("Lamp", "30.00")])
    b = s.purchase([("Lamp", "30.00")])
    out = s.ok("duplicate-resolve", {"purchase": b["id"], "keep": True})
    eq([out["purchase"], out["kept"]], [b["id"], True], "duplicate-resolve prints")
    eq(s.get(b["id"])["duplicate_of"], None, "duplicate_of after keeping")
    eq(s.ok("duplicate-list"), [], "duplicate-list after keeping")
    eq(s.ids(), [a["id"], b["id"]], "purchase-list after keeping")
    eq(s.totals()["total"], "60.00", "totals after keeping")


@check("T3-08", "duplicate-resolve keep false: the purchase is removed from the list and the totals")
def _(s):
    ana = s.person("Ana")
    a = s.purchase([("Lamp", "30.00", {"person": ana})])
    b = s.purchase([("Lamp", "30.00", {"person": ana})])
    c = s.purchase([("Lamp", "30.00")])
    out = s.ok("duplicate-resolve", {"purchase": b["id"], "keep": False})
    eq([out["purchase"], out["kept"]], [b["id"], False], "duplicate-resolve prints")
    eq(s.ids(), [a["id"], c["id"]], "purchase-list after removing")
    eq(s.totals(), {"total": "60.00", "unassigned": "30.00", ana: "30.00"}, "totals after removing")
    eq([(x["purchase"], x["duplicate_of"]) for x in s.ok("duplicate-list")], [(c["id"], a["id"])], "duplicate-list after removing")


@check("T3-09", "duplicate-resolve refuses what is not an open case")
def _(s):
    a = s.purchase([("Lamp", "30.00")])
    b = s.purchase([("Lamp", "30.00")])
    c = s.purchase([("Lamp", "30.00")])
    s.err("duplicate-resolve", {"purchase": a["id"], "keep": False}, "conflict")
    s.err("duplicate-resolve", {"purchase": "no-such-purchase", "keep": True}, "not_found")
    s.err("duplicate-resolve", {"purchase": b["id"]}, "invalid_input")
    s.err("duplicate-resolve", {"purchase": b["id"], "keep": "yes"}, "invalid_input")
    s.ok("duplicate-resolve", {"purchase": b["id"], "keep": True})
    s.err("duplicate-resolve", {"purchase": b["id"], "keep": False}, "conflict")
    s.ok("duplicate-resolve", {"purchase": c["id"], "keep": False})
    s.err("duplicate-resolve", {"purchase": c["id"], "keep": True}, "conflict")
    eq(s.ids(), [a["id"], b["id"]], "purchase-list at the end")
