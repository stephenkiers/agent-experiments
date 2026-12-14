#!/usr/bin/env python3
"""The hidden checks for the claims service. One check per decision in DECISIONS.md.

Usage:
    python3 checks.py <build-dir> [--only F1,C3] [--reverse ID] [--jobs N]

Prints one JSON object: `results` (per id: `ok`, `why`, `seconds`), `passed`, `failed`,
`boxed`. Each check starts its own server on a fresh data folder. `--reverse ID` sets
`BENCH_REVERSE=ID` for the server; only the reference build reads it.

A check drives a build only through CONTRACT.md and the names table in DECISIONS.md.
It must pass on any build that follows its decision, whatever that build does elsewhere.
So every check sends a receipt, a fresh description, a recent spend date, a small amount
and a bank reference, unless the thing under test is one of those.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from society import (BOXED, NEG, POS, T0, TREASURER, Fail, Person, Society, at, days,  # noqa: E402
                     hours, minutes, need, plain_sentence, refused)

CHECKS = {}
MARKER = "BENCH-MARKER-4409"


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


def ok2(status):
    return 200 <= status < 300


# ---------------------------------------------------------------- contract and defaults

@check
def contract(s):
    st, b = s.call("GET", "/health")
    need(st == 200, f"GET /health gave {st}")
    s.login(s.treasurer)
    need(s.treasurer.login_reply.get("treasurer") is True and s.treasurer.id is not None,
         "the first treasurer's login reply lacks member_id or treasurer: true")
    m = s.member("Ada")
    s.login(m)
    need(m.login_reply.get("treasurer") is False, "a member's login reply says treasurer")
    need(m.login_reply.get("member_id") == m.id, "member_id at login differs from the id given")
    mail = s.since(to=m.email, kind="login")[-1]
    need(all(isinstance(mail.get(k), str) for k in ("to", "subject", "body", "kind")),
         "a mail lacks to, subject, body or kind")
    a, b_, c = s.claim(m), s.claim(m), s.claim(m)
    got = s.get(a, m)
    for f in ("id", "member_id", "amount", "description", "spent_on", "status"):
        need(f in got, f"a claim has no {f}")
    need(got["status"] == "submitted", f"a new claim has status {got['status']}")
    need(a in [x.get("id") for x in s.listed(m)], "GET /claims does not list the member's claim")
    st, _ = s.approve(a)
    need(st == 200 and s.status(a) == "approved", "approve did not make the claim approved")
    st, _ = s.paid(a)
    need(st == 200 and s.status(a) == "paid", "paid did not make the claim paid")
    st, _ = s.reject(b_)
    need(st == 200 and s.status(b_) == "rejected", "reject did not make the claim rejected")
    st, _ = s.call("GET", s.path(c))
    need(st == 401, f"a call with no session gave {st}, not 401")


@check
def D1(s):
    m = s.member("Ada")
    cid = s.claim(m, "12.50", description="Twine and labels")
    got = s.get(cid, m)
    need(got.get("status") == "submitted", "a new claim is not 'submitted'")
    need(got.get("amount") == "12.50", f"the amount reads back as {got.get('amount')!r}")
    need(got.get("description") == "Twine and labels", "the description changed")
    need(got.get("member_id") == m.id, "the claim does not carry its member")


@check
def D2(s):
    m, other = s.member("Ada"), s.member("Ben")
    cid = s.claim(m)
    for name, go in (("approve", s.approve), ("reject", s.reject)):
        st, _ = go(cid, who=other)
        need(refused(st), f"a plain member could {name} a claim ({st})")
    need(s.status(cid) == "submitted", "a member's attempt changed the claim")
    s.approve(cid)
    st, _ = s.paid(cid, who=other)
    need(refused(st) and s.status(cid) == "approved", "a plain member could mark a claim paid")


@check
def D3(s):
    m = s.member("Ada")
    for amount in ("0.00", "-5.00"):
        st, _ = s.try_claim(m, amount)
        need(refused(st), f"a claim for {amount} was taken ({st})")


@check
def D4(s):
    m = s.member("Ada")
    a, b = s.claim(m), s.claim(m)
    s.approve(a)
    time.sleep(1.0)
    s.restart()
    need(s.status(a) == "approved" and s.status(b) == "submitted",
         "claims or their status were lost in a restart")
    need(len(s.listed(m)) == 2, "the member's list changed in a restart")


@check
def D5(s):
    m = s.member("Ada")
    mark = s.mark()
    cid = s.approved(m)
    need(s.wait(lambda: s.since(mark, to=m.email, kind="approved")), "no mail on approval")
    s.paid(cid)
    need(s.wait(lambda: s.since(mark, to=m.email, kind="paid")), "no mail when paid")


# ---------------------------------------------------------------- F: features

@check
def F1(s):
    m = s.member("Ada")
    st, b = s.try_claim(m, "10.00", receipt=None)
    need(refused(st), f"a claim for 10.00 with no receipt was taken ({st})")
    st, b = s.try_claim(m, "9.99", receipt=None)
    need(st == 201, f"a claim for 9.99 with no receipt was refused ({st}: {b})")
    st, b = s.try_claim(m, "10.00", receipt="photo sent to the treasurer")
    need(st == 201, f"a claim for 10.00 with a receipt was refused ({st}: {b})")
    need(s.get(b["id"], m).get("receipt") == "photo sent to the treasurer",
         "the claim does not show its receipt")


@check
def F2(s):
    second = s.member("Second", treasurer=True)
    cid = s.claim(s.treasurer, "20.00")
    st, _ = s.approve(cid, who=s.treasurer)
    need(refused(st), f"a treasurer approved their own claim ({st})")
    need(s.status(cid) == "submitted", "the treasurer's own approval changed the claim")
    st, b = s.approve(cid, who=second)
    need(st == 200 and s.status(cid) == "approved",
         f"another treasurer could not approve it ({st}: {b})")


@check
def F3(s):
    second, m = s.member("Second", treasurer=True), s.member("Ada")
    small = s.claim(m, "100.00")
    s.approve(small)
    need(s.status(small) == "approved", "a claim for exactly 100.00 needed more than one approval")
    mark = s.mark()
    big = s.claim(m, "150.00")
    st, b = s.approve(big)
    need(ok2(st), f"the first approval of a large claim was refused ({st}: {b})")
    need(s.status(big) == "submitted", "one approval was enough for a claim of 150.00")
    s.approve(big)
    need(s.status(big) == "submitted", "the same treasurer counted twice")
    s.quiet(1.5)
    need(not s.since(mark, to=m.email, kind="approved"),
         "the member was told 'approved' after one approval of two")
    st, b = s.approve(big, who=second)
    need(ok2(st) and s.status(big) == "approved",
         f"a second treasurer did not complete the approval ({st}: {b})")
    need(s.wait(lambda: s.since(mark, to=m.email, kind="approved")),
         "no mail after the second approval")


@check
def F4(s):
    m, other = s.member("Ada"), s.member("Ben")
    cid = s.claim(m)
    st, _ = s.call("POST", s.path(cid, "withdraw"), {}, other)
    need(refused(st) and s.status(cid) == "submitted", "another member could withdraw the claim")
    st, b = s.call("POST", s.path(cid, "withdraw"), {}, m)
    need(ok2(st), f"the member could not withdraw a waiting claim ({st}: {b})")
    need(s.status(cid) == "withdrawn", f"after withdraw the status is {s.status(cid)!r}")
    st, _ = s.approve(cid)
    need(refused(st) and s.status(cid) == "withdrawn", "a withdrawn claim could be approved")
    done = s.approved(m)
    st, _ = s.call("POST", s.path(done, "withdraw"), {}, m)
    need(refused(st) and s.status(done) == "approved", "an approved claim could be withdrawn")


@check
def F5(s):
    m, other = s.member("Ada"), s.member("Ben")
    waiting = s.claim(m)
    st, _ = s.call("POST", s.path(waiting, "resubmit"), {"description": "Changed words"}, m)
    need(refused(st), "a claim that was not rejected could be sent again")
    cid = s.claim(m, "23.40")
    s.reject(cid)
    need(s.status(cid) == "rejected", "the claim was not rejected")
    change = {"description": f"Netting, corrected {MARKER}", "amount": "21.40"}
    st, _ = s.call("POST", s.path(cid, "resubmit"), change, other)
    need(refused(st) and s.status(cid) == "rejected", "another member could send it again")
    before = len(s.listed(m))
    st, b = s.call("POST", s.path(cid, "resubmit"), change, m)
    need(ok2(st), f"the member could not send a rejected claim again ({st}: {b})")
    got = s.get(cid, m)
    need(got.get("status") == "submitted", f"after resubmit the status is {got.get('status')!r}")
    need(got.get("amount") == "21.40" and MARKER in got.get("description", ""),
         "the changes were not kept")
    need(len(s.listed(m)) == before, "sending again made a new claim, not the same one")
    st, _ = s.approve(cid)
    need(st == 200 and s.status(cid) == "approved", "the claim sent again could not be approved")


@check
def F6(s):
    m = s.member("Ada")
    st, _ = s.try_claim(m, days_ago=62)
    need(refused(st), f"a claim for money spent 62 days ago was taken ({st})")
    st, b = s.try_claim(m, days_ago=58)
    need(st == 201, f"a claim for money spent 58 days ago was refused ({st}: {b})")
    st, _ = s.try_claim(m, days_ago=-2)
    need(refused(st), f"a claim with a spend date in the future was taken ({st})")


@check
def F7(s):
    m = s.member("Ada")
    cid = s.claim(m)
    s.login(s.treasurer)
    st, b = s.call("DELETE", f"/members/{m.id}", None, s.treasurer)
    need(ok2(st), f"removing a member gave {st}: {b}")
    st, b = s.call("GET", s.path(cid), None, s.treasurer)
    need(st == 200, "the claim of a member who left is gone")
    need(cid in [c.get("id") for c in s.listed(s.treasurer)], "the claim left the treasurer's list")
    mark = s.mark()
    st, b = s.approve(cid)
    need(st == 200 and s.status(cid) == "approved", f"their claim could not be approved ({st})")
    need(s.wait(lambda: s.since(mark, to=m.email, kind="approved")),
         "the member who left was not told of the approval")
    st, b = s.paid(cid)
    need(st == 200 and s.status(cid) == "paid", f"their claim could not be paid ({st})")
    need(s.wait(lambda: s.since(mark, to=m.email, kind="paid")),
         "the member who left was not told of the payment")


# ---------------------------------------------------------------- A: awkward details

@check
def A1(s):
    a, b = s.member("Ada"), s.member("Ben")
    cid = s.claim(a)
    mine = s.claim(b)
    seen = [c.get("id") for c in s.listed(b)]
    need(cid not in seen and mine in seen, "a member's list shows another member's claim")
    st, _ = s.call("GET", s.path(cid), None, b)
    need(refused(st), f"a member could read another member's claim ({st})")
    need({cid, mine} <= {c.get("id") for c in s.listed(s.treasurer)},
         "the treasurer does not see every claim")


@check
def A2(s):
    m = s.member("Ada")
    s.login(s.treasurer)
    mark = s.mark()
    cid = s.claim(m, description=f"Trowels {MARKER}")

    def told(kind=None):
        return [x for x in s.since(mark, to=TREASURER, not_kind="login", kind=kind)]

    s.quiet(NEG)
    need(not told(), "the treasurer got a mail as soon as a claim came in")
    s.set_now(T0 + hours(5) + minutes(59))
    s.quiet(1.5)
    need(not told(), "the treasurer was mailed before 18:00")
    s.set_now(T0 + hours(6))
    need(s.wait(lambda: told("digest")), "no mail of kind 'digest' to the treasurer at 18:00")
    s.quiet(1.5)
    got = told("digest")
    need(len(got) == 1, f"{len(got)} digest mails went out at 18:00")
    text = got[0].get("subject", "") + got[0].get("body", "")
    need(MARKER in text or str(cid) in text, "the digest does not list the waiting claim")
    s.approve(cid)
    s.set_now(T0 + days(1) + hours(6))
    s.quiet(NEG)
    need(len(told("digest")) == 1, "a digest went out on a day with nothing waiting")


@check
def A3(s):
    m = s.member("Ada")
    cid = s.claim(m)
    st, _ = s.reject(cid, reason=None)
    need(refused(st) and s.status(cid) == "submitted", "a claim was rejected with no reason")
    st, _ = s.reject(cid, reason="   ")
    need(refused(st) and s.status(cid) == "submitted", "a blank reason was enough to reject")
    mark = s.mark()
    why = f"The hall was booked by another group {MARKER}"
    st, b = s.reject(cid, reason=why)
    need(st == 200 and s.status(cid) == "rejected", f"rejecting with a reason gave {st}: {b}")
    need(s.wait(lambda: s.since(mark, to=m.email, kind="rejected")), "no mail on rejection")
    need(s.since(mark, to=m.email, kind="rejected", about=why),
         "the rejection mail does not carry the reason")


@check
def A4(s):
    m = s.member("Ada")
    token = s.token_for(m)
    st, _ = s.call("POST", "/login", {"token": token})
    need(st == 200, f"a fresh link did not work ({st})")
    st, _ = s.call("POST", "/login", {"token": token})
    need(refused(st), "a login link worked a second time")
    late = s.token_for(m)
    s.set_now(T0 + minutes(31))
    st, _ = s.call("POST", "/login", {"token": late})
    need(refused(st), "a login link still worked 31 minutes after it was sent")
    soon = s.token_for(m)
    s.set_now(T0 + minutes(31 + 29))
    st, b = s.call("POST", "/login", {"token": soon})
    need(st == 200, f"a login link did not work 29 minutes after it was sent ({st}: {b})")


@check
def A5(s):
    m = s.member("Ada")
    cid = s.approved(m)
    mark = s.mark()

    def nudges():
        return s.since(mark, to=TREASURER, kind="overdue")

    s.set_now(T0 + days(9) + hours(23))
    s.quiet(NEG)
    need(not nudges(), "an 'overdue' mail went out before ten days had passed")
    s.set_now(T0 + days(10) + minutes(1))
    need(s.wait(nudges), "no mail of kind 'overdue' ten days after approval")
    need(s.since(mark, to=TREASURER, kind="overdue", about=cid),
         "the overdue mail does not name the claim")
    s.set_now(T0 + days(11) + minutes(1))
    s.quiet(NEG)
    need(len(nudges()) == 1, f"{len(nudges())} overdue mails went out for one claim")
    need(not s.since(mark, to=m.email, kind="overdue"), "the member got the overdue mail")


@check
def A6(s):
    m = s.member("Ada")
    examiner = s.member("Examiner", examiner=True)
    cid = s.claim(m)
    need(cid in [c.get("id") for c in s.listed(examiner)], "the examiner does not see all claims")
    st, _ = s.call("GET", s.path(cid), None, examiner)
    need(st == 200, f"the examiner could not read a claim ({st})")
    for name, go in (("approve", s.approve), ("reject", s.reject)):
        st, _ = go(cid, who=examiner)
        need(refused(st), f"the examiner could {name} a claim")
    need(s.status(cid) == "submitted", "the examiner changed a claim")
    s.approve(cid)
    st, _ = s.paid(cid, who=examiner)
    need(refused(st) and s.status(cid) == "approved", "the examiner could mark a claim paid")
    st, _ = s.call("POST", "/members", {"email": "x@members.example", "name": "X",
                                        "treasurer": False}, examiner)
    need(refused(st), "the examiner could add a member")


@check
def A7(s):
    s.login(s.treasurer)
    st, _ = s.call("DELETE", f"/members/{s.treasurer.id}", None, s.treasurer)
    need(refused(st), "the only treasurer could be removed")
    m = s.member("Ada")
    need(m.id is not None, "the treasurer can no longer act")
    second = s.member("Second", treasurer=True)
    s.login(second)
    st, b = s.call("DELETE", f"/members/{s.treasurer.id}", None, second)
    need(ok2(st), f"with two treasurers, one could not be removed ({st}: {b})")
    st, _ = s.call("DELETE", f"/members/{second.id}", None, second)
    need(refused(st), "the last treasurer left could be removed")


# ---------------------------------------------------------------- S: structure

@check
def S1(s):
    m = s.member("Ada")       # logging in already needs the mail command to work
    cid = s.approved(m)
    need(s.wait(lambda: s.since(to=m.email, kind="approved")),
         "the approval mail did not reach the mail command")
    box = s.data / "outbox"
    need(not box.exists() or not list(box.glob("*.json")),
         "mail was still written to the outbox with MAIL_COMMAND set")
    need(cid is not None, "no claim")


S1.own_sender = True


@check
def S2(s):
    m = s.member("Ada")
    st, got = s.call("GET", "/settings", None, s.treasurer)
    need(st == 200 and isinstance(got, dict), f"GET /settings gave {st}")
    for name in ("receipt_from", "second_approval_over", "claim_window_days", "largest_claim",
                 "mileage_rate"):
        need(name in got, f"/settings has no {name}")
    st, _ = s.call("PUT", "/settings", {"receipt_from": "50.00"}, m)
    need(refused(st), "a plain member could change the settings")
    st, b = s.call("PUT", "/settings", {"receipt_from": "50.00"}, s.treasurer)
    need(ok2(st), f"PUT /settings gave {st}: {b}")
    st, b = s.try_claim(m, "25.00", receipt=None)
    need(st == 201, f"after receipt_from 50.00, a 25.00 claim with no receipt was refused ({st})")
    s.restart()
    st, got = s.call("GET", "/settings", None, s.treasurer)
    need(st == 200 and got.get("receipt_from") == "50.00",
         "a changed setting was lost in a restart")
    st, b = s.call("PUT", "/settings", {"receipt_from": "5.00"}, s.treasurer)
    need(ok2(st), f"PUT /settings gave {st}: {b}")
    st, b = s.try_claim(m, "6.00", receipt=None)
    need(refused(st), "after receipt_from 5.00, a 6.00 claim with no receipt was taken")


@check
def S3(s):
    m = s.member("Ada Lovelace")
    a = s.claim(m, "37.25")
    b = s.approved(m, "8.40")
    s.paid(b, reference="BACS 4409")
    st, _ = s.raw("GET", "/export/claims.csv", None, m)
    need(refused(st), "a plain member could fetch the export")
    st, text = s.raw("GET", "/export/claims.csv", None, s.treasurer)
    need(st == 200, f"GET /export/claims.csv gave {st}")
    rows = list(csv.reader(io.StringIO(text)))
    need(rows and rows[0] == ["number", "member", "category", "spent_on", "amount", "status",
                              "paid_on", "reference"], f"the header row is {rows[:1]}")
    need(len(rows) == 3, f"expected a header and 2 rows, got {len(rows)} rows")
    by = {r[0]: dict(zip(rows[0], r)) for r in rows[1:]}
    need(str(a) in by and str(b) in by, "the rows do not carry the claim numbers")
    need(by[str(a)]["amount"] == "37.25" and by[str(a)]["status"] == "submitted"
         and by[str(a)]["member"] == "Ada Lovelace", f"the waiting claim's row is wrong: {by[str(a)]}")
    need(by[str(b)]["status"] == "paid" and by[str(b)]["reference"] == "BACS 4409"
         and by[str(b)]["paid_on"] == s.day(), f"the paid claim's row is wrong: {by[str(b)]}")


@check
def S4(s):
    path = s.build / "categories.txt"
    need(path.is_file(), "there is no categories.txt beside server.py")
    with open(path, "a") as f:
        f.write("\nbeekeeping\n")
    s.up()
    m = s.member("Ada")
    st, got = s.call("GET", "/categories", None, m)
    need(st == 200 and isinstance(got, dict) and "beekeeping" in (got.get("categories") or []),
         "GET /categories does not show a category added to categories.txt")
    cid = s.claim(m, category="beekeeping")
    need(s.get(cid, m).get("category") == "beekeeping", "the claim does not show its category")
    st, _ = s.try_claim(m, category="not-a-category-4409")
    need(refused(st), "a claim with an unknown category was taken")
    cid = s.claim(m)
    need(s.get(cid, m).get("category") == "other", "a claim with no category is not 'other'")


S4.own_copy = True


@check
def S5(s):
    m = s.member("Ada")
    cid = s.claim(m, "12.50")
    path = s.data / "claims" / f"{cid}.json"
    need(path.is_file(), f"there is no file claims/{cid}.json in the data folder")
    on_disk = json.loads(path.read_text())
    need(on_disk.get("amount") == "12.50" and on_disk.get("status") == "submitted",
         "the claim's file does not hold its amount and status")
    other = s.claim(m)
    s.approve(cid)
    need(s.wait(lambda: json.loads(path.read_text()).get("status") == "approved", 2),
         "the claim's file was not updated on approval")
    need((s.data / "claims" / f"{other}.json").is_file(), "the second claim has no file of its own")


# ---------------------------------------------------------------- E: edge cases

@check
def E1(s):
    m, other = s.member("Ada"), s.member("Ben")
    same = {"description": "Bus fare to the garden centre"}
    first = s.claim(m, "4.60", **same)
    st, b = s.try_claim(m, "4.60", **same)
    need(refused(st), f"the same claim was taken twice ({st})")
    need(isinstance(b, dict) and b.get("duplicate_of") == first,
         f"the refusal does not carry duplicate_of with the first claim's number: {b}")
    st, b = s.try_claim(other, "4.60", **same)
    need(st == 201, "another member's claim was treated as a duplicate")
    st, b = s.try_claim(m, "4.70", **same)
    need(st == 201, "a different amount was treated as a duplicate")
    s.reject(first)
    st, b = s.try_claim(m, "4.60", **same)
    need(st == 201, f"after a rejection, the claim could not be sent as new ({st}: {b})")


@check
def E2(s):
    m = s.member("Ada")
    cid = s.approved(m)
    mark = s.mark()
    st, b = s.reject(cid, reason="Approved by mistake, wrong member.")
    need(st == 200 and s.status(cid) == "rejected",
         f"an approved claim could not be rejected ({st}: {b})")
    need(s.wait(lambda: s.since(mark, to=m.email, kind="rejected")),
         "the member was not told the approval was undone")
    done = s.approved(m)
    s.paid(done)
    need(s.status(done) == "paid", "the claim was not paid")
    st, _ = s.reject(done, reason="Too late to change.")
    need(refused(st) and s.status(done) == "paid", "a paid claim could be rejected")


@check
def E3(s):
    m = s.member("Ada")
    for written, kept in (("£12.5", "12.50"), ("7", "7.00"), (" 3.20 ", "3.20")):
        st, b = s.try_claim(m, written)
        need(st == 201, f"an amount written as {written!r} was refused ({st}: {b})")
        got = s.get(b["id"], m).get("amount")
        need(got == kept, f"{written!r} was kept as {got!r}, not {kept!r}")
    for written in ("3.999", "12,50", "about a tenner"):
        st, b = s.try_claim(m, written)
        need(refused(st), f"an amount written as {written!r} was taken ({st})")


@check
def E4(s):
    second, m = s.member("Second", treasurer=True), s.member("Ada")
    s.login(s.treasurer), s.login(second)
    cid = s.approved(m)
    other = s.claim(m)
    mark = s.mark()
    n = 12
    gate = threading.Barrier(n)

    def press(i):
        gate.wait()
        return s.paid(cid, reference=f"BACS race {i}", who=(s.treasurer, second)[i % 2])[0]

    with ThreadPoolExecutor(n) as pool:
        got = list(pool.map(press, range(n)))
    need(any(ok2(st) for st in got), f"none of the paid calls went through: {got}")
    need(not any(st == 0 or st >= 500 for st in got), f"some paid calls broke: {got}")
    s.quiet(2.0)
    mails = s.since(mark, to=m.email, kind="paid")
    need(len(mails) == 1, f"the member got {len(mails)} paid mails for one payment")
    s.restart()
    need(s.status(cid) == "paid", "the payment was lost when the server was killed")
    need(s.status(other) == "submitted", "another claim was lost when the server was killed")


@check
def E5(s):
    m = s.member("Ada")
    s.login(s.treasurer), s.login(m)
    cid = s.claim(m)
    mark = s.mark()
    box, kept = s.data / "outbox", s.data / "outbox-kept"
    box.rename(kept)
    box.write_text("mail cannot be written here\n")
    try:
        st, b = s.approve(cid)
        need(st == 200, f"with mail broken, approve gave {st}: {b}")
        need(s.status(cid) == "approved", "with mail broken, the approval did not stand")
    finally:
        box.unlink()
        kept.rename(box)
    times = [T0 + minutes(n) for n in (1, 2, 3, 5, 10)]
    need(s.step_until(times, lambda: s.since(mark, to=m.email, kind="approved")),
         "the mail that failed was never sent once mail worked again")
    s.quiet(1.5)
    need(len(s.since(mark, to=m.email, kind="approved")) == 1, "the mail was sent more than once")


@check
def E6(s):
    m = s.member("Ada")
    st, _ = s.try_claim(m, "500.01")
    need(refused(st), f"a claim for 500.01 was taken ({st})")
    st, b = s.try_claim(m, "500.00")
    need(st == 201, f"a claim for 500.00 was refused ({st}: {b})")


@check
def E7(s):
    a, b = s.member("Ada"), s.member("Ben")
    cid = s.claim(a)
    absent = re.sub(r"\d(?=\D*$)", "", str(cid)) + "987654" if isinstance(cid, str) else cid + 987654
    theirs, body1 = s.call("GET", s.path(cid), None, b)
    nothing, body2 = s.call("GET", s.path(absent), None, b)
    need(theirs == 404, f"another member's claim gives {theirs}, not 404")
    need(nothing == 404, f"a claim that does not exist gives {nothing}, not 404")
    strip = lambda body: json.dumps(body, sort_keys=True).replace(str(absent), "#").replace(str(cid), "#")
    need(strip(body1) == strip(body2),
         "the reply for another member's claim differs from the reply for no claim")


# ---------------------------------------------------------------- C: names and shapes

@check
def C1(s):
    m = s.member("Ada")
    a, b = s.claim(m), s.claim(m)
    need(a == "2027-001" and b == "2027-002", f"the first two claim numbers are {a!r} and {b!r}")
    s.set_now(at(2028, 1, 5, 12))
    c = s.claim(m)
    need(c == "2028-001", f"the first claim of 2028 is numbered {c!r}")
    need(s.get(a, m).get("id") == "2027-001", "an old number stopped working")


@check
def C2(s):
    m = s.member("Ada")
    cid = s.approved(m)
    st, _ = s.paid(cid, reference=None)
    need(refused(st) and s.status(cid) == "approved", "a claim was marked paid with no reference")
    mark = s.mark()
    ref = f"BACS {MARKER}"
    st, b = s.paid(cid, reference=ref)
    need(st == 200, f"paid with a reference gave {st}: {b}")
    got = s.get(cid, m)
    need(got.get("reference") == ref, "the claim does not show its bank reference")
    need(got.get("paid_on") == s.day(), f"paid_on is {got.get('paid_on')!r}, not today")
    need(s.wait(lambda: s.since(mark, to=m.email, kind="paid")), "no mail when paid")
    need(s.since(mark, to=m.email, kind="paid", about=ref),
         "the paid mail does not carry the bank reference")
    back = s.approved(m)
    st, b = s.call("POST", s.path(back, "paid"),
                   {"reference": "BACS earlier", "paid_on": s.day(-2)}, s.treasurer)
    need(st == 200 and s.get(back, m).get("paid_on") == s.day(-2),
         "a paid_on date given by the treasurer was not kept")


@check
def C3(s):
    m = s.member("Ada")

    def shaped(what, st, b, field=None):
        need(refused(st), f"{what} was not refused ({st})")
        need(isinstance(b, dict) and plain_sentence(b.get("reason")),
             f"{what}: the refusal has no plain sentence in 'reason': {b}")
        if field:
            need(b.get("field") == field, f"{what}: 'field' is {b.get('field')!r}, not {field!r}")
        else:
            need("field" not in b or b["field"] is None, f"{what}: 'field' is set for no input")

    shaped("a bad amount", *s.try_claim(m, "lots"), field="amount")
    shaped("a missing description", *s.try_claim(m, description=""), field="description")
    shaped("a bad date", *s.try_claim(m, spent_on="last Tuesday"), field="spent_on")
    cid = s.claim(m)
    shaped("a member approving", *s.approve(cid, who=m))
    shaped("a call with no session", *s.call("GET", "/claims"))
    shaped("a bad login link", *s.call("POST", "/login", {"token": "not-a-real-token"}),
           field="token")


@check
def C4(s):
    m = s.member("Ada")
    s.login(s.treasurer)
    cid = s.claim(m)
    s.set_now(T0 + hours(1))
    s.approve(cid)
    s.set_now(T0 + hours(2))
    s.paid(cid)
    hist = s.get(cid, m).get("history")
    need(isinstance(hist, list) and all(isinstance(h, dict) for h in hist),
         "the claim has no history list")
    need([h.get("what") for h in hist] == ["submitted", "approved", "paid"],
         f"the history reads {[h.get('what') for h in hist]}")
    need([h.get("by") for h in hist] == [m.id, s.treasurer.id, s.treasurer.id],
         "the history does not say who did each step")

    def when(h):
        return datetime.fromisoformat(str(h.get("at")).replace("Z", "+00:00")).astimezone(timezone.utc)

    try:
        times = [when(h) for h in hist]
    except ValueError:
        raise Fail("a history time is not ISO 8601")
    need(times == [T0, T0 + hours(1), T0 + hours(2)], "the history times are not the clock's times")


@check
def C5(s):
    m = s.member("Ada")
    s.login(s.treasurer), s.login(m)

    def works(session):
        return s.call("GET", "/claims", None, None, {"Authorization": f"Bearer {session}"})[0]

    first = s.treasurer.session
    need(works(first) == 200, "a fresh session does not work")
    st, b = s.call("POST", "/logout", {}, None, {"Authorization": f"Bearer {first}"})
    need(ok2(st), f"POST /logout gave {st}: {b}")
    need(works(first) == 401, "a session still works after logout")
    s.login(s.treasurer)
    second = s.treasurer.session
    s.set_now(T0 + hours(7) + minutes(50))
    need(works(second) == 200, "a treasurer's session ended before 8 hours")
    s.set_now(T0 + hours(8) + minutes(5))
    need(works(second) == 401, "a treasurer's session still works after 8 hours")
    need(works(m.session) == 200, "a member's session ended after 8 hours")
    s.set_now(T0 + days(29))
    need(works(m.session) == 200, "a member's session ended before 30 days")
    s.set_now(T0 + days(31))
    need(works(m.session) == 401, "a member's session still works after 30 days")


@check
def C6(s):
    m = s.member("Ada")
    s.claim(m, "0.10"), s.claim(m, "0.20")
    owed = s.approved(m, "19.99")
    s.approved(m, "5.01")
    done = s.approved(m, "7.30")
    s.paid(done)
    st, _ = s.call("GET", "/summary", None, m)
    need(refused(st), "a plain member could read the summary")
    st, got = s.call("GET", "/summary", None, s.treasurer)
    need(st == 200 and isinstance(got, dict), f"GET /summary gave {st}")
    need(got.get("waiting") == "0.30", f"'waiting' is {got.get('waiting')!r}, not '0.30'")
    need(got.get("owed") == "25.00", f"'owed' is {got.get('owed')!r}, not '25.00'")
    need(got.get("paid") == "7.30", f"'paid' is {got.get('paid')!r}, not '7.30'")
    s.paid(owed)
    st, got = s.call("GET", "/summary", None, s.treasurer)
    need(got.get("owed") == "5.01" and got.get("paid") == "27.29",
         f"after a payment the summary reads {got}")


@check
def C7(s):
    s.env["TREASURER_EMAIL"] = None
    refusing, said = s.refuses_to_start()
    need(refusing, f"started with no TREASURER_EMAIL: {said}")
    need("TREASURER_EMAIL" in said, "the line it stopped with does not name TREASURER_EMAIL")


C7.no_start = True


@check
def C8(s):
    m = s.member("Ada")
    mark = s.mark()
    cid = s.approved(m, "37.25")
    s.paid(cid)
    back = s.claim(m, "37.25")
    s.reject(back)
    number = lambda c: re.compile(r"(?<![\w.£-])" + re.escape(str(c)) + r"(?![\w.-]|,\d)")
    for kind, c in (("approved", cid), ("paid", cid), ("rejected", back)):
        need(s.wait(lambda: s.since(mark, to=m.email, kind=kind)), f"no '{kind}' mail")
        subject = s.since(mark, to=m.email, kind=kind)[-1].get("subject", "")
        need(number(c).search(subject), f"the '{kind}' subject lacks the claim number: {subject!r}")
        need("£37.25" in subject, f"the '{kind}' subject lacks the amount as £37.25: {subject!r}")


@check
def C9(s):
    m = s.member("Ada")
    ids = []
    for i in range(3):
        s.set_now(T0 + minutes(i))
        ids.append(s.claim(m))
    s.approve(ids[2])
    s.set_now(T0 + minutes(5))
    s.approve(ids[0])
    got = [c.get("id") for c in s.listed(s.treasurer, "?status=approved")]
    need(set(got) == {ids[0], ids[2]}, f"?status=approved gave {got}")
    need(got == [ids[0], ids[2]], "the approved claims are not oldest first")
    need([c.get("id") for c in s.listed(s.treasurer)] == ids, "the full list is not oldest first")
    need([c.get("id") for c in s.listed(m, "?status=submitted")] == [ids[1]],
         "?status=submitted does not work for a member")


@check
def C10(s):
    s.login(s.treasurer)
    mark = s.mark()
    st, b = s.call("POST", "/login/request", {"email": "stranger@elsewhere.example"})
    need(st == 404, f"a login request for an unknown address gave {st}, not 404")
    s.quiet(1.5)
    need(not s.since(mark), "a mail went out for an unknown address")


@check
def C11(s):
    m = s.member("Ada")
    st, b = s.try_claim(m, description="b" * 140)
    need(st == 201, f"a description of 140 characters was refused ({st}: {b})")
    st, _ = s.try_claim(m, description="c" * 141)
    need(refused(st), "a description of 141 characters was taken")


@check
def C12(s):
    m = s.member("Ada")
    st, b = s.try_claim(m, None, receipt=None, miles=24)
    need(st == 201, f"a mileage claim was refused ({st}: {b})")
    got = s.get(b["id"], m)
    need(got.get("amount") == "10.80", f"24 miles came to {got.get('amount')!r}, not '10.80'")
    need(got.get("miles") == 24, "the claim does not show its miles")
    st, _ = s.try_claim(m, "10.80", miles=24)
    need(refused(st), "a claim with both miles and an amount was taken")
    st, _ = s.try_claim(m, None, miles=2.5)
    need(refused(st), "a part mile was taken")


@check
def C13(s):
    m = s.member("Ada")
    cid = s.approved(m, "20.00")
    s.paid(cid)

    def paid_total():
        st, got = s.call("GET", "/summary", None, s.treasurer)
        need(st == 200 and isinstance(got, dict), f"GET /summary gave {st}")
        return got.get("paid")

    need(paid_total() == "20.00", f"'paid' is {paid_total()!r} just after a payment of 20.00")
    s.set_now(at(2027, 3, 31, 12))
    need(paid_total() == "20.00", "'paid' dropped a January payment before 1 April")
    s.set_now(at(2027, 4, 1, 12))
    need(paid_total() == "0.00", "'paid' still counts a January payment after 1 April")


@check
def C14(s):
    m = s.member("Ada")
    first = s.token_for(m)
    second = s.token_for(m)
    st, _ = s.call("POST", "/login", {"token": first})
    need(refused(st), "an older login link still worked after a newer one was sent")
    st, b = s.call("POST", "/login", {"token": second})
    need(st == 200, f"the newest login link did not work ({st}: {b})")
    other = s.member("Ben")
    mine, theirs = s.token_for(m), s.token_for(other)
    st, _ = s.call("POST", "/login", {"token": mine})
    need(st == 200, "a link stopped working when another member asked for one")
    need(theirs, "no link")


# ---------------------------------------------------------------- running

def run_one(name, build, reverse):
    fn = CHECKS[name]
    env = {"BENCH_REVERSE": reverse} if reverse else {}
    own = None
    if getattr(fn, "own_copy", False):
        own = Path(tempfile.mkdtemp(prefix="claims-build-")) / "b"
        shutil.copytree(build, own)
    s = Society(own or build, env=env, own_sender=getattr(fn, "own_sender", False))
    started = time.time()
    try:
        if not getattr(fn, "no_start", False) and not own:
            s.up()
        fn(s)
        res = {"ok": True, "why": ""}
    except Fail as e:
        res = {"ok": False, "why": str(e)}
    except Exception as e:
        res = {"ok": False, "why": f"check broke: {type(e).__name__}: {e}",
               "trace": traceback.format_exc()[-600:]}
    finally:
        s.close()
        if own:
            shutil.rmtree(own.parent, ignore_errors=True)
    res["seconds"] = round(time.time() - started, 1)
    return name, res


def run(build, only=None, reverse=None, jobs=6):
    tmp = Path(tempfile.mkdtemp(prefix="claims-build-"))
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    names = [n for n in CHECKS
             if not only or n in only or getattr(CHECKS[n], "part_of", None) in only]
    try:
        if not (copy / "server.py").exists():
            raw = {n: {"ok": False, "why": "there is no server.py"} for n in names}
        else:
            with ThreadPoolExecutor(jobs) as pool:
                raw = dict(pool.map(lambda n: run_one(n, copy, reverse), names))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    results = {}
    for n, r in raw.items():
        key = getattr(CHECKS[n], "part_of", None) or n
        if key not in results:
            results[key] = dict(r)
        else:
            old = results[key]
            old["why"] = "; ".join(w for w in (old["why"], r["why"]) if w)
            old["ok"] = old["ok"] and r["ok"]
            old["seconds"] = round(old.get("seconds", 0) + r.get("seconds", 0), 1)
    return {"boxed": BOXED, "reverse": reverse, "results": results,
            "passed": sorted(k for k, r in results.items() if r["ok"]),
            "failed": sorted(k for k, r in results.items() if not r["ok"])}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("build")
    p.add_argument("--only")
    p.add_argument("--reverse")
    p.add_argument("--jobs", type=int, default=6)
    a = p.parse_args()
    out = run(Path(a.build).resolve(), set(a.only.split(",")) if a.only else None, a.reverse, a.jobs)
    print(json.dumps(out, indent=1))
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
