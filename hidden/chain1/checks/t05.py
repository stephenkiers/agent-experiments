"""T5: rules, why each line was assigned, suggested rules."""
from .lib import check, eq, shares, PLAIN


def rule_of(line):
    r = line["reason"]
    return None if r is None else (r["by"], r.get("rule")) if r["by"] == "rule" else (r["by"],)


@check("T5-01", "rule-add prints the rule; rule-list is in the order added")
def _(s):
    ana, kit = s.person("Ana"), s.project("Kitchen")
    a = s.ok("rule-add", {"match": "oat milk", "person": ana})
    eq([a["match"], a.get("person")], ["oat milk", ana], "rule-add")
    b = s.ok("rule-add", {"match": "paint", "project": kit})
    eq([(r["id"], r["match"], r.get("person"), r.get("project")) for r in s.ok("rule-list")],
       [(a["id"], "oat milk", ana, None), (b["id"], "paint", None, kit)], "rule-list")
    s.err("rule-add", {"match": "  ", "person": ana}, "invalid_input")
    s.err("rule-add", {"match": "tea"}, "invalid_input")
    s.err("rule-add", {"match": "tea", "person": "no-such-person"}, "not_found")
    s.err("rule-add", {"match": "tea", "project": "no-such-project"}, "not_found")
    eq(len(s.ok("rule-list")), 2, "rule-list after refused rules")


@check("T5-02", "a rule assigns the lines of a new purchase that come with no `for`")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    r = s.ok("rule-add", {"match": "oat milk", "person": ana})["id"]
    p = s.purchase([("Organic OAT MILK 1l", "4.00"), ("Oat milk", "3.00", {"person": ben}), ("Bread", "3.50")])
    eq([shares(l) for l in p["lines"]], [[("person", ana, "4.00")], [("person", ben, "3.00")], []], "shares in what purchase-add prints")
    eq([rule_of(l) for l in s.get(p["id"])["lines"]], [("rule", r), ("hand",), None], "reasons")
    eq(s.totals(), {"total": "10.50", "unassigned": "3.50", ana: "4.00", ben: "3.00"}, "totals")


@check("T5-03", "when several rules fit, the earliest-added one assigns the line")
def _(s):
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    r1 = s.ok("rule-add", {"match": "milk", "person": ben})["id"]
    r2 = s.ok("rule-add", {"match": "oat milk", "person": ana})["id"]
    r3 = s.ok("rule-add", {"match": "oat", "project": kit})["id"]
    p = s.purchase([("Oat milk", "4.00"), ("Oat flakes", "2.00"), ("Milk", "1.00")])
    eq([shares(l) for l in p["lines"]], [[("person", ben, "4.00")], [("project", kit, "2.00")], [("person", ben, "1.00")]], "shares")
    eq([rule_of(l) for l in p["lines"]], [("rule", r1), ("rule", r3), ("rule", r1)], "reasons")


@check("T5-04", "rule-apply assigns the stored lines that are for nobody, and says how many")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    p = s.purchase([("Oat milk", "4.00"), ("Oat milk", "3.00", {"person": ben}), ("Bread", "3.50")])
    q = s.purchase([("oat milk barista", "5.00")], date="2026-03-15")
    eq(s.ok("rule-apply"), {"assigned": 0}, "rule-apply with no rules")
    r = s.ok("rule-add", {"match": "Oat Milk", "person": ana})["id"]
    eq(shares(s.line(p["id"])), [], "rule-add alone assigns nothing")
    eq(s.ok("rule-apply")["assigned"], 2, "rule-apply")
    eq([shares(l) for l in s.get(p["id"])["lines"]], [[("person", ana, "4.00")], [("person", ben, "3.00")], []], "first purchase")
    eq([rule_of(l) for l in s.get(p["id"])["lines"]], [("rule", r), ("hand",), None], "reasons")
    eq(shares(s.line(q["id"])), [("person", ana, "5.00")], "second purchase")
    eq(s.ok("rule-apply")["assigned"], 0, "rule-apply run again")


@check("T5-05", "reason: null for nobody, by hand for what a person said, and hand takes the place of a rule")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    p = s.purchase([("Tea", "4.00", {"person": ana}), ("Bread", "3.50"), ("Jam", "2.00")])
    eq([rule_of(l) for l in p["lines"]], [("hand",), None, None], "reasons in a new purchase")
    l1, l2 = p["lines"][1]["id"], p["lines"][2]["id"]
    eq(rule_of(s.ok("line-assign", {"line": l1, "person": ben})), ("hand",), "reason after line-assign")
    eq(rule_of(s.ok("line-split", {"line": l2, "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}]})), ("hand",), "reason after line-split")
    eq(rule_of(s.ok("line-assign", {"line": l1})), None, "reason after un-assigning")
    eq([rule_of(l) for l in s.get(p["id"])["lines"]], [("hand",), None, ("hand",)], "reasons stored")


@check("T5-06", "what a person says by hand replaces a rule's work; an un-assigned line can be assigned by a rule again")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    r = s.ok("rule-add", {"match": "bread", "person": ana})["id"]
    p = s.purchase([("Bread", "3.50"), ("Rye bread", "4.50")])
    l0, l1 = p["lines"][0]["id"], p["lines"][1]["id"]
    eq(rule_of(s.line(p["id"], 0)), ("rule", r), "reason after the rule")
    out = s.ok("line-assign", {"line": l0, "person": ben})
    eq([shares(out), rule_of(out)], [[("person", ben, "3.50")], ("hand",)], "by hand over a rule")
    eq(s.ok("rule-apply")["assigned"], 0, "rule-apply leaves a line that is for somebody")
    eq(shares(s.line(p["id"], 0)), [("person", ben, "3.50")], "the hand assignment stays")
    s.ok("line-assign", {"line": l1})
    eq([shares(s.line(p["id"], 1)), rule_of(s.line(p["id"], 1))], [[], None], "un-assigned")
    eq(s.ok("rule-apply")["assigned"], 1, "rule-apply after un-assigning")
    eq([shares(s.line(p["id"], 1)), rule_of(s.line(p["id"], 1))], [[("person", ana, "4.50")], ("rule", r)], "assigned by the rule again")


@check("T5-07", "rules assign the lines of a purchase read from a receipt")
def _(s):
    ana, kit = s.person("Ana"), s.project("Kitchen")
    r = s.ok("rule-add", {"match": "oat", "project": kit})["id"]
    p = s.ok("receipt-read", {"file": s.write("r.txt", PLAIN)})
    eq([shares(l) for l in p["lines"]], [[("project", kit, "7.98")], []], "shares")
    eq([rule_of(l) for l in s.get(p["id"])["lines"]], [("rule", r), None], "reasons")


@check("T5-08", "rule-suggest: three or more hand-assigned lines with one description, all for the same one")
def _(s):
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    eq(s.ok("rule-suggest"), [], "nothing to suggest")
    s.purchase([("Oat milk", "4.00", {"person": ana}), ("  oat MILK ", "4.00", {"person": ana}), ("Paint", "9.00", {"project": kit}),
                ("Tea", "2.00", {"person": ana}), ("Jam", "2.00", {"person": ana})])
    p = s.purchase([("OAT MILK", "4.00"), ("Paint", "9.00", {"project": kit}), ("Tea", "2.00", {"person": ana}), ("Jam", "2.00", {"person": ana})], date="2026-03-15")
    s.purchase([("paint", "9.00", {"project": kit}), ("Paint", "9.00", {"project": kit}), ("Tea", "2.00", {"person": ben}), ("Jam", "2.00")], date="2026-03-16")
    out = s.ok("rule-suggest")
    eq([(x["match"], x.get("person"), x.get("project"), x["count"]) for x in out], [("paint", None, kit, 4)], "two oat milk lines by hand are not enough; tea is for two people")
    s.ok("line-assign", {"line": p["lines"][0]["id"], "person": ana})
    out = s.ok("rule-suggest")
    eq([(x["match"], x.get("person"), x.get("project"), x["count"]) for x in out], [("paint", None, kit, 4), ("oat milk", ana, None, 3)], "largest count first")
    eq(s.ok("rule-list"), [], "a suggestion adds no rule")


@check("T5-09", "rule-suggest leaves out what a rule already covers and split lines; ties are A to Z")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    three = lambda d, who: [(d, "1.00", {"person": who})] * 3
    s.purchase(three("Tea", ana) + three("Jam", ben) + three("Green soap", ana))
    eq([(x["match"], x["count"]) for x in s.ok("rule-suggest")], [("green soap", 3), ("jam", 3), ("tea", 3)], "same count: A to Z")
    s.ok("rule-add", {"match": "SOAP", "person": ben})
    eq([x["match"] for x in s.ok("rule-suggest")], ["jam", "tea"], "a rule that fits the description takes the group out")
    q = s.purchase([("Rice", "3.00", {"person": ana}), ("Rice", "3.00", {"person": ana}), ("Rice", "3.00")], date="2026-03-15")
    s.ok("line-split", {"line": q["lines"][2]["id"], "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}]})
    eq([x["match"] for x in s.ok("rule-suggest")], ["jam", "tea"], "a split line does not count")
    s.ok("line-assign", {"line": q["lines"][2]["id"], "person": ana})
    eq([(x["match"], x["count"]) for x in s.ok("rule-suggest")], [("jam", 3), ("rice", 3), ("tea", 3)], "the same line, wholly by hand, counts")
