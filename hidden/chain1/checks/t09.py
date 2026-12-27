"""T9: every currency has its own number of decimals."""
from .lib import check, eq, shares, amounts


@check("T9-01", "currency-info prints the decimals of a currency")
def _(s):
    for code, n in (("JPY", 0), ("KRW", 0), ("KWD", 3), ("BHD", 3), ("USD", 2), ("EUR", 2), ("XYZ", 2)):
        eq(s.ok("currency-info", {"currency": code}), {"currency": code, "decimals": n}, f"currency-info {code}")
    for bad in ("jpy", "JP", "YENS", "J1Y", 392):
        s.err("currency-info", {"currency": bad}, "invalid_input")
    s.err("currency-info", {}, "invalid_input")


@check("T9-02", "a purchase in yen: amounts without decimals, in and out")
def _(s):
    ana = s.person("Ana")
    p = s.purchase([("Ramen", "1200", {"person": ana}), ("Tea", "350")], currency="JPY")
    eq([p["total"], [l["amount"] for l in p["lines"]], shares(p["lines"][0])], ["1550", ["1200", "350"], [("person", ana, "1200")]], "purchase in JPY")
    eq(s.totals("JPY"), {"total": "1550", "unassigned": "350", ana: "1200"}, "totals in JPY")
    eq(s.totals("KRW"), {"total": "0", "unassigned": "0", ana: "0"}, "zero in KRW")
    for bad in ("1200.00", "1200.0", "1200."):
        s.err("purchase-add", {"merchant": "Shop", "date": "2026-03-14", "currency": "JPY", "lines": [{"description": "x", "amount": bad}]}, "invalid_input")
    eq(len(s.ok("purchase-list")), 1, "purchases after refused amounts")


@check("T9-03", "a purchase in dinar: amounts with three decimals, in and out")
def _(s):
    ana = s.person("Ana")
    p = s.purchase([("Dates", "1.250", {"person": ana}), ("Tea", "0.375")], currency="KWD")
    eq([p["total"], [l["amount"] for l in p["lines"]], shares(p["lines"][0])], ["1.625", ["1.250", "0.375"], [("person", ana, "1.250")]], "purchase in KWD")
    eq(s.totals("KWD"), {"total": "1.625", "unassigned": "0.375", ana: "1.250"}, "totals in KWD")
    eq(s.totals("BHD"), {"total": "0.000", "unassigned": "0.000", ana: "0.000"}, "zero in BHD")
    for bad in ("1.25", "1", "1.2500"):
        s.err("purchase-add", {"merchant": "Shop", "date": "2026-03-14", "currency": "KWD", "lines": [{"description": "x", "amount": bad}]}, "invalid_input")
    eq(len(s.ok("purchase-list")), 1, "purchases after refused amounts")


@check("T9-04", "two-decimal currencies work exactly as before")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    p = s.purchase([("Dinner", "10.00")])
    eq(amounts(s.ok("line-split", {"line": p["lines"][0]["id"], "by": "share", "parts": [{"person": ana, "value": 1}, {"person": ben, "value": 1}, {"person": ana, "value": 1}][:2] + [{"project": s.project("Kitchen"), "value": 1}]})),
       ["3.34", "3.33", "3.33"], "10.00 in USD by 1,1,1")
    for bad in ("12.5", "12.500", "12"):
        s.err("purchase-add", {"merchant": "Shop", "date": "2026-03-14", "currency": "USD", "lines": [{"description": "x", "amount": bad}]}, "invalid_input")
    q = s.purchase([("Cheese", "12.50")], currency="CHF")
    eq([q["total"], q["returned"]], ["12.50", "0.00"], "a purchase in CHF")
    eq(s.ok("totals", {"currency": "USD"})["total"], "10.00", "totals in USD")


@check("T9-05", "splits hand out the smallest unit of the currency: 1 yen, 0.001 dinar")
def _(s):
    ana, ben, kit = s.person("Ana"), s.person("Ben"), s.project("Kitchen")
    three = [{"person": ana, "value": 1}, {"person": ben, "value": 1}, {"project": kit, "value": 1}]
    y = s.purchase([("Dinner", "100"), ("Taxi", "5")], currency="JPY")
    eq(amounts(s.ok("line-split", {"line": y["lines"][0]["id"], "by": "share", "parts": three})), ["34", "33", "33"], "100 yen by 1,1,1")
    eq(amounts(s.ok("line-split", {"line": y["lines"][1]["id"], "by": "percent", "parts": [{"person": ana, "value": 50}, {"person": ben, "value": 50}]})), ["3", "2"], "5 yen at 50/50")
    k = s.purchase([("Dinner", "1.000"), ("Taxi", "2.500")], currency="KWD")
    eq(amounts(s.ok("line-split", {"line": k["lines"][0]["id"], "by": "share", "parts": three})), ["0.334", "0.333", "0.333"], "1.000 dinar by 1,1,1")
    eq(amounts(s.ok("line-split", {"line": k["lines"][1]["id"], "by": "amount", "parts": [{"person": ana, "value": "1.125"}, {"person": ben, "value": "1.375"}]})), ["1.125", "1.375"], "2.500 dinar by amount")
    s.err("line-split", {"line": k["lines"][1]["id"], "by": "amount", "parts": [{"person": ana, "value": "1.12"}, {"person": ben, "value": "1.38"}]}, "invalid_input")
    eq(s.totals("JPY"), {"total": "105", "unassigned": "0", ana: "37", ben: "35", kit: "33"}, "totals in JPY")
    eq(s.totals("KWD"), {"total": "3.500", "unassigned": "0.000", ana: "1.459", ben: "1.708", kit: "0.333"}, "totals in KWD")


@check("T9-06", "returns follow the decimals of the purchase's currency")
def _(s):
    ana = s.person("Ana")
    y = s.purchase([("Kettle", "3000", {"person": ana})], currency="JPY")
    eq([y["returned"], y["lines"][0]["returned"]], ["0", "0"], "returned with no returns, in JPY")
    r = s.ok("return-add", {"line": y["lines"][0]["id"], "amount": "500", "date": "2026-03-20"})
    eq(r["amount"], "500", "return in JPY")
    s.err("return-add", {"line": y["lines"][0]["id"], "amount": "500.00", "date": "2026-03-20"}, "invalid_input")
    s.err("return-add", {"line": y["lines"][0]["id"], "amount": "2501", "date": "2026-03-20"}, "conflict")
    eq([s.get(y["id"])["returned"], s.totals("JPY")[ana]], ["500", "2500"], "returned and totals in JPY")
    k = s.purchase([("Rug", "12.000")], currency="KWD")
    eq(k["returned"], "0.000", "returned with no returns, in KWD")
    s.ok("return-add", {"line": k["lines"][0]["id"], "amount": "0.005", "date": "2026-03-20"})
    s.err("return-add", {"line": k["lines"][0]["id"], "amount": "0.50", "date": "2026-03-20"}, "invalid_input")
    eq([s.get(k["id"])["returned"], s.totals("KWD")["unassigned"]], ["0.005", "11.995"], "returned and totals in KWD")


@check("T9-07", "min_total and max_total take 0, 2 or 3 decimals and compare as numbers; counts print each currency's decimals")
def _(s):
    ids = {}
    for name, cur, amount in (("y1000", "JPY", "1000"), ("u1000", "USD", "1000.00"), ("k1000", "KWD", "1000.000"), ("u999", "USD", "999.99"), ("y1001", "JPY", "1001"), ("k2", "KWD", "2.500")):
        ids[s.purchase([("Thing", amount)], currency=cur, merchant=name)["id"]] = name
    def found(arg):
        return sorted(ids[i] for i in s.ids("purchase-search", arg))
    big = ["k1000", "u1000", "y1000", "y1001"]
    for text in ("1000", "1000.00", "1000.000"):
        eq(found({"min_total": text}), big, f"min_total {text}")
        eq(found({"max_total": text}), ["k1000", "k2", "u1000", "u999", "y1000"], f"max_total {text}")
    eq(found({"min_total": "2.500", "max_total": "999.99"}), ["k2", "u999"], "min and max with different decimals")
    eq(found({"min_total": "999.991"}), big, "min_total 999.991")
    for bad in ("5.5", "5.5000", "1,000", 1000):
        s.err("purchase-search", {"min_total": bad}, "invalid_input")
        s.err("purchase-count", {"max_total": bad}, "invalid_input")
    out = s.ok("purchase-count", {})
    eq([out["count"], [(t["currency"], t["total"]) for t in out["totals"]]], [6, [("JPY", "2001"), ("KWD", "1002.500"), ("USD", "1999.99")]], "purchase-count")


@check("T9-08", "receipts in both layouts follow the decimals of their currency")
def _(s):
    p = s.ok("receipt-read", {"file": s.write("y.txt", "merchant: Konbini\ndate: 2026-03-14\ncurrency: JPY\n2 x Onigiri = 300\n1 x Tea = 150\n")})
    eq([p["total"], [l["amount"] for l in p["lines"]]], ["450", ["300", "150"]], "plain receipt in JPY")
    q = s.ok("receipt-read", {"file": s.write("k.txt", "Souk|2026-03-14|KWD\nDates|1|1.250\nTea|2|0.375\nTOTAL|1.625\n"), "reader": "columns"})
    eq([q["total"], [l["amount"] for l in q["lines"]]], ["1.625", ["1.250", "0.375"]], "columns receipt in KWD")
    s.err("receipt-read", {"file": s.write("y2.txt", "merchant: Konbini\ndate: 2026-03-14\ncurrency: JPY\n1 x Tea = 150.00\n")}, "invalid_input")
    s.err("receipt-read", {"file": s.write("k2.txt", "Souk|2026-03-14|KWD\nDates|1|1.25\nTOTAL|1.25\n"), "reader": "columns"}, "invalid_input")
    s.err("receipt-read", {"file": s.write("k3.txt", "Souk|2026-03-14|KWD\nDates|1|1.250\nTOTAL|1.25\n"), "reader": "columns"}, "invalid_input")
    eq(len(s.ok("purchase-list")), 2, "purchases after refused receipts")


@check("T9-09", "gifts follow the decimals of the currency")
def _(s):
    ana = s.person("Ana")
    y = s.purchase([("Fan", "2500"), ("Sweets", "800")], currency="JPY")
    s.ok("gift-mark", {"line": y["lines"][0]["id"], "to": ana})
    s.ok("gift-mark", {"line": y["lines"][1]["id"], "to": ana})
    s.ok("return-add", {"line": y["lines"][1]["id"], "amount": "300", "date": "2026-03-20"})
    g = s.ok("gift-year", {"year": 2026, "currency": "JPY"})
    eq([g["total"], g["people"][0]["total"], [x["amount"] for x in g["people"][0]["gifts"]]], ["3000", "3000", ["2500", "500"]], "gift-year in JPY")
    eq(s.ok("gift-year", {"year": 2026, "currency": "KWD"})["total"], "0.000", "an empty gift-year in KWD")
    eq(s.ok("gift-year", {"year": 2025, "currency": "KRW"})["total"], "0", "an empty gift-year in KRW")
    eq([(x["year"], x["total"]) for x in s.ok("gift-person", {"person": ana, "currency": "JPY"})], [(2026, "3000")], "gift-person in JPY")


@check("T9-10", "a backup carries yen and dinar amounts through a restore")
def _(s):
    ana, ben = s.person("Ana"), s.person("Ben")
    y = s.purchase([("Dinner", "100")], currency="JPY")
    s.ok("line-split", {"line": y["lines"][0]["id"], "by": "share", "parts": [{"person": ana, "value": 2}, {"person": ben, "value": 1}]})
    k = s.purchase([("Rug", "12.000", {"person": ben})], currency="KWD")
    s.ok("return-add", {"line": k["lines"][0]["id"], "amount": "0.005", "date": "2026-03-20"})
    s.purchase([("Tea", "4.00", {"person": ana})])
    path = str(s.tmp / "all.backup")
    s.ok("backup", {"file": path})
    t = s.fresh()
    t.ok("restore", {"file": path})
    eq(t.ok("purchase-list"), s.ok("purchase-list"), "purchase-list after restore")
    eq(t.totals("JPY"), {"total": "100", "unassigned": "0", ana: "67", ben: "33"}, "totals in JPY after restore")
    eq(t.totals("KWD"), {"total": "11.995", "unassigned": "0.000", ana: "0.000", ben: "11.995"}, "totals in KWD after restore")
    eq(t.totals("USD"), {"total": "4.00", "unassigned": "0.00", ana: "4.00", ben: "0.00"}, "totals in USD after restore")
