"""T6: gifts by year. (No undo, backup or second reader here: T6 is built beside T7 and T8.)"""
from .lib import check, eq, shares


def gift(line):
    g = line["gift"]
    return None if g is None else (g["to"], g["occasion"])


def people(year):
    return [(p["id"], p["total"], p["count"]) for p in year["people"]]


@check("T6-01", "gift-mark marks a line as a gift to a person, apart from who the line is for")
def _(s):
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Birthdays")
    p = s.purchase([("Scarf", "30.00", {"project": kit}), ("Bread", "3.50")])
    eq([gift(l) for l in p["lines"]], [None, None], "gift on new lines")
    line = p["lines"][0]["id"]
    out = s.ok("gift-mark", {"line": line, "to": ana, "occasion": "birthday"})
    eq([out["id"], gift(out), shares(out)], [line, (ana, "birthday"), [("project", kit, "30.00")]], "gift-mark prints the line")
    eq(gift(s.line(p["id"])), (ana, "birthday"), "gift in purchase-get")
    eq(s.totals(), {"total": "33.50", "unassigned": "3.50", ana: "0.00", ben: "0.00", kit: "30.00"}, "totals do not change")
    eq(gift(s.ok("gift-mark", {"line": p["lines"][1]["id"], "to": ben})), (ben, None), "occasion left out")


@check("T6-02", "marking again replaces the mark; gift-unmark takes it away")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    p = s.purchase([("Scarf", "30.00"), ("Bread", "3.50")])
    line = p["lines"][0]["id"]
    s.ok("gift-mark", {"line": line, "to": ana, "occasion": "birthday"})
    eq(gift(s.ok("gift-mark", {"line": line, "to": ben, "occasion": "thanks"})), (ben, "thanks"), "marked again")
    y = s.ok("gift-year", {"year": 2026, "currency": "USD"})
    eq(people(y), [(ben, "30.00", 1)], "one gift after marking twice")
    eq(gift(s.ok("gift-unmark", {"line": line})), None, "gift-unmark prints the line")
    eq(gift(s.line(p["id"])), None, "gift in purchase-get after unmark")
    eq(s.ok("gift-year", {"year": 2026, "currency": "USD"})["people"], [], "no gifts after unmark")
    eq(gift(s.ok("gift-mark", {"line": line, "to": ana})), (ana, None), "marked once more")


@check("T6-03", "gift-mark and gift-unmark refuse unknown ids and a line that is not a gift")
def _(s):
    ana = s.person("Ana")
    p = s.purchase([("Scarf", "30.00"), ("Bread", "3.50")])
    line = p["lines"][0]["id"]
    s.err("gift-unmark", {"line": line}, "conflict")
    s.err("gift-mark", {"line": "no-such-line", "to": ana}, "not_found")
    s.err("gift-mark", {"line": line, "to": "no-such-person"}, "not_found")
    s.err("gift-mark", {"line": line}, "invalid_input")
    s.err("gift-unmark", {"line": "no-such-line"}, "not_found")
    eq(gift(s.line(p["id"])), None, "no gift after refused marks")
    s.ok("gift-mark", {"line": line, "to": ana})
    s.ok("gift-unmark", {"line": line})
    s.err("gift-unmark", {"line": line}, "conflict")


def year_world(s):
    ana, ben, cy = s.person("Ana"), s.person("Ben"), s.person("Cy")
    a = s.purchase([("Book", "19.00"), ("Scarf", "30.00"), ("Bread", "3.50")], date="2026-11-30")
    b = s.purchase([("Mug", "15.00"), ("Card", "4.00")], date="2026-02-03", merchant="Gift Shop")
    c = s.purchase([("Pen", "12.50")], date="2025-12-24", merchant="Gift Shop")
    d = s.purchase([("Tea set", "40.00")], date="2026-05-05", currency="EUR", merchant="Gift Shop")
    s.ok("gift-mark", {"line": a["lines"][0]["id"], "to": ana})
    s.ok("gift-mark", {"line": a["lines"][1]["id"], "to": ben, "occasion": "birthday"})
    s.ok("gift-mark", {"line": b["lines"][0]["id"], "to": ana, "occasion": "thanks"})
    s.ok("gift-mark", {"line": b["lines"][1]["id"], "to": cy})
    s.ok("gift-mark", {"line": c["lines"][0]["id"], "to": ana})
    s.ok("gift-mark", {"line": d["lines"][0]["id"], "to": ben})
    return ana, ben, cy, a, b, c, d


@check("T6-04", "gift-year prints the year's gifts per person, with totals and counts")
def _(s):
    ana, ben, cy, a, b, c, d = year_world(s)
    y = s.ok("gift-year", {"year": 2026, "currency": "USD"})
    eq([y["year"], y["currency"], y["total"]], [2026, "USD", "68.00"], "year, currency, total")
    eq(sorted(people(y)), sorted([(ana, "34.00", 2), (ben, "30.00", 1), (cy, "4.00", 1)]), "people")
    first = [p for p in y["people"] if p["id"] == ana][0]
    eq(first["name"], "Ana", "name")
    eq(sorted((g["purchase"], g["line"], g["date"], g["description"], g["amount"], g["occasion"]) for g in first["gifts"]),
       sorted([(b["id"], b["lines"][0]["id"], "2026-02-03", "Mug", "15.00", "thanks"), (a["id"], a["lines"][0]["id"], "2026-11-30", "Book", "19.00", None)]), "Ana's gifts")


@check("T6-05", "gift-year order: largest total first, ties in the order added; gifts oldest first")
def _(s):
    ana, ben, cy, a, b, c, d = year_world(s)
    e = s.purchase([("Soap", "26.00"), ("Candle", "4.00"), ("Ribbon", "1.00")], date="2026-02-03", merchant="Market Hall")
    s.ok("gift-mark", {"line": e["lines"][0]["id"], "to": cy})
    s.ok("gift-mark", {"line": e["lines"][2]["id"], "to": ana})
    s.ok("gift-mark", {"line": e["lines"][1]["id"], "to": ana})
    y = s.ok("gift-year", {"year": 2026, "currency": "USD"})
    eq(people(y), [(ana, "39.00", 4), (ben, "30.00", 1), (cy, "30.00", 2)], "people in order")
    eq([g["description"] for g in y["people"][0]["gifts"]], ["Mug", "Candle", "Ribbon", "Book"], "Ana's gifts: oldest first, same date in the order the lines were added")


@check("T6-06", "gift-year keeps to the year and the currency; an empty year prints zero")
def _(s):
    ana, ben, cy, a, b, c, d = year_world(s)
    eq(people(s.ok("gift-year", {"year": 2025, "currency": "USD"})), [(ana, "12.50", 1)], "2025 in USD")
    eq(people(s.ok("gift-year", {"year": 2026, "currency": "EUR"})), [(ben, "40.00", 1)], "2026 in EUR")
    y = s.ok("gift-year", {"year": 2024, "currency": "USD"})
    eq([y["year"], y["total"], y["people"]], [2024, "0.00", []], "a year with no gifts")
    for bad in ({"year": 1899, "currency": "USD"}, {"year": 3000, "currency": "USD"}, {"year": "2026", "currency": "USD"},
                {"year": 2026.5, "currency": "USD"}, {"currency": "USD"}, {"year": 2026}):
        s.err("gift-year", bad, "invalid_input")


@check("T6-07", "a gift's amount is its line amount less what was returned on the line")
def _(s):
    ana, ben, cy, a, b, c, d = year_world(s)
    s.ok("return-add", {"line": a["lines"][0]["id"], "amount": "4.00", "date": "2026-12-02"})
    s.ok("return-add", {"line": a["lines"][1]["id"], "amount": "30.00", "date": "2027-01-05"})
    y = s.ok("gift-year", {"year": 2026, "currency": "USD"})
    eq([y["total"], people(y)], ["34.00", [(ana, "30.00", 2), (cy, "4.00", 1), (ben, "0.00", 1)]], "totals after returns")
    eq([g["amount"] for g in y["people"][0]["gifts"]], ["15.00", "15.00"], "Ana's gift amounts")


@check("T6-08", "gifts on a purchase removed as a duplicate are not counted")
def _(s):
    ana, ben, cy, a, b, c, d = year_world(s)
    copy = s.purchase([("Book", "19.00"), ("Scarf", "30.00"), ("Bread", "3.50")], date="2026-11-30")
    s.ok("gift-mark", {"line": copy["lines"][0]["id"], "to": cy})
    eq(s.ok("gift-year", {"year": 2026, "currency": "USD"})["total"], "87.00", "before removing")
    s.ok("duplicate-resolve", {"purchase": copy["id"], "keep": False})
    y = s.ok("gift-year", {"year": 2026, "currency": "USD"})
    eq([y["total"], people(y)], ["68.00", [(ana, "34.00", 2), (ben, "30.00", 1), (cy, "4.00", 1)]], "after removing")
    eq([(x["year"], x["total"], x["count"]) for x in s.ok("gift-person", {"person": cy, "currency": "USD"})], [(2026, "4.00", 1)], "gift-person after removing")


@check("T6-09", "gift-person prints one entry per year, earliest first")
def _(s):
    ana, ben, cy, a, b, c, d = year_world(s)
    eq([(x["year"], x["total"], x["count"]) for x in s.ok("gift-person", {"person": ana, "currency": "USD"})], [(2025, "12.50", 1), (2026, "34.00", 2)], "Ana in USD")
    eq([(x["year"], x["total"], x["count"]) for x in s.ok("gift-person", {"person": ben, "currency": "EUR"})], [(2026, "40.00", 1)], "Ben in EUR")
    eq(s.ok("gift-person", {"person": cy, "currency": "EUR"}), [], "nothing given")
    s.err("gift-person", {"person": "no-such-person", "currency": "USD"}, "not_found")
    s.err("gift-person", {"currency": "USD"}, "invalid_input")
