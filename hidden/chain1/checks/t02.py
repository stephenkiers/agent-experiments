"""T2: splitting a line by share, percent, quantity or amount, exact to the cent."""
from .lib import check, eq, shares, amounts


def setup(s, amount="10.00", quantity=1):
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    p = s.purchase([("Dinner", amount, None, quantity), ("Bread", "3.50")])
    return ana, ben, kit, p, p["lines"][0]["id"]


@check("T2-01", "split by share: 10.00 by 1,1,1 gives 3.34, 3.33, 3.33, in the order of the parts")
def _(s):
    ana, ben, kit, p, line = setup(s)
    out = s.ok("line-split", {"line": line, "by": "share", "parts": [{"project": kit, "value": 1}, {"person": ben, "value": 1}, {"person": ana, "value": 1}]})
    eq([out["id"], out["amount"]], [line, "10.00"], "line-split prints the line")
    eq(shares(out), [("project", kit, "3.34"), ("person", ben, "3.33"), ("person", ana, "3.33")], "shares")
    eq(shares(s.line(p["id"])), shares(out), "shares in purchase-get")


@check("T2-02", "split by share: uneven values, and one cent between two")
def _(s):
    ana, ben, kit, p, line = setup(s)
    eq(amounts(s.ok("line-split", {"line": line, "by": "share", "parts": [{"person": ana, "value": 2}, {"project": kit, "value": 1}]})), ["6.67", "3.33"], "10.00 by 2,1")
    eq(amounts(s.ok("line-split", {"line": line, "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 6}]})), ["1.43", "8.57"], "10.00 by 1,6")
    q = s.purchase([("Sweet", "0.01")])
    eq(amounts(s.ok("line-split", {"line": q["lines"][0]["id"], "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}]})), ["0.01", "0.00"], "0.01 by 1,1")
    eq(amounts(s.ok("line-split", {"line": line, "by": "share", "parts": [{"person": ben, "value": 5}]})), ["10.00"], "one part")


@check("T2-03", "split by percent: values add up to 100; cents left over go to the first parts")
def _(s):
    ana, ben, kit, p, line = setup(s, "0.05")
    eq(amounts(s.ok("line-split", {"line": line, "by": "percent", "parts": [{"person": ana, "value": 50}, {"person": ben, "value": 50}]})), ["0.03", "0.02"], "0.05 at 50/50")
    q = s.purchase([("Sofa", "99.99")])["lines"][0]["id"]
    eq(amounts(s.ok("line-split", {"line": q, "by": "percent", "parts": [{"person": ana, "value": 33}, {"person": ben, "value": 33}, {"project": kit, "value": 34}]})),
       ["33.00", "33.00", "33.99"], "99.99 at 33/33/34")
    for values in ((50, 49), (60, 50), (100, 0)):
        s.err("line-split", {"line": q, "by": "percent", "parts": [{"person": ana, "value": values[0]}, {"person": ben, "value": values[1]}]}, "invalid_input")
    eq(amounts(s.line(s.ids()[1])), ["33.00", "33.00", "33.99"], "the line stays as it was after a refused split")


@check("T2-04", "split by quantity: values add up to the line's quantity")
def _(s):
    ana, ben, kit, p, line = setup(s, "10.00", 3)
    eq(amounts(s.ok("line-split", {"line": line, "by": "quantity", "parts": [{"person": ana, "value": 2}, {"person": ben, "value": 1}]})), ["6.67", "3.33"], "10.00 for 3, by 2,1")
    eq(amounts(s.ok("line-split", {"line": line, "by": "quantity", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}, {"project": kit, "value": 1}]})),
       ["3.34", "3.33", "3.33"], "10.00 for 3, by 1,1,1")
    s.err("line-split", {"line": line, "by": "quantity", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}]}, "invalid_input")
    s.err("line-split", {"line": line, "by": "quantity", "parts": [{"person": ana, "value": 2}, {"person": ben, "value": 2}]}, "invalid_input")
    eq(amounts(s.line(p["id"])), ["3.34", "3.33", "3.33"], "the line stays as it was after a refused split")


@check("T2-05", "split by amount: the amounts given, adding up to exactly the line amount")
def _(s):
    ana, ben, kit, p, line = setup(s)
    out = s.ok("line-split", {"line": line, "by": "amount", "parts": [{"person": ana, "value": "4.25"}, {"project": kit, "value": "5.75"}]})
    eq(shares(out), [("person", ana, "4.25"), ("project", kit, "5.75")], "shares")
    for a, b in (("4.25", "5.74"), ("4.25", "5.76"), ("4.2", "5.8"), (4.25, 5.75)):
        s.err("line-split", {"line": line, "by": "amount", "parts": [{"person": ana, "value": a}, {"person": ben, "value": b}]}, "invalid_input")
    eq(shares(s.line(p["id"])), [("person", ana, "4.25"), ("project", kit, "5.75")], "the line stays as it was after a refused split")


@check("T2-06", "a split that breaks a rule is refused: named twice, no parts, bad values, unknown ids")
def _(s):
    ana, ben, kit, p, line = setup(s)
    s.ok("line-assign", {"line": line, "person": ben})

    def bad(body, code="invalid_input"):
        s.err("line-split", {"line": line, **body}, code)
    bad({"by": "share", "parts": [{"person": ana, "value": 1}, {"person": ana, "value": 1}]})
    bad({"by": "share", "parts": []})
    bad({"by": "share", "parts": [{"person": ana, "value": 0}, {"person": ben, "value": 1}]})
    bad({"by": "share", "parts": [{"person": ana, "value": 1.5}, {"person": ben, "value": 1}]})
    bad({"by": "share", "parts": [{"value": 1}]})
    bad({"by": "thirds", "parts": [{"person": ana, "value": 1}]})
    bad({"parts": [{"person": ana, "value": 1}]})
    bad({"by": "share", "parts": [{"person": "no-such-person", "value": 1}]}, "not_found")
    bad({"by": "share", "parts": [{"project": "no-such-project", "value": 1}]}, "not_found")
    s.err("line-split", {"line": "no-such-line", "by": "share", "parts": [{"person": ana, "value": 1}]}, "not_found")
    eq(shares(s.line(p["id"])), [("person", ben, "10.00")], "the line stays as it was")


@check("T2-07", "a split takes the place of an assignment, and line-assign takes the place of a split")
def _(s):
    ana, ben, kit, p, line = setup(s)
    s.ok("line-assign", {"line": line, "project": kit})
    s.ok("line-split", {"line": line, "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}]})
    eq(shares(s.line(p["id"])), [("person", ana, "5.00"), ("person", ben, "5.00")], "split after assignment")
    s.ok("line-split", {"line": line, "by": "share", "parts": [{"person": ben, "value": 3}, {"project": kit, "value": 1}]})
    eq(shares(s.line(p["id"])), [("person", ben, "7.50"), ("project", kit, "2.50")], "a second split")
    eq(shares(s.ok("line-assign", {"line": line, "person": ana})), [("person", ana, "10.00")], "line-assign after a split")
    eq(shares(s.ok("purchase-list")[0]["lines"][0]), [("person", ana, "10.00")], "purchase-list after line-assign")
    s.ok("line-split", {"line": line, "by": "share", "parts": [{"person": ben, "value": 1}, {"project": kit, "value": 1}]})
    eq(shares(s.ok("line-assign", {"line": line})), [], "un-assigning a split line")


@check("T2-08", "totals count each share of a split line")
def _(s):
    ana, ben, kit, p, line = setup(s)
    s.ok("line-split", {"line": line, "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}, {"project": kit, "value": 1}]})
    q = s.purchase([("Taxi", "20.00", {"person": ben})])
    s.ok("line-split", {"line": q["lines"][0]["id"], "by": "percent", "parts": [{"person": ana, "value": 25}, {"person": ben, "value": 75}]})
    eq(s.totals(), {"total": "33.50", "unassigned": "3.50", ana: "8.34", ben: "18.33", kit: "3.33"}, "totals")
