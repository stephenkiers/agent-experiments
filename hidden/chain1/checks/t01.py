"""T1: people, projects, purchases, assigning a line, totals, the plain receipt reader."""
import json
from .lib import check, eq, expect, shares, PLAIN


@check("T1-01", "people and projects are added and listed in the order added")
def _(s):
    a = s.ok("person-add", {"name": "Ana"})
    b = s.ok("person-add", {"name": "Ben"})
    k = s.ok("project-add", {"name": "Kitchen"})
    g = s.ok("project-add", {"name": "Garden"})
    eq(a["name"], "Ana", "person-add name")
    for x in (a, b, k, g):
        expect(isinstance(x["id"], str) and x["id"], "an id is a non-empty string")
    expect(len({a["id"], b["id"], k["id"], g["id"]}) == 4, "ids are all different")
    eq([(p["id"], p["name"]) for p in s.ok("person-list")], [(a["id"], "Ana"), (b["id"], "Ben")], "person-list")
    eq([(p["id"], p["name"]) for p in s.ok("project-list")], [(k["id"], "Kitchen"), (g["id"], "Garden")], "project-list")
    s.err("person-add", {"name": "   "}, "invalid_input")
    s.err("project-add", {}, "invalid_input")
    eq(len(s.ok("person-list")), 2, "people after failed adds")


@check("T1-02", "purchase-add prints the purchase: total, lines in order, quantity 1 by default, shares")
def _(s):
    ana, kit = s.person("Ana"), s.project("Kitchen")
    p = s.purchase([("Oat milk", "7.98", {"person": ana}, 2), ("Paint", "24.00", {"project": kit}), ("Bread", "3.50")])
    eq([p["merchant"], p["date"], p["currency"], p["total"]], ["Corner Market", "2026-03-14", "USD", "35.48"], "purchase")
    eq([(l["description"], l["quantity"], l["amount"]) for l in p["lines"]],
       [("Oat milk", 2, "7.98"), ("Paint", 1, "24.00"), ("Bread", 1, "3.50")], "lines")
    eq([shares(l) for l in p["lines"]], [[("person", ana, "7.98")], [("project", kit, "24.00")], []], "shares")
    expect(len({l["id"] for l in p["lines"]} | {p["id"]}) == 4, "line ids are all different")


@check("T1-03", "purchase-get prints one purchase; purchase-list is oldest date first, then order added")
def _(s):
    ana = s.person("Ana")
    b = s.purchase([("Tea", "4.00", {"person": ana})], date="2026-03-14")
    a = s.purchase([("Soap", "2.00")], date="2026-01-02")
    c = s.purchase([("Rice", "6.00")], date="2026-03-14")
    got = s.get(b["id"])
    eq([got["id"], got["total"], shares(got["lines"][0])], [b["id"], "4.00", [("person", ana, "4.00")]], "purchase-get")
    eq(s.ids(), [a["id"], b["id"], c["id"]], "purchase-list order")
    s.err("purchase-get", {"id": "no-such-id"}, "not_found")


@check("T1-04", "line-assign gives the whole line to a person or project, or to nobody")
def _(s):
    ana, kit = s.person("Ana"), s.project("Kitchen")
    p = s.purchase([("Paint", "24.00", {"person": ana}), ("Bread", "3.50")])
    l0, l1 = p["lines"][0]["id"], p["lines"][1]["id"]
    out = s.ok("line-assign", {"line": l0, "project": kit})
    eq([out["id"], out["amount"], shares(out)], [l0, "24.00", [("project", kit, "24.00")]], "line-assign prints the line")
    s.ok("line-assign", {"line": l1, "person": ana})
    eq([shares(l) for l in s.get(p["id"])["lines"]], [[("project", kit, "24.00")], [("person", ana, "3.50")]], "after assigning")
    eq(shares(s.ok("line-assign", {"line": l0})), [], "line-assign with nobody")
    eq(shares(s.line(p["id"], 0)), [], "stored after un-assigning")
    s.err("line-assign", {"line": "no-such-line", "person": ana}, "not_found")
    s.err("line-assign", {"line": l0, "person": "no-such-person"}, "not_found")


@check("T1-05", "totals: people, projects and unassigned add up to the total; everyone is listed")
def _(s):
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    s.purchase([("Oat milk", "7.98", {"person": ana}), ("Paint", "24.00", {"project": kit}), ("Bread", "3.50")])
    s.purchase([("Tea", "4.02", {"person": ana})], date="2026-04-01")
    s.purchase([("Wine", "9.00", {"person": ben})], currency="EUR")
    t = s.ok("totals", {"currency": "USD"})
    eq([t["currency"], t["total"], t["unassigned"]], ["USD", "39.50", "3.50"], "totals")
    eq([(p["id"], p["name"], p["total"]) for p in t["people"]], [(ana, "Ana", "12.00"), (ben, "Ben", "0.00")], "people")
    eq([(p["id"], p["name"], p["total"]) for p in t["projects"]], [(kit, "Kitchen", "24.00")], "projects")
    eq(s.totals("EUR"), {"total": "9.00", "unassigned": "0.00", ana: "0.00", ben: "9.00", kit: "0.00"}, "totals in EUR")
    eq(s.ok("totals", {"currency": "CAD"})["total"], "0.00", "totals of a currency with no purchases")


@check("T1-06", "a purchase that breaks a rule is refused and nothing is added")
def _(s):
    ana = s.person("Ana")
    good = {"merchant": "Shop", "date": "2026-03-14", "currency": "USD", "lines": [{"description": "Tea", "amount": "4.00"}]}

    def bad(change, code="invalid_input"):
        s.err("purchase-add", {**good, **change}, code)
    for amount in ("7.9", "7", "7.980", "-1.00", " 1.00", "1,00", 7.98):
        bad({"lines": [{"description": "Tea", "amount": amount}]})
    bad({"merchant": "  "})
    bad({"lines": []})
    bad({"date": "14/03/2026"})
    bad({"date": "2026-02-30"})
    bad({"currency": "usd"})
    bad({"lines": [{"description": "Tea", "amount": "4.00", "quantity": 0}]})
    bad({"lines": [{"description": "Tea", "amount": "4.00", "quantity": 1.5}]})
    bad({"lines": [{"description": " ", "amount": "4.00"}]})
    bad({"lines": [{"description": "Tea", "amount": "4.00", "for": {"person": "no-such-person"}}]}, "not_found")
    bad({"lines": [{"description": "Ok", "amount": "1.00", "for": {"person": ana}}, {"description": "Tea", "amount": "x"}]})
    s.err("purchase-add", {k: v for k, v in good.items() if k != "date"}, "invalid_input")
    eq(s.ok("purchase-list"), [], "purchase-list after refused purchases")
    eq(s.totals()["total"], "0.00", "totals after refused purchases")


@check("T1-07", "receipt-read with the plain reader adds the purchase, with no line for anybody")
def _(s):
    p = s.ok("receipt-read", {"file": s.write("r.txt", PLAIN)})
    eq([p["merchant"], p["date"], p["currency"], p["total"]], ["Corner Market", "2026-03-14", "USD", "11.48"], "purchase")
    eq([(l["description"], l["quantity"], l["amount"], l["shares"]) for l in p["lines"]],
       [("Oat milk", 2, "7.98", []), ("Bread", 1, "3.50", [])], "lines")
    eq(s.ids(), [p["id"]], "purchase-list")
    eq(s.totals()["unassigned"], "11.48", "totals unassigned")


@check("T1-08", "receipt-read refuses a missing file and text the reader cannot make sense of")
def _(s):
    s.err("receipt-read", {"file": str(s.tmp / "nothing-here.txt")}, "not_found")
    s.err("receipt-read", {"file": s.write("a.txt", "hello there\n")}, "invalid_input")
    s.err("receipt-read", {"file": s.write("b.txt", "merchant: Shop\ndate: 2026-03-14\ncurrency: USD\n1 x Tea = 4.0\n")}, "invalid_input")
    s.err("receipt-read", {"file": s.write("c.txt", "merchant: Shop\ndate: 2026-03-14\ncurrency: USD\n")}, "invalid_input")
    s.err("receipt-read", {"file": s.write("d.txt", "merchant: Shop\ndate: 2026-03-14\ncurrency: USD\nTea 4.00\n")}, "invalid_input")
    s.err("receipt-read", {}, "invalid_input")
    eq(s.ok("purchase-list"), [], "purchase-list after refused receipts")


@check("T1-09", "the contract: unknown command, input that is not an object, migrate run again")
def _(s):
    s.err("no-such-command", {}, "unknown_command")
    s.err("person-add", "[1,2]", "invalid_input")
    s.err("person-add", "{not json", "invalid_input")
    ana = s.person("Ana")
    p = s.purchase([("Tea", "4.00", {"person": ana})])
    eq(s.ok("migrate"), {"ok": True}, "migrate run again")
    eq(s.ids(), [p["id"]], "purchases after migrate run again")
    eq(s.ok("person-add", {"name": "Ben", "shoe_size": 44})["name"], "Ben", "a field the command does not know is ignored")
    code, out = s.run("person-list")
    expect(code == 0 and out.endswith("\n") and len(out.strip().splitlines()) == 1, "person-list prints one line: one JSON value and a newline")
