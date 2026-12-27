"""T4: purchase-search and purchase-count. (No splits, returns or duplicates here: T4 is built beside T2 and T3.)"""
from .lib import check, eq


def world(s):
    """Five purchases with different merchants, dates, totals and owners. Returns ids by short name."""
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    w = {"ana": ana, "ben": ben, "kit": kit}
    w["market"] = s.purchase([("Oat Milk", "7.98", {"person": ana}), ("Bread", "3.50")], merchant="Corner Market", date="2026-03-14")["id"]
    w["paint"] = s.purchase([("Paint 50% off", "24.00", {"project": kit})], merchant="Hardware", date="2026-03-01")["id"]
    w["cafe"] = s.purchase([("Flat_white", "9.00", {"person": ben})], merchant="Milk Bar", date="2026-03-31", currency="EUR")["id"]
    w["sofa"] = s.purchase([("Sofa", "100.00", {"person": ana}), ("Delivery", "20.00", {"person": ben})], merchant="Big Store", date="2026-04-02")["id"]
    w["stamp"] = s.purchase([("Stamps", "3.00")], merchant="Post", date="2026-02-10", currency="EUR")["id"]
    w["order"] = [w["stamp"], w["paint"], w["market"], w["cafe"], w["sofa"]]
    return w


def found(s, w, arg):
    names = {w[k]: k for k in ("market", "paint", "cafe", "sofa", "stamp")}
    return [names.get(i, i) for i in s.ids("purchase-search", arg)]


@check("T4-01", "purchase-search with no filter prints every purchase, as purchase-list does")
def _(s):
    w = world(s)
    out = s.ok("purchase-search", {})
    eq([p["id"] for p in out], w["order"], "search with no filter")
    eq([p["id"] for p in s.ok("purchase-search")], w["order"], "search with no argument")
    listed = s.ok("purchase-list")
    eq([(p["total"], [l["amount"] for l in p["lines"]]) for p in out], [(p["total"], [l["amount"] for l in p["lines"]]) for p in listed], "same shape as purchase-list")


@check("T4-02", "text finds the merchant or a line description, whatever the capitals")
def _(s):
    w = world(s)
    eq(found(s, w, {"text": "milk"}), ["market", "cafe"], "text milk")
    eq(found(s, w, {"text": "MARKET"}), ["market"], "text MARKET")
    eq(found(s, w, {"text": "delivery"}), ["sofa"], "text in a second line")
    eq(found(s, w, {"text": "zebra"}), [], "text that is nowhere")


@check("T4-03", "text is plain characters: % and _ stand for themselves; empty text is refused")
def _(s):
    w = world(s)
    eq(found(s, w, {"text": "50%"}), ["paint"], "text 50%")
    eq(found(s, w, {"text": "%"}), ["paint"], "text %")
    eq(found(s, w, {"text": "t_w"}), ["cafe"], "text t_w")
    eq(found(s, w, {"text": "_"}), ["cafe"], "text _")
    s.err("purchase-search", {"text": ""}, "invalid_input")
    s.err("purchase-count", {"text": ""}, "invalid_input")


@check("T4-04", "from and to keep the purchases dated in that range, ends included")
def _(s):
    w = world(s)
    eq(found(s, w, {"from": "2026-03-14"}), ["market", "cafe", "sofa"], "from")
    eq(found(s, w, {"to": "2026-03-01"}), ["stamp", "paint"], "to")
    eq(found(s, w, {"from": "2026-03-01", "to": "2026-03-31"}), ["paint", "market", "cafe"], "from and to")
    eq(found(s, w, {"from": "2026-03-02", "to": "2026-03-13"}), [], "an empty range")
    s.err("purchase-search", {"from": "March"}, "invalid_input")
    s.err("purchase-search", {"to": "2026-3-1"}, "invalid_input")


@check("T4-05", "person and project find purchases with a share for them")
def _(s):
    w = world(s)
    eq(found(s, w, {"person": w["ana"]}), ["market", "sofa"], "person Ana")
    eq(found(s, w, {"person": w["ben"]}), ["cafe", "sofa"], "person Ben")
    eq(found(s, w, {"project": w["kit"]}), ["paint"], "project Kitchen")
    eq(found(s, w, {"person": w["ana"], "project": w["kit"]}), [], "person and project together")
    s.err("purchase-search", {"person": "no-such-person"}, "not_found")
    s.err("purchase-search", {"project": "no-such-project"}, "not_found")
    s.err("purchase-search", {"person": w["kit"]}, "not_found")


@check("T4-06", "unassigned true finds purchases with a line for nobody; false finds the rest")
def _(s):
    w = world(s)
    eq(found(s, w, {"unassigned": True}), ["stamp", "market"], "unassigned true")
    eq(found(s, w, {"unassigned": False}), ["paint", "cafe", "sofa"], "unassigned false")
    s.ok("line-assign", {"line": s.line(w["stamp"])["id"], "person": w["ben"]})
    eq(found(s, w, {"unassigned": True}), ["market"], "unassigned true after assigning")
    s.err("purchase-search", {"unassigned": "yes"}, "invalid_input")


@check("T4-07", "min_total, max_total and currency; totals are compared as amounts")
def _(s):
    w = world(s)
    eq(found(s, w, {"min_total": "9.00"}), ["paint", "market", "cafe", "sofa"], "min_total 9.00")
    eq(found(s, w, {"max_total": "9.00"}), ["stamp", "cafe"], "max_total 9.00")
    eq(found(s, w, {"min_total": "11.48", "max_total": "24.00"}), ["paint", "market"], "min and max, ends included")
    eq(found(s, w, {"min_total": "100.00"}), ["sofa"], "min_total 100.00")
    eq(found(s, w, {"currency": "EUR"}), ["stamp", "cafe"], "currency EUR")
    eq(found(s, w, {"currency": "EUR", "min_total": "5.00"}), ["cafe"], "currency and min_total")
    s.err("purchase-search", {"min_total": "5.5"}, "invalid_input")
    s.err("purchase-search", {"max_total": 9}, "invalid_input")
    s.err("purchase-search", {"currency": "eur"}, "invalid_input")


@check("T4-08", "offset and limit cut the result down after the filters")
def _(s):
    w = world(s)
    eq(found(s, w, {"offset": 1, "limit": 2}), ["paint", "market"], "offset 1, limit 2")
    eq(found(s, w, {"limit": 1}), ["stamp"], "limit 1")
    eq(found(s, w, {"offset": 3}), ["cafe", "sofa"], "offset 3")
    eq(found(s, w, {"offset": 9}), [], "offset past the end")
    eq(found(s, w, {"offset": 0, "limit": 50}), ["stamp", "paint", "market", "cafe", "sofa"], "limit above the count")
    eq(found(s, w, {"currency": "USD", "offset": 1, "limit": 1}), ["market"], "filter first, then cut")
    for bad in ({"limit": 0}, {"offset": -1}, {"limit": "2"}, {"offset": 1.5}):
        s.err("purchase-search", bad, "invalid_input")


@check("T4-09", "purchase-count prints the count and the sum of the totals per currency, A to Z")
def _(s):
    w = world(s)
    out = s.ok("purchase-count", {})
    eq([out["count"], [(t["currency"], t["total"]) for t in out["totals"]]], [5, [("EUR", "12.00"), ("USD", "155.48")]], "count of everything")
    out = s.ok("purchase-count", {"from": "2026-03-01", "to": "2026-03-31", "text": "a"})
    eq([out["count"], [(t["currency"], t["total"]) for t in out["totals"]]], [3, [("EUR", "9.00"), ("USD", "35.48")]], "count with filters")
    out = s.ok("purchase-count", {"person": w["ana"]})
    eq([out["count"], [(t["currency"], t["total"]) for t in out["totals"]]], [2, [("USD", "131.48")]], "count for a person is the purchases' totals")
    out = s.ok("purchase-count", {"text": "zebra"})
    eq([out["count"], out["totals"]], [0, []], "count of nothing")
    s.err("purchase-count", {"person": "no-such-person"}, "not_found")
    s.err("purchase-count", {"min_total": "5.5"}, "invalid_input")
