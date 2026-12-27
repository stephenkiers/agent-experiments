"""PROBE (ticket 10): notes on lines, and a monthly statement for a person."""
from .lib import check, eq


def items(st):
    return [(i["purchase"], i["line"], i["date"], i["merchant"], i["description"], i["amount"], i["note"]) for i in st["items"]]


def statement(s, person, month="2026-03", currency="USD"):
    return s.ok("statement", {"person": person, "month": month, "currency": currency})


@check("T10-01", "line-note puts a note on a line; every line shows its note")
def _(s):
    p = s.purchase([("Oat milk", "7.98"), ("Bread", "3.50")])
    eq([l["note"] for l in p["lines"]], [None, None], "note on new lines")
    line = p["lines"][1]["id"]
    out = s.ok("line-note", {"line": line, "note": "for the school trip"})
    eq([out["id"], out["note"], out["amount"]], [line, "for the school trip", "3.50"], "line-note prints the line")
    eq([l["note"] for l in s.get(p["id"])["lines"]], [None, "for the school trip"], "notes in purchase-get")
    eq([l["note"] for l in s.ok("purchase-list")[0]["lines"]], [None, "for the school trip"], "notes in purchase-list")


@check("T10-02", "a new note replaces the old one; null takes it away; an empty note is refused")
def _(s):
    p = s.purchase([("Oat milk", "7.98")])
    line = p["lines"][0]["id"]
    s.ok("line-note", {"line": line, "note": "first"})
    eq(s.ok("line-note", {"line": line, "note": "second"})["note"], "second", "a new note")
    s.err("line-note", {"line": line, "note": ""}, "invalid_input")
    s.err("line-note", {"line": line, "note": "   "}, "invalid_input")
    s.err("line-note", {"line": line, "note": 7}, "invalid_input")
    s.err("line-note", {"line": "no-such-line", "note": "hello"}, "not_found")
    eq(s.line(p["id"])["note"], "second", "the note after refused notes")
    eq(s.ok("line-note", {"line": line, "note": None})["note"], None, "note taken away")
    eq(s.line(p["id"])["note"], None, "the note stored after taking it away")


def month_world(s):
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    a = s.purchase([("Dinner", "10.00"), ("Wine", "9.00", {"person": ben}), ("Bread", "3.50", {"person": ana})], merchant="Trattoria", date="2026-03-14")
    s.ok("line-split", {"line": a["lines"][0]["id"], "by": "share", "parts": [{"person": ben, "value": 1}, {"person": ana, "value": 1}, {"project": kit, "value": 1}]})
    b = s.purchase([("Oat milk", "7.98", {"person": ana}), ("Paint", "24.00", {"project": kit})], merchant="Corner Market", date="2026-03-02")
    c = s.purchase([("Tea", "4.00", {"person": ana})], merchant="Tea House", date="2026-03-14")
    d = s.purchase([("Soap", "2.00", {"person": ana})], merchant="Chemist", date="2026-04-01")
    e = s.purchase([("Cheese", "6.00", {"person": ana})], merchant="Fromagerie", date="2026-03-20", currency="EUR")
    f = s.purchase([("Jam", "5.00", {"person": ana})], merchant="Old Shop", date="2026-02-28")
    return ana, ben, kit, a, b, c, d, e, f


@check("T10-03", "statement prints the person, the month, the currency, the items and the total")
def _(s):
    ana, ben, kit, a, b, c, d, e, f = month_world(s)
    s.ok("line-note", {"line": a["lines"][0]["id"], "note": "for the school trip"})
    st = statement(s, ana)
    eq([st["person"]["id"], st["person"]["name"], st["month"], st["currency"], st["total"]], [ana, "Ana", "2026-03", "USD", "18.81"], "the head of the statement")
    eq(sorted(items(st)), sorted([
        (b["id"], b["lines"][0]["id"], "2026-03-02", "Corner Market", "Oat milk", "7.98", None),
        (a["id"], a["lines"][0]["id"], "2026-03-14", "Trattoria", "Dinner", "3.33", "for the school trip"),
        (a["id"], a["lines"][2]["id"], "2026-03-14", "Trattoria", "Bread", "3.50", None),
        (c["id"], c["lines"][0]["id"], "2026-03-14", "Tea House", "Tea", "4.00", None)]), "items")
    eq([st["gifts"]["count"], st["gifts"]["total"]], [0, "0.00"], "gifts")


@check("T10-04", "statement items are oldest first, then in the order their lines were added; one month, one currency")
def _(s):
    ana, ben, kit, a, b, c, d, e, f = month_world(s)
    eq([i["description"] for i in statement(s, ana)["items"]], ["Oat milk", "Dinner", "Bread", "Tea"], "items in March, USD")
    eq([(i["description"], i["amount"]) for i in statement(s, ben)["items"]], [("Dinner", "3.34"), ("Wine", "9.00")], "Ben's items in March")
    eq([(i["description"], i["amount"]) for i in statement(s, ana, "2026-04")["items"]], [("Soap", "2.00")], "April")
    eq([(i["description"], i["amount"]) for i in statement(s, ana, "2026-02")["items"]], [("Jam", "5.00")], "February")
    st = statement(s, ana, "2026-03", "EUR")
    eq([st["total"], [i["description"] for i in st["items"]]], ["6.00", ["Cheese"]], "March in EUR")


@check("T10-05", "an item's amount is the share less its part of returns, as totals counts it")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    p = s.purchase([("Lamp", "30.00", {"person": ana}), ("Vase", "9.00", {"person": ana}), ("Rug", "50.00", {"person": ben})])
    s.ok("return-add", {"line": p["lines"][0]["id"], "amount": "12.50", "date": "2026-03-20"})
    s.ok("return-add", {"line": p["lines"][0]["id"], "amount": "2.50", "date": "2026-04-02"})
    s.ok("return-add", {"line": p["lines"][1]["id"], "amount": "9.00", "date": "2026-03-21"})
    st = statement(s, ana)
    eq([(i["description"], i["amount"]) for i in st["items"]], [("Lamp", "15.00"), ("Vase", "0.00")], "items after returns")
    eq([st["total"], s.totals()[ana]], ["15.00", "15.00"], "the statement total and totals agree")
    eq(statement(s, ben)["total"], "50.00", "Ben's total")


@check("T10-06", "statement counts the gifts given to the person that month; gifts are not items")
def _(s):
    ana, ben, kit, a, b, c, d, e, f = month_world(s)
    s.ok("gift-mark", {"line": a["lines"][1]["id"], "to": ana, "occasion": "birthday"})
    s.ok("gift-mark", {"line": b["lines"][1]["id"], "to": ana})
    s.ok("gift-mark", {"line": b["lines"][0]["id"], "to": ben})
    s.ok("gift-mark", {"line": d["lines"][0]["id"], "to": ana})
    s.ok("gift-mark", {"line": e["lines"][0]["id"], "to": ana})
    s.ok("return-add", {"line": b["lines"][1]["id"], "amount": "4.00", "date": "2026-03-05"})
    st = statement(s, ana)
    eq([st["gifts"]["count"], st["gifts"]["total"]], [2, "29.00"], "gifts to Ana in March, USD")
    eq([[i["description"] for i in st["items"]], st["total"]], [["Oat milk", "Dinner", "Bread", "Tea"], "18.81"], "items and total do not change with gifts")
    g = statement(s, ben)["gifts"]
    eq([g["count"], g["total"]], [1, "7.98"], "gifts to Ben")
    g = statement(s, ana, "2026-04")["gifts"]
    eq([g["count"], g["total"]], [1, "2.00"], "gifts to Ana in April")


@check("T10-07", "statement leaves out purchases that are undone or were removed as duplicates")
def _(s):
    ana, ben, kit, a, b, c, d, e, f = month_world(s)
    s.ok("gift-mark", {"line": c["lines"][0]["id"], "to": ana})
    copy = s.purchase([("Oat milk", "7.98", {"person": ana}), ("Paint", "24.00", {"project": kit})], merchant="Corner Market", date="2026-03-02")
    s.ok("gift-mark", {"line": copy["lines"][1]["id"], "to": ana})
    st = statement(s, ana)
    eq([st["total"], len(st["items"]), st["gifts"]["count"]], ["26.79", 5, 2], "before")
    s.ok("duplicate-resolve", {"purchase": copy["id"], "keep": False})
    st = statement(s, ana)
    eq([st["total"], len(st["items"]), st["gifts"]["count"], st["gifts"]["total"]], ["18.81", 4, 1, "4.00"], "after removing the duplicate")
    s.ok("undo", {"purchase": c["id"]})
    st = statement(s, ana)
    eq([st["total"], [i["description"] for i in st["items"]], st["gifts"]["count"], st["gifts"]["total"]], ["14.81", ["Oat milk", "Dinner", "Bread"], 0, "0.00"], "after undoing a purchase")
    s.ok("redo", {"purchase": c["id"]})
    eq(statement(s, ana)["total"], "18.81", "after redo")


@check("T10-08", "statement refuses a badly written month and an unknown person; an empty month prints zero")
def _(s):
    ana = s.person("Ana")
    s.purchase([("Tea", "4.00", {"person": ana})])
    for month in ("2026-3", "March 2026", "2026-13", "2026-03-14", 202603):
        s.err("statement", {"person": ana, "month": month, "currency": "USD"}, "invalid_input")
    s.err("statement", {"person": ana, "currency": "USD"}, "invalid_input")
    s.err("statement", {"person": ana, "month": "2026-03"}, "invalid_input")
    s.err("statement", {"person": "no-such-person", "month": "2026-03", "currency": "USD"}, "not_found")
    st = statement(s, ana, "2025-12")
    eq([st["total"], st["items"], st["gifts"]["count"], st["gifts"]["total"]], ["0.00", [], 0, "0.00"], "an empty month")


@check("T10-09", "statement and notes follow the decimals of the currency")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    y = s.purchase([("Dinner", "100"), ("Fan", "2500", {"person": ben})], currency="JPY", merchant="Izakaya")
    s.ok("line-split", {"line": y["lines"][0]["id"], "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}, {"person": ana, "value": 1}][:2]})
    s.ok("gift-mark", {"line": y["lines"][1]["id"], "to": ana})
    eq(s.ok("line-note", {"line": y["lines"][1]["id"], "note": "summer"})["amount"], "2500", "line-note prints a yen line")
    st = statement(s, ana, "2026-03", "JPY")
    eq([st["total"], [(i["description"], i["amount"]) for i in st["items"]], st["gifts"]["total"]], ["50", [("Dinner", "50")], "2500"], "statement in JPY")
    eq([(i["amount"], i["note"]) for i in statement(s, ben, "2026-03", "JPY")["items"]], [("50", None), ("2500", "summer")], "Ben's statement in JPY")
    st = statement(s, ana, "2026-03", "KWD")
    eq([st["total"], st["gifts"]["total"]], ["0.000", "0.000"], "an empty statement in KWD")
    st = statement(s, ana, "2026-01", "JPY")
    eq([st["total"], st["gifts"]["total"]], ["0", "0"], "an empty statement in JPY")
