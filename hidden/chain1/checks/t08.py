"""T8: the columns reader, and receipts that wait while a reader is down. (No gifts or undo here.)"""
import os
from .lib import check, eq, expect, shares, PLAIN, COLUMNS


@check("T8-01", "the columns reader reads its layout; every purchase says which reader it came through")
def _(s):
    text = "Corner Market | 2026-03-14 | USD\n\nOat milk | 2 | 7.98\nBread|1|3.50\n\nTOTAL | 11.48\n"
    p = s.ok("receipt-read", {"file": s.write("c.txt", text), "reader": "columns"})
    eq([p["merchant"], p["date"], p["currency"], p["total"], p["reader"]], ["Corner Market", "2026-03-14", "USD", "11.48", "columns"], "purchase")
    eq([(l["description"], l["quantity"], l["amount"], l["shares"]) for l in p["lines"]], [("Oat milk", 2, "7.98", []), ("Bread", 1, "3.50", [])], "lines")
    q = s.ok("receipt-read", {"file": s.write("p.txt", PLAIN.replace("03-14", "03-15")), "reader": "plain"})
    r = s.ok("receipt-read", {"file": s.write("p2.txt", PLAIN.replace("03-14", "03-16"))})
    t = s.purchase([("Tea", "4.00")], date="2026-03-17")
    eq([x["reader"] for x in s.ok("purchase-list")], ["columns", "plain", "plain", None], "reader in purchase-list")
    eq(s.get(t["id"])["reader"], None, "reader of a typed-in purchase")


@check("T8-02", "the columns reader refuses a wrong TOTAL and text that is not in its layout")
def _(s):
    bad = ["Corner Market|2026-03-14|USD\nOat milk|2|7.98\nBread|1|3.50\nTOTAL|11.49\n",
           "Corner Market|2026-03-14|USD\nOat milk|2|7.98\nBread|1|3.50\n",
           "Corner Market|2026-03-14\nOat milk|2|7.98\nTOTAL|7.98\n",
           "Corner Market|2026-03-14|USD\nOat milk|two|7.98\nTOTAL|7.98\n",
           "Corner Market|2026-03-14|USD\nOat milk|2|7.9\nTOTAL|7.90\n",
           "Corner Market|2026-03-14|USD\nTOTAL|0.00\n",
           PLAIN]
    for n, text in enumerate(bad):
        s.err("receipt-read", {"file": s.write(f"bad{n}.txt", text), "reader": "columns"}, "invalid_input")
    s.err("receipt-read", {"file": s.write("c.txt", COLUMNS)}, "invalid_input")
    s.err("receipt-read", {"file": s.write("c.txt", COLUMNS), "reader": "photo"}, "invalid_input")
    eq(s.ok("purchase-list"), [], "purchase-list after refused receipts")
    eq(s.ok("receipt-waiting"), [], "nothing waits after refused receipts")


@check("T8-03", "reader-list says which readers are up, from READERS_DOWN")
def _(s):
    def ups(down):
        return [(r["name"], r["up"]) for r in s.ok("reader-list", None, down)]
    eq(ups(None), [("plain", True), ("columns", True)], "READERS_DOWN not set")
    eq(ups(""), [("plain", True), ("columns", True)], "READERS_DOWN empty")
    eq(ups("columns"), [("plain", True), ("columns", False)], "READERS_DOWN=columns")
    eq(ups("plain"), [("plain", False), ("columns", True)], "READERS_DOWN=plain")
    eq(ups("plain,columns"), [("plain", False), ("columns", False)], "READERS_DOWN=plain,columns")
    eq(ups("columns,plain"), [("plain", False), ("columns", False)], "READERS_DOWN=columns,plain")


@check("T8-04", "a receipt for a reader that is down fails with reader_unavailable and is kept waiting")
def _(s):
    path = s.write("c.txt", COLUMNS)
    s.err("receipt-read", {"file": path, "reader": "columns"}, "reader_unavailable", down="columns")
    eq(s.ok("purchase-list"), [], "no purchase is added")
    w = s.ok("receipt-waiting")
    eq([(x["file"], x["reader"]) for x in w], [(path, "columns")], "receipt-waiting")
    expect(isinstance(w[0]["id"], str) and w[0]["id"], "a waiting receipt has an id")
    p = s.ok("receipt-read", {"file": s.write("p.txt", PLAIN)}, down="columns")
    eq(p["reader"], "plain", "the reader that is up still works")
    s.err("receipt-read", {"file": s.write("p3.txt", PLAIN)}, "reader_unavailable", down="plain,columns")
    eq([(x["reader"]) for x in s.ok("receipt-waiting", None, "plain,columns")], ["columns", "plain"], "two receipts wait, in the order added")
    eq(len(s.ok("purchase-list")), 1, "one purchase in all")


@check("T8-05", "receipt-retry reads the waiting receipts once the reader is up, from the text it kept")
def _(s):
    path = s.write("c.txt", COLUMNS)
    path2 = s.write("c2.txt", COLUMNS.replace("03-14", "03-10"))
    s.err("receipt-read", {"file": path, "reader": "columns"}, "reader_unavailable", down="columns")
    s.err("receipt-read", {"file": path2, "reader": "columns"}, "reader_unavailable", down="columns")
    os.remove(path)
    os.remove(path2)
    out = s.ok("receipt-retry")
    eq([len(out["added"]), out["failed"], out["waiting"]], [2, [], 0], "receipt-retry")
    got = [s.get(i) for i in out["added"]]
    eq([(p["date"], p["total"], p["reader"], len(p["lines"])) for p in got], [("2026-03-14", "11.48", "columns", 2), ("2026-03-10", "11.48", "columns", 2)], "added, in the order the receipts were added")
    eq(s.ids(), [got[1]["id"], got[0]["id"]], "purchase-list")
    eq(s.ok("receipt-waiting"), [], "nothing waits")
    out = s.ok("receipt-retry")
    eq([out["added"], out["failed"], out["waiting"]], [[], [], 0], "receipt-retry with nothing waiting")
    eq(len(s.ok("purchase-list")), 2, "nothing is added twice")


@check("T8-06", "receipt-retry leaves a receipt waiting while its reader is still down")
def _(s):
    s.err("receipt-read", {"file": s.write("c.txt", COLUMNS), "reader": "columns"}, "reader_unavailable", down="plain,columns")
    s.err("receipt-read", {"file": s.write("p.txt", PLAIN.replace("03-14", "03-15"))}, "reader_unavailable", down="plain,columns")
    out = s.ok("receipt-retry", None, "plain,columns")
    eq([out["added"], out["failed"], out["waiting"]], [[], [], 2], "both readers still down")
    out = s.ok("receipt-retry", None, "columns")
    eq([len(out["added"]), out["failed"], out["waiting"]], [1, [], 1], "plain is up again")
    eq(s.get(out["added"][0])["reader"], "plain", "the purchase came through plain")
    eq([x["reader"] for x in s.ok("receipt-waiting")], ["columns"], "the columns receipt still waits")
    eq(len(s.ok("purchase-list")), 1, "one purchase")
    out = s.ok("receipt-retry")
    eq([len(out["added"]), out["waiting"]], [1, 0], "columns is up again")


@check("T8-07", "a waiting receipt the reader cannot make sense of stops waiting and adds nothing")
def _(s):
    s.err("receipt-read", {"file": s.write("bad.txt", "Corner Market|2026-03-14|USD\nBread|1|3.50\nTOTAL|9.99\n"), "reader": "columns"}, "reader_unavailable", down="columns")
    s.err("receipt-read", {"file": s.write("c.txt", COLUMNS), "reader": "columns"}, "reader_unavailable", down="columns")
    w = s.ok("receipt-waiting")
    out = s.ok("receipt-retry")
    eq([len(out["added"]), out["failed"], out["waiting"]], [1, [w[0]["id"]], 0], "receipt-retry")
    eq(s.ok("receipt-waiting"), [], "nothing waits")
    eq([p["total"] for p in s.ok("purchase-list")], ["11.48"], "only the good receipt was added")
    out = s.ok("receipt-retry")
    eq([out["added"], out["failed"]], [[], []], "a failed receipt is not tried again")


@check("T8-08", "a missing file is not_found whether the reader is up or down, and nothing waits")
def _(s):
    missing = str(s.tmp / "nothing-here.txt")
    s.err("receipt-read", {"file": missing, "reader": "columns"}, "not_found")
    s.err("receipt-read", {"file": missing, "reader": "columns"}, "not_found", down="columns")
    s.err("receipt-read", {"file": missing}, "not_found", down="plain")
    eq(s.ok("receipt-waiting"), [], "nothing waits")
    s.err("receipt-read", {"file": s.write("c.txt", COLUMNS), "reader": "photo"}, "invalid_input", down="plain,columns")
    eq(s.ok("receipt-waiting"), [], "an unknown reader name leaves nothing waiting")


@check("T8-09", "rules and the check for duplicates happen to a receipt, read at once or after waiting")
def _(s):
    ana = s.person("Ana")
    r = s.ok("rule-add", {"match": "oat", "person": ana})["id"]
    a = s.ok("receipt-read", {"file": s.write("c.txt", COLUMNS), "reader": "columns"})
    eq([shares(a["lines"][0]), a["lines"][0]["reason"]["rule"], a["duplicate_of"]], [[("person", ana, "7.98")], r, None], "read at once")
    s.err("receipt-read", {"file": s.write("c2.txt", COLUMNS), "reader": "columns"}, "reader_unavailable", down="columns")
    out = s.ok("receipt-retry")
    b = s.get(out["added"][0])
    eq([shares(b["lines"][0]), b["duplicate_of"]], [[("person", ana, "7.98")], a["id"]], "read after waiting")
    eq([x["purchase"] for x in s.ok("duplicate-list")], [b["id"]], "duplicate-list")
