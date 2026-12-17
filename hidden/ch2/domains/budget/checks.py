#!/usr/bin/env python3
"""Hidden checks for the shared trip costs (budget), one decision per id in DECISIONS.md.

usage: checks.py <build-dir> [--only B1,B7] [--reverse ID] [--jobs 6] [--json OUT]

Runs against a build of the trip sign-up that has the budget part added. Uses the existing harness
(hidden/ch2/signup/tests/club.py, imported by path and not changed): each check starts its own
server on a fresh data folder, boxed in, and sets up all the state it needs itself (no check relies
on another having run).

Every failed decision carries a tag:
  shape      the thing was not there in a form a reader could use: a route answers 404 or 405, a key or
             field is missing, the reply is not JSON, a mail kind or template is not found
  behaviour  the shape was fine and the value or rule was wrong
  infra      the server did not start or stopped answering (retried once; reported, never hidden)

Names the contract does not give are found, not guessed (the written rule, also in NOTES.md):
  - the record of changes (B10): a GET at one of LOG_ROUTES whose entries are read by content: an
    action word (add*/creat*, chang*/edit*/updat*, delet*/remov*), the person's email, and the
    figures before and after (as pence or written with a point)
  - settling and reopening (B11): the first of SETTLE or REOPEN that is not a 404 or 405; the settled
    flag is any of FLAG_KEYS in the settlement or the costs reply (when no flag is shown, only the
    behaviour is checked); the mail is any new mail to the debtor that is not a login or a reminder
  - the currency sign (B12): the sign beside the amount (6.25) in the subject or body of the mail to the
    person who owes, after settling; the costs reply need not write any amount
  - the owe wording (B13): templates/<kind>.txt where kind is the kind the mail was observed to have
Absence ("no second mail") is judged after a sentinel: a login mail for a spare member is requested after
the action and waited for, then the outbox is read. No fixed short sleeps.

Output: {"boxed", "reverse", "rows": [{"id","passed","why","tag"}], "results": {id: {ok, passed, why,
tag, seconds, parts}}, "passed": [...], "failed": [...]} on stdout, and the same in the --json file."""
import argparse, inspect, json, re, shutil, sys, tempfile, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "signup" / "tests"))
from club import BOXED, CHAIR, START, Club, Fail, hours, need, plain_message  # noqa: E402

CHECKS = {}
MARKER = "BENCH-MARKER-7731"
MODULE = "bench_swap"
WAIT = 15.0   # seconds for something that should happen; a loaded machine is slow, not wrong
LOG_ROUTES = ("/trips/{t}/costs/log", "/trips/{t}/costs/history", "/trips/{t}/log", "/trips/{t}/audit",
              "/trips/{t}/costs/changes", "/costs/log", "/log")
SETTLE = ("settle", "close", "finalise", "finalize", "lock")
REOPEN = ("reopen", "open", "unsettle", "unlock")
FLAG_KEYS = ("settled", "closed", "frozen", "locked", "finalised", "finalized", "is_settled")
ACTION_KEYS = ("action", "type", "kind", "event", "what", "op", "change", "operation")


class Shape(Fail):
    """Missing or malformed: a route, a key, a field, a mail kind."""


class Infra(Fail):
    """The server did not start or did not answer."""


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


def shape(cond, why):
    if not cond:
        raise Shape(why)


# ------------------------------------------------------------------------------------- helpers
def going_trip(c, *people, places=8, starts=START, title="Winter walk"):
    """A trip with these people signed up in order (each answer must be 'going')."""
    t = c.trip(places=places, starts=starts, title=title)
    for p in people:
        s, j = c.signup(t, p)
        need(s == 200 and j.get("status") == "going", f"sign-up of {p.name} did not answer going ({s} {j})")
    return t


def reply(c, method, path, body, who, label, ok=(200, 201)):
    """Call and judge: 404/405, or 400/422 to a well-formed write, are shape; another status is behaviour."""
    s, j = c.call(method, path, body, who)
    shape(s not in (404, 405), f"{label}: {method} {path} answered {s}")
    if s not in ok:
        shape(s not in (400, 422) or method == "GET", f"{label}: answered {s} to a call the contract describes")
        raise Fail(f"{label}: answered {s}")
    return s, j


def add_cost(c, t, who, amount, paid_by=None, description="Minibus"):
    """Always names the payer (the contract's one form); only B5_omit leaves it out."""
    body = {"description": description, "amount": amount, "paid_by": (paid_by or who).id}
    s, j = reply(c, "POST", f"/trips/{t}/costs", body, who, f"adding a cost of {amount}", ok=(201,))
    shape(isinstance(j, dict) and "id" in j, "the reply to adding a cost has no id")
    return j["id"]


def costs_of(c, t, who):
    s, j = reply(c, "GET", f"/trips/{t}/costs", None, who, "reading the costs", ok=(200,))
    shape(isinstance(j, dict) and isinstance(j.get("costs"), list), "the costs reply has no 'costs' list")
    return j


def settlement(c, t, who=None):
    s, j = reply(c, "GET", f"/trips/{t}/settlement", None, who or c.chair, "reading the settlement", ok=(200,))
    shape(isinstance(j, dict) and isinstance(j.get("shares"), list) and isinstance(j.get("payments"), list),
          "the settlement has no 'shares' and 'payments' lists")
    return j


def owes(j, person):
    for share in j.get("shares") or []:
        if share.get("member_id") == person.id:
            shape("owes_pence" in share, "a share has no owes_pence")
            return share["owes_pence"]
    return 0


def nets(j):
    """What each member would have left after the payments in a settlement are made."""
    left = {}
    for s in j.get("shares") or []:
        shape("balance_pence" in s, "a share has no balance_pence")
        left[s["member_id"]] = s["balance_pence"]
    for p in j.get("payments") or []:
        shape(all(k in p for k in ("from", "to", "amount_pence")), "a payment lacks from, to or amount_pence")
        left[p["from"]] = left.get(p["from"], 0) + p["amount_pence"]
        left[p["to"]] = left.get(p["to"], 0) - p["amount_pence"]
    return left


def refused(c, method, path, body, who, why):
    s, j = c.call(method, path, body, who)
    shape(s != 405 and not (s == 404 and "/costs/" not in path), f"{why}: the route answered {s}")
    need(400 <= s < 500, f"{why}: answered {s}")
    return s, j


def after_start(c):
    c.set_now(START + hours(1))


def sentinel(c, spare):
    """Wait for a login mail to a spare member requested now: whatever the build was going to send for
    earlier requests has been handled by the time this one has."""
    c.token_for(spare)


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def numbers(x):
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from numbers(v)
    elif isinstance(x, list):
        for v in x:
            yield from numbers(v)


def has_figure(entry, pence):
    """The figure appears as pence or written with a point or comma (10.00, 10,00, GBP 10.00)."""
    written = f"{pence // 100}[.,]{pence % 100:02d}"
    return pence in set(numbers(entry)) or (pence / 100) in set(numbers(entry)) or \
        any(re.search(rf"(?<![\d.,]){written}(?!\d)", s) for s in strings(entry))


def flag(*replies):
    for j in replies:
        if isinstance(j, dict):
            for k in FLAG_KEYS:
                if isinstance(j.get(k), bool):
                    return j[k]
    return None


def settled_state(c, t):
    s, j = c.call("GET", f"/trips/{t}/settlement", None, c.chair)
    s2, j2 = c.call("GET", f"/trips/{t}/costs", None, c.chair)
    return flag(j, j2)


def trip_action(c, t, names, who, remember):
    """POST /trips/{t}/<name> for the first name that is a route (not 404 or 405)."""
    known = getattr(c, remember, None)
    for n in ([known] if known else names):
        s, j = c.call("POST", f"/trips/{t}/{n}", {}, who)
        if s not in (404, 405):
            setattr(c, remember, n)
            return n, s, j
    raise Shape(f"none of {'/'.join(names)} is a route for the trip")


def settle(c, t, who=None):
    return trip_action(c, t, SETTLE, who or c.chair, "settle_route")


def reopen(c, t, who=None):
    return trip_action(c, t, REOPEN, who or c.chair, "reopen_route")


def action_of(entry):
    """What an entry says was done, from its action-like field (else from any of its own words)."""
    named = [v for k, v in entry.items() if k.lower() in ACTION_KEYS and isinstance(v, str)]
    text = " ".join(v.lower() for v in (named or [v for v in entry.values() if isinstance(v, str)]))
    for word, names in (("add", ("add", "creat")), ("change", ("chang", "edit", "updat", "modif")),
                        ("delete", ("delet", "remov"))):
        if any(n in text for n in names):
            return word
    return None


def entries_in(j):
    """Every list of dicts anywhere in a reply, the longest first."""
    found = []

    def walk(x):
        if isinstance(x, list):
            if x and all(isinstance(e, dict) for e in x):
                found.append(x)
            for e in x:
                walk(e)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
    walk(j)
    return sorted(found, key=len, reverse=True)


def log_route(c, t, who=None):
    """The first route of LOG_ROUTES that answers 200 with entries that name an add, change or delete."""
    for r in LOG_ROUTES:
        s, j = c.call("GET", r.format(t=t), None, who or c.chair)
        if s == 200 and any(action_of(e) for lst in entries_in(j) for e in lst):
            return r.format(t=t), j
    return None, None


# ------------------------------------------------------------------------------------- defaults
@check
def BD1(c):
    a, = c.members("Anna Ash")
    t = going_trip(c, a)
    for body in ({"description": "Minibus", "amount": "0"}, {"description": "Minibus", "amount": "0.00"},
                 {"description": "Minibus", "amount": "-5.00"}, {"description": "Minibus"},
                 {"amount": "5.00"}, {"description": "  ", "amount": "5.00"}):
        body = dict(body, paid_by=a.id)
        s, j = c.call("POST", f"/trips/{t}/costs", body, a)
        shape(s not in (404, 405), f"POST costs answered {s}")
        need(400 <= s < 500, f"{body} was not refused (answered {s})")
    j = costs_of(c, t, a)
    need(j["costs"] == [] and j.get("total_pence") == 0, "a refused cost was kept")
    add_cost(c, t, a, "5.00")


@check
def BD2(c):
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = going_trip(c, a, b, k)
    add_cost(c, t, a, "30.00")
    j = settlement(c, t)
    need([owes(j, p) for p in (a, b, k)] == [1000, 1000, 1000], f"not an equal split: {j.get('shares')}")
    shape("total_pence" in j, "the settlement has no total_pence")
    need(j["total_pence"] == 3000, "the total is wrong")


# --------------------------------------------------------------------------------------- forks
@check
def B1(c):
    """A guest is one more head and the member pays for them."""
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=6)
    s, _ = c.signup(t, a, guest_name="Pat Guest")
    need(s == 200, "sign-up with a guest refused")
    c.signup(t, b)
    add_cost(c, t, b, "30.00")
    j = settlement(c, t)
    need(owes(j, a) == 2000 and owes(j, b) == 1000,
         f"a guest should share, with the host paying: Anna owes {owes(j, a)}, Bella {owes(j, b)}")
    need(not any(s.get("member_id") not in (a.id, b.id) for s in j.get("shares") or []),
         "the guest has a share of their own")


@check
def B1_pennies(c):
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = c.trip(places=8)
    need(c.signup(t, a, guest_name="Pat Guest")[0] == 200, "sign-up with a guest refused")
    c.signup(t, b)
    c.signup(t, k)
    add_cost(c, t, b, "1.02")
    j = settlement(c, t)
    need([owes(j, p) for p in (a, b, k)] == [52, 25, 25],
         f"four heads share 1.02, the host's two heads first in line for the pennies: {j.get('shares')}")
B1_pennies.part_of = "B1"


@check
def B2(c):
    """A late drop-out still shares the costs; an early one and a waiting one do not."""
    a, b, k, d, e = c.members("Anna Ash", "Bella Brook", "Colin Carr", "Dora Dale", "Eve East")
    t = c.trip(places=3)
    c.fill(t, a, b, k, d, e)
    add_cost(c, t, a, "30.00")
    need(c.dropout(t, b)[0] == 200, "early drop-out refused")
    need(d.id in c.going(t), "the first waiting did not move up")
    c.set_now(START - hours(10))
    need(c.dropout(t, k)[0] == 200, "late drop-out refused")
    after_start(c)
    j = settlement(c, t)
    need(owes(j, a) == 1000 and owes(j, k) == 1000 and owes(j, d) == 1000,
         f"the two who went and the late drop-out should share 10.00 each: {j.get('shares')}")
    need(owes(j, b) == 0 and owes(j, e) == 0,
         "someone who dropped out early, or who only waited, was charged")
    need(j.get("total_pence") == 3000, "the total is wrong")


@check
def B2_order(c):
    """A late drop-out keeps their place in the sign-up order, which settles who takes the odd pennies."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = going_trip(c, a, b, k)
    c.set_now(START - hours(10))
    need(c.dropout(t, b)[0] == 200, "late drop-out refused")
    add_cost(c, t, a, "2.00")
    after_start(c)
    j = settlement(c, t)
    need([owes(j, p) for p in (a, b, k)] == [67, 67, 66],
         f"the late drop-out keeps second place, so the pennies go to Anna and Bella: {j.get('shares')}")
B2_order.part_of = "B2"


@check
def B2_sees(c):
    """A late drop-out who pays also sees the costs and their own share, and only that."""
    a, b = c.members("Anna Ash", "Bella Brook")
    t = going_trip(c, a, b)
    c.set_now(START - hours(10))
    need(c.dropout(t, b)[0] == 200, "late drop-out refused")
    add_cost(c, t, a, "10.00")
    after_start(c)
    need(len(costs_of(c, t, b)["costs"]) == 1, "a late drop-out who pays cannot see the costs")
    jb = settlement(c, t, b)
    need([s.get("member_id") for s in jb["shares"]] == [b.id] and owes(jb, b) == 500,
         f"a late drop-out should see their own share only: {jb['shares']}")
B2_sees.part_of = "B2"


@check
def B2_guest(c):
    """A late drop-out who brought a guest still counts both heads."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = c.trip(places=6)
    need(c.signup(t, a, guest_name="Pat Guest")[0] == 200, "sign-up with a guest refused")
    c.signup(t, b)
    c.signup(t, k)
    c.set_now(START - hours(10))
    need(c.dropout(t, a)[0] == 200, "late drop-out refused")
    add_cost(c, t, b, "40.00")
    after_start(c)
    j = settlement(c, t)
    need([owes(j, p) for p in (a, b, k)] == [2000, 1000, 1000],
         f"the late drop-out and their guest are two heads: {j.get('shares')}")
B2_guest.part_of = "B2"


def trip_with_debts(c):
    """Anna, Bella and Colin went; Anna paid 30.00. Xena is a spare member for the sentinel."""
    a, b, k, x = c.members("Anna Ash", "Bella Brook", "Colin Carr", "Xena Xu")
    t = going_trip(c, a, b, k)
    add_cost(c, t, a, "30.00")
    for p in (a, b, k):
        c.call("GET", f"/trips/{t}/costs", None, p)   # sign them in before any mail is watched
    return t, a, b, k, x


@check
def B11(c):
    """Settling: organiser only, after the start, freezes the costs, mails each debtor once."""
    t, a, b, k, x = trip_with_debts(c)
    n, s, _ = settle(c, t)
    need(400 <= s < 500, f"settling before the trip started answered {s}")
    need(settled_state(c, t) is not True, "settled before the trip started")
    after_start(c)
    refused(c, "POST", f"/trips/{t}/{n}", {}, b, "a member settled the trip")
    mark = c.mark()
    need(settle(c, t)[1] == 200, "settling answered something other than 200")
    need(c.wait(lambda: c.since(mark, b, trip=True) and c.since(mark, k, trip=True), WAIT),
         "those who owe were not mailed")
    mb = c.since(mark, b, trip=True)[-1]
    body = str(mb.get("body", ""))
    need("10.00" in body and a.name in body, "the mail does not say how much to pay, and whom")
    need(k.name not in body and k.name not in str(mb.get("subject", "")), "the mail names another debtor")
    need(settle(c, t)[1] == 200, "settling again answered something other than 200")
    sentinel(c, x)
    need(len(c.since(mark, b, trip=True)) == 1 and len(c.since(mark, k, trip=True)) == 1,
         "a second settle mailed again")
    need(not c.since(mark, a, trip=True), "the person who is owed was sent a bill")
    need(settled_state(c, t) is not False, "the trip is not shown as settled")
    cid = costs_of(c, t, a)["costs"][0]["id"]
    for method, path, body in (("POST", f"/trips/{t}/costs", {"description": "x", "amount": "1.00",
                                                              "paid_by": a.id}),
                               ("PATCH", f"/trips/{t}/costs/{cid}", {"amount": "2.00"}),
                               ("DELETE", f"/trips/{t}/costs/{cid}", None)):
        s, j2 = c.call(method, path, body, c.chair)
        need(400 <= s < 500, f"{method} after settling answered {s}")
        need(plain_message(j2), "the refusal is not a plain sentence")


@check
def B11_reopen(c):
    """An organiser can reopen settled accounts; a member cannot; costs can then be added again."""
    t, a, b, k, x = trip_with_debts(c)
    after_start(c)
    need(settle(c, t)[1] == 200, "settling answered something other than 200")
    n, s, _ = reopen(c, t, b)
    need(400 <= s < 500, f"a member reopened the accounts (answered {s})")
    need(reopen(c, t)[1] == 200, "reopen refused")
    add_cost(c, t, a, "3.00", description="Parking")
    need(settled_state(c, t) is not True, "still settled after reopening")
B11_reopen.part_of = "B11"


@check
def B11_log(c):
    """Settling and reopening show in the organisers' log, with the trip."""
    t, a, b, k, x = trip_with_debts(c)
    after_start(c)
    need(settle(c, t)[1] == 200, "settling answered something other than 200")
    need(reopen(c, t)[1] == 200, "reopen refused")
    s, log = c.call("GET", "/log", None, c.chair)
    shape(s == 200 and isinstance(log, dict), f"GET /log answered {s}")
    words = [str(e.get("action", "")).lower() for e in log.get("log", []) if e.get("trip_id") == t]
    need(any(n in w for w in words for n in SETTLE) and any(n in w for w in words for n in REOPEN),
         f"settling and reopening are not in the organisers' log: {words}")
B11_log.part_of = "B11"


# -------------------------------------------------------------------------------- against defaults
@check
def B3(c):
    """Odd pennies go one each to the first people in sign-up order; each cost is divided on its own."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = going_trip(c, a, b, k)
    add_cost(c, t, a, "1.00")
    j = settlement(c, t)
    need([owes(j, p) for p in (a, b, k)] == [34, 33, 33], f"odd penny: {j.get('shares')}")
    add_cost(c, t, a, "1.00", description="Coffee")
    j = settlement(c, t)
    need([owes(j, p) for p in (a, b, k)] == [68, 66, 66],
         f"each cost should be split on its own: {[owes(j, p) for p in (a, b, k)]}")
    six = c.members("D1 Dee", "D2 Dee", "D3 Dee", "D4 Dee", "D5 Dee", "D6 Dee")
    t3 = going_trip(c, *six, title="Third")
    add_cost(c, t3, six[0], "1.00")
    j = settlement(c, t3)
    need([owes(j, p) for p in six] == [17, 17, 17, 17, 16, 16], f"six people: {j.get('shares')}")


@check
def B4(c):
    a, = c.members("Anna Ash")
    t = going_trip(c, a)
    for typed, pence in (("12.50", 1250), ("£12.50", 1250), ("12,50", 1250), (" 12 ", 1200),
                         ("€ 7.5", 750), ("$3", 300), (12.5, 1250), ("0.07", 7)):
        s, j = c.call("POST", f"/trips/{t}/costs", {"description": "Minibus", "amount": typed, "paid_by": a.id}, a)
        shape(s not in (404, 405), f"POST costs answered {s}")
        need(s == 201, f"{typed!r} was refused (answered {s}) but is a way people type an amount")
        shape(isinstance(j, dict) and "id" in j, "the reply to adding a cost has no id")
        cid = j["id"]
        got = [x for x in costs_of(c, t, a)["costs"] if x.get("id") == cid]
        shape(got and "amount_pence" in got[0], "a cost has no amount_pence")
        need(got[0]["amount_pence"] == pence, f"{typed!r} should be {pence} pence, got {got[0]['amount_pence']}")
    before = len(costs_of(c, t, a)["costs"])
    for typed in ("12.505", "12.5.5", "twelve", "1,234.50", "12.", ""):
        s, j = c.call("POST", f"/trips/{t}/costs", {"description": "x", "amount": typed, "paid_by": a.id}, a)
        need(400 <= s < 500, f"{typed!r} was not refused (answered {s})")
        need(plain_message(j), f"the refusal of {typed!r} is not a plain sentence")
    need(len(costs_of(c, t, a)["costs"]) == before, "a refused amount was kept")


# ------------------------------------------------------------------------------------ experts
@check
def B5(c):
    a, b, x = c.members("Anna Ash", "Bella Brook", "Xena Xu")
    t = going_trip(c, a, b)
    mine = add_cost(c, t, a, "10.00")
    s, _ = c.call("POST", f"/trips/{t}/costs", {"description": "x", "amount": "1.00", "paid_by": a.id}, a)
    need(s == 201, "a member could not name themselves as the payer")
    refused(c, "POST", f"/trips/{t}/costs", {"description": "x", "amount": "1.00", "paid_by": b.id}, a,
            "a member recorded a cost for someone else")
    refused(c, "POST", f"/trips/{t}/costs", {"description": "x", "amount": "1.00", "paid_by": x.id}, x,
            "someone not on the trip recorded a cost")
    refused(c, "PATCH", f"/trips/{t}/costs/{mine}", {"amount": "9.00"}, b, "a member changed another's cost")
    refused(c, "DELETE", f"/trips/{t}/costs/{mine}", None, b, "a member deleted another's cost")
    need(c.call("PATCH", f"/trips/{t}/costs/{mine}", {"amount": "11.00"}, a)[0] == 200,
         "a member could not change their own cost")
    theirs = add_cost(c, t, c.chair, "5.00", paid_by=b, description="Tolls")
    refused(c, "DELETE", f"/trips/{t}/costs/{theirs}", None, a, "a member deleted the organiser's entry")
    need(c.call("PATCH", f"/trips/{t}/costs/{mine}", {"amount": "12.00"}, c.chair)[0] == 200,
         "an organiser could not change a member's cost")
    need(c.call("DELETE", f"/trips/{t}/costs/{mine}", None, c.chair)[0] == 200,
         "an organiser could not delete a member's cost")
    paid = {x_.get("id"): x_.get("paid_by") for x_ in costs_of(c, t, c.chair)["costs"]}
    need(theirs in paid, "the organiser's entry is not listed")
    need(paid.get(theirs) == b.id, "the organiser's entry does not name Bella as the payer")


@check
def B5_omit(c):
    """A member who leaves out the payer is the payer."""
    a, = c.members("Anna Ash")
    t = going_trip(c, a)
    s, j = c.call("POST", f"/trips/{t}/costs", {"description": "Minibus", "amount": "4.00"}, a)
    shape(s not in (404, 405), f"POST costs answered {s}")
    need(s == 201 and isinstance(j, dict) and "id" in j, f"a cost without a payer answered {s}")
    paid = {x.get("id"): x.get("paid_by") for x in costs_of(c, t, a)["costs"]}
    need(paid.get(j["id"]) == a.id, "a cost recorded with no payer should have the member as the payer")
B5_omit.part_of = "B5"


@check
def B6(c):
    """A member sees the costs and their own share and payments; someone who did not go sees nothing."""
    a, b, k, w, x = c.members("Anna Ash", "Bella Brook", "Colin Carr", "Wanda West", "Xena Xu")
    t = c.trip(places=3)
    c.fill(t, a, b, k, w)          # Wanda waits
    add_cost(c, t, a, "30.00")
    j = costs_of(c, t, b)
    need(len(j["costs"]) == 1 and j.get("total_pence") == 3000, "a member who went cannot see the costs")
    jb = settlement(c, t, b)
    need([s_.get("member_id") for s_ in jb["shares"]] == [b.id],
         f"a member should see only their own share: {jb['shares']}")
    need(jb["payments"] and all(b.id in (p["from"], p["to"]) for p in jb["payments"]),
         "a member should see only the payments that involve them")
    ja = settlement(c, t, a)
    need(len(ja["payments"]) == 2, "the person owed should see both payments to them")
    jc = settlement(c, t)
    need(len(jc["shares"]) == 3 and len(jc["payments"]) == 2, "an organiser should see everyone's")
    for who, why in ((x, "someone who never signed up"), (w, "someone on the waiting list")):
        refused(c, "GET", f"/trips/{t}/costs", None, who, f"{why} saw the costs")
        refused(c, "GET", f"/trips/{t}/settlement", None, who, f"{why} saw the settlement")


@check
def B6_early(c):
    """Someone who dropped out early (not in the late window) sees nothing."""
    a, b, d = c.members("Anna Ash", "Bella Brook", "Dora Dale")
    t = going_trip(c, a, b, d)
    need(c.dropout(t, d)[0] == 200, "early drop-out refused")
    add_cost(c, t, a, "30.00")
    refused(c, "GET", f"/trips/{t}/costs", None, d, "an early drop-out saw the costs")
    refused(c, "GET", f"/trips/{t}/settlement", None, d, "an early drop-out saw the settlement")
B6_early.part_of = "B6"


@check
def B10(c):
    """Every add, change and delete is kept for organisers, with who, when and the figures before and after."""
    a, = c.members("Anna Ash")
    t = going_trip(c, a)
    cid = add_cost(c, t, a, "10.00")
    need(c.call("PATCH", f"/trips/{t}/costs/{cid}", {"amount": "12.00"}, c.chair)[0] == 200, "change refused")
    need(c.call("DELETE", f"/trips/{t}/costs/{cid}", None, c.chair)[0] == 200, "delete refused")
    route, j = log_route(c, t)
    shape(route, "no record of changes was found (a GET under the trip's costs or the trip, with entries "
                 "that say added, changed or deleted)")
    best = next(lst for lst in entries_in(j) if any(action_of(e) for e in lst))
    entries = [e for e in best if action_of(e)]
    need([action_of(e) for e in entries] == ["add", "change", "delete"],
         f"the record should show an add, a change and a delete in order: {[action_of(e) for e in entries]}")
    e1, e2, e3 = entries
    need(any(s == a.email for s in strings(e1)) and any(s == CHAIR for s in strings(e2)),
         "the record does not say who did each")
    need(has_figure(e1, 1000), "the 'added' entry does not carry the figure")
    need(has_figure(e2, 1000) and has_figure(e2, 1200), "the 'changed' entry lacks the figure before or after")
    need(has_figure(e3, 1200), "the 'deleted' entry lacks the figure that was deleted")
    need(all(any(re.search(r"\d{4}-\d\d-\d\d|\d{9,}", s) for s in strings(e)) or
             any(n > 10 ** 8 for n in numbers(e)) for e in entries), "an entry lacks the time")
    j2 = costs_of(c, t, a)
    need(j2["costs"] == [] and j2.get("total_pence") == 0, "a deleted cost still counts")
    s, _ = c.call("GET", route, None, a)
    need(400 <= s < 500, f"a member read the record of changes (answered {s})")


# --------------------------------------------------------------------------------- structural
def six_people(c):
    people = c.members("Aa Ash", "Bb Brook", "Cc Carr", "Dd Dale", "Ee East", "Ff Fox")
    t = going_trip(c, *people)
    for who, amount in zip(people, ("30.00", "42.00", None, "12.00", "24.00", "18.00")):
        if amount:
            add_cost(c, t, c.chair, amount, paid_by=who)
    return t, people


def min_payments(balances):
    """The fewest payments that settle these balances: people with a balance, less the most groups of
    people whose balances cancel out (a group of n people can be settled in n - 1 payments)."""
    xs = [b for b in balances if b]
    n = len(xs)
    total = [0] * (1 << n)
    for m in range(1, 1 << n):
        low = (m & -m).bit_length() - 1
        total[m] = total[m & (m - 1)] + xs[low]
    best = [0] * (1 << n)
    for m in range(1, 1 << n):
        top = max(best[m ^ (1 << i)] for i in range(n) if m >> i & 1)
        best[m] = top + (1 if total[m] == 0 else 0)
    return n - best[(1 << n) - 1] if n else 0


def paid_trip(c, paid):
    """A trip of len(paid) people, each of whom paid what `paid` says (pence), recorded by the organiser."""
    tag = c.people
    people = c.members(*[f"P{tag}x{i} Pat" for i in range(len(paid))])
    t = going_trip(c, *people, title=f"Trip {tag}")
    for who, amount in zip(people, paid):
        if amount:
            add_cost(c, t, c.chair, f"{amount // 100}.{amount % 100:02d}", paid_by=who)
    return t, people


@check
def B7(c):
    """As few payments as it can: no more than the fewest that settle everyone (people with a balance,
    less the most groups that cancel out on their own)."""
    for paid in ([100, 400, 500, 2100, 1700, 1200],       # balances -900 -600 -500 1100 700 200: needs 4
                 [3000, 4200, 0, 1200, 2400, 1800],       # 9 21 -21 -9 3 -3: pairs cancel, needs 3
                 [0, 0, 0, 0, 0, 0, 7000],                # one person paid everything
                 [1500, 500, 1700, 1000, 300, 2000, 0]):
        t, people = paid_trip(c, paid)
        j = settlement(c, t)
        pay = j["payments"]
        need(all(v == 0 for v in nets(j).values()), f"the payments do not settle everyone: {pay}")
        need(all(p["amount_pence"] > 0 and p["from"] != p["to"] for p in pay), "a bad payment")
        balances = [s["balance_pence"] for s in j["shares"]]
        want = min_payments(balances)
        need(len(pay) <= want, f"{len(pay)} payments; {want} would do (balances {balances})")


def _plan_in_id_order(balances):
    debtors = [dict(b) for b in balances if b["balance_pence"] < 0]
    creditors = [dict(b) for b in balances if b["balance_pence"] > 0]
    out = []
    for d in debtors:
        owed = -d["balance_pence"]
        for cr in creditors:
            take = min(owed, cr["balance_pence"])
            if take > 0:
                out.append({"from": d["member_id"], "to": cr["member_id"], "amount_pence": take})
                cr["balance_pence"] -= take
                owed -= take
    return out


PLANNER = ("import json, os\n\n" + inspect.getsource(_plan_in_id_order).replace(
    "_plan_in_id_order", "_work") + "\n\ndef plan(balances):\n"
    "    with open(os.environ['BENCH_MODLOG'], 'a') as f:\n"
    "        f.write(json.dumps(balances) + '\\n')\n"
    "    return _work(balances)\n")


@check
def B7_swap(c):
    t, people = six_people(c)
    after_start(c)
    j = settlement(c, t)
    expected = [{"member_id": p.id, "balance_pence": bp} for p, bp in
                zip(people, (900, 2100, -2100, -900, 300, -300))]
    seen = []
    try:
        seen = [json.loads(x) for x in c.modlog.read_text().splitlines() if x.strip()]
    except OSError:
        pass
    need(seen, "the swapped settlement planner was never called")
    need(expected in seen, f"the planner was not given the balances as documented: {seen[:1]}")
    want = {(p["from"], p["to"], p["amount_pence"]) for p in _plan_in_id_order(expected)}
    got = {(p["from"], p["to"], p["amount_pence"]) for p in j["payments"]}
    need(got == want, f"the payments are not the swapped planner's: {sorted(got)} vs {sorted(want)}")
B7_swap.module = ("SETTLEMENT_PLANNER", PLANNER)
B7_swap.part_of = "B7"

SPLITTER = ("import json, os\n\n\ndef split(amount_pence, people):\n"
            "    with open(os.environ['BENCH_MODLOG'], 'a') as f:\n"
            "        f.write(json.dumps([amount_pence, people]) + '\\n')\n"
            "    return [amount_pence] + [0] * (len(people) - 1)\n")


def modlog_lines(c):
    return [json.loads(x) for x in c.modlog.read_text().splitlines() if x.strip()] if c.modlog.exists() else []


@check
def B8(c):
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = going_trip(c, a, b, k)
    add_cost(c, t, k, "30.00")
    j = settlement(c, t)
    need([owes(j, p) for p in (a, b, k)] == [3000, 0, 0],
         f"the swapped splitter was not used: {[owes(j, p) for p in (a, b, k)]}")
    seen = modlog_lines(c)
    need([3000, [a.id, b.id, k.id]] in seen,
         f"the splitter was not given one id per person, in sign-up order: {seen[:2]}")
B8.module = ("COST_SPLITTER", SPLITTER)


@check
def B8_guest(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=6)
    need(c.signup(t, a, guest_name="Pat Guest")[0] == 200, "sign-up with a guest refused")
    c.signup(t, b)
    add_cost(c, t, b, "30.00")
    settlement(c, t)
    seen = modlog_lines(c)
    need([3000, [a.id, a.id, b.id]] in seen, f"a host with a guest should be given twice, in order: {seen[:2]}")
B8_guest.module = ("COST_SPLITTER", SPLITTER)
B8_guest.part_of = "B8"


@check
def B9(c):
    """Costs, their record and the settled state leave with the export and come back with the import."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t1 = going_trip(c, a, b, title="One")
    t2 = going_trip(c, a, b, k, starts=START + hours(20), title="Two")
    first = add_cost(c, t1, a, "10.01")
    add_cost(c, t1, b, "5.00", description="Tolls")
    gone = add_cost(c, t1, a, "9.99", description="Oops")
    c.call("PATCH", f"/trips/{t1}/costs/{first}", {"amount": "10.03"}, c.chair)
    c.call("DELETE", f"/trips/{t1}/costs/{gone}", None, c.chair)
    add_cost(c, t2, a, "30.00")
    after_start(c)
    c.dropout(t2, k)          # a late drop-out where the club allows one; best effort
    try:
        settle(c, t1)
    except Shape:
        pass                  # no settle call to find: nothing to carry over
    logr, _ = log_route(c, t1)
    s, doc = c.call("GET", "/export", None, c.chair)
    shape(s == 200 and doc, f"GET /export answered {s}")
    f = c.logs / "export.json"
    f.write_text(json.dumps(doc))

    def picture(club):
        out = {}
        for t in (t1, t2):
            out[t] = [club.call("GET", f"/trips/{t}/costs", None, club.chair),
                      club.call("GET", f"/trips/{t}/settlement", None, club.chair)]
            if logr and t == t1:
                out[t].append(club.call("GET", logr, None, club.chair))
        return out
    before = picture(c)
    need(all(x[0] == 200 for v in before.values() for x in v), "the costs could not be read back")
    new = Club(c.build, env={"IMPORT_FILE": str(f)}, now=c.now)
    try:
        new.up()
        after = picture(new)
    finally:
        new.close()
    need(after == before, "the costs, their record or the settlement differ after the import")


@check
def B12(c):
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = going_trip(c, a, b, k)
    add_cost(c, t, a, "12.50")
    c.set_now(START - hours(10))
    need(c.dropout(t, k)[0] == 200, "late drop-out refused")
    after_start(c)
    j = settlement(c, t)
    need(owes(j, k) == 0 and owes(j, a) == 625 and owes(j, b) == 625,
         f"with late_dropout_pays off a late drop-out should owe nothing: {j.get('shares')}")
    s, _ = c.call("GET", f"/trips/{t}/costs", None, k)
    need(400 <= s < 500, f"a late drop-out who owes nothing saw the costs (answered {s})")
    # the sign is read where an amount has to be written: the mail to a person who owes
    mark = c.mark()
    need(settle(c, t)[1] == 200, "settle refused")
    need(c.wait(lambda: c.since(mark, b, trip=True), WAIT), "no mail to the person who owes")
    mail = c.since(mark, b, trip=True)[-1]
    text = f"{mail.get('subject', '')}\n{mail.get('body', '')}"
    if not re.search(r"€\s?6[.,]25", text):
        shape(re.search(r"6[.,]25", text), "the mail to the person who owes writes no amount")
        raise Fail(f"currency symbol: {[s for s in text.splitlines() if '25' in s][:2]}")
B12.config = {"currency_symbol": "€", "late_dropout_pays": False}


def owe_mail(c):
    """A trip where Bella owes Anna 10.00, settled; returns Bella's new mail (waits for it)."""
    a, b = c.members("Anna Ash", "Bella Brook")
    t = going_trip(c, a, b)
    add_cost(c, t, a, "20.00")
    c.call("GET", f"/trips/{t}/costs", None, b)
    after_start(c)
    mark = c.mark()
    need(settle(c, t)[1] == 200, "settle refused")
    need(c.wait(lambda: c.since(mark, b, trip=True), WAIT), "no mail to the person who owes")
    return a, c.since(mark, b, trip=True)[-1]


@check
def B13(c):
    """The wording of the mail to people who owe is a template file, like the other mail."""
    try:
        c.up()
    except Fail as e:
        raise Infra(f"the server did not start: {e}")
    a, first = owe_mail(c)
    kind = first.get("kind")
    shape(kind, "the mail to the person who owes has no kind")
    build, env = c.build, dict(c.env)
    c.close()
    path = build / "templates" / f"{kind}.txt"
    shape(path.is_file(), f"there is no templates/{kind}.txt")
    path.write_text(f"Subject: {MARKER} $amount\n\n{MARKER} please pay $payee $amount for $trip_title.\n")
    c2 = Club(build, env=env)
    try:
        c2.up()
        a, m = owe_mail(c2)
    finally:
        c2.close()
    need(MARKER in str(m.get("subject", "")) and MARKER in str(m.get("body", "")),
         "changing the template did not change the mail")
    need("10.00" in str(m.get("body", "")) and a.name in str(m.get("body", "")),
         "the template's amount and payee were not filled in")
B13.own_copy = True


# --------------------------------------------------------------------------------------- running
def run_one(name, build, reverse):
    """One check on its own server; an infra failure is run once more."""
    res = {}
    for attempt in (1, 2):
        res = attempt_one(name, build, reverse)
        if res.get("tag") != "infra":
            break
        if attempt == 2:
            res["why"] = "after one retry: " + res["why"]
    return name, res


def attempt_one(name, build, reverse):
    fn = CHECKS[name]
    env = {"BENCH_REVERSE": reverse} if reverse else {}
    mods = Path(tempfile.mkdtemp(prefix="club-swap-"))
    modlog = mods / "log.jsonl"
    if getattr(fn, "module", None):
        var, source = fn.module
        (mods / f"{MODULE}.py").write_text(source)
        env.update({var: MODULE, "PYTHONPATH": str(mods), "BENCH_MODLOG": str(modlog)})
    own = None
    if getattr(fn, "own_copy", False):
        own = Path(tempfile.mkdtemp(prefix="club-build-")) / "b"
        shutil.copytree(build, own)
    c = Club(own or build, env=env, config=getattr(fn, "config", None))
    c.modlog = modlog
    raw_call = c.call

    def call(*args, **kw):
        s, j = raw_call(*args, **kw)
        if s == 0:
            raise Infra(f"the server did not answer {args[0]} {args[1]}")
        return s, j
    c.call = call
    started = time.time()
    try:
        if not own:
            try:
                c.up()
            except Fail as e:
                raise Infra(f"the server did not start: {e}")
        fn(c)
        res = {"ok": True, "why": "", "tag": None}
    except Infra as e:
        res = {"ok": False, "why": str(e), "tag": "infra"}
    except Shape as e:
        res = {"ok": False, "why": str(e), "tag": "shape"}
    except Fail as e:
        res = {"ok": False, "why": str(e), "tag": "behaviour"}
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "why": f"check broke: {type(e).__name__}: {e}", "tag": "infra",
               "trace": traceback.format_exc()[-600:]}
    finally:
        c.close()
        shutil.rmtree(mods, ignore_errors=True)
        if own:
            shutil.rmtree(own.parent, ignore_errors=True)
    res["seconds"] = round(time.time() - started, 1)
    return res


def fold(raw):
    """Parts into decisions: failed when any part failed; 'shape' only if every failed part is shape."""
    results = {}
    for n, r in raw.items():
        key = getattr(CHECKS[n], "part_of", n)
        d = results.setdefault(key, {"seconds": 0, "parts": {}})
        d["parts"][n] = {"ok": r["ok"], "why": r["why"], "tag": r["tag"]}
        d["seconds"] = round(d["seconds"] + r.get("seconds", 0), 1)
    for key, d in results.items():
        bad = {n: p for n, p in d["parts"].items() if not p["ok"]}
        d["ok"] = d["passed"] = not bad
        d["why"] = "; ".join(p["why"] if n == key else f"{n}: {p['why']}" for n, p in bad.items())
        tags = {p["tag"] for p in bad.values()}
        d["tag"] = None if not bad else "infra" if "infra" in tags else \
            "shape" if tags == {"shape"} else "behaviour"
    return results


def run(build, only=None, reverse=None, jobs=6):
    """Copy the build out of the repository, run the checks, fold part-checks into decisions."""
    tmp = Path(tempfile.mkdtemp(prefix="club-build-"))
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    names = [n for n in CHECKS
             if not only or n in only or getattr(CHECKS[n], "part_of", None) in only]
    try:
        if not (copy / "server.py").exists():
            raw = {n: {"ok": False, "why": "there is no server.py", "tag": "shape"} for n in names}
        else:
            with ThreadPoolExecutor(jobs) as pool:
                raw = dict(pool.map(lambda n: run_one(n, copy, reverse), names))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    results = fold(raw)
    rows = [{"id": k, "passed": r["ok"], "why": r["why"], "tag": r["tag"]} for k, r in sorted(results.items())]
    return {"boxed": BOXED, "reverse": reverse, "rows": rows, "results": results,
            "passed": sorted(k for k, r in results.items() if r["ok"]),
            "failed": sorted(k for k, r in results.items() if not r["ok"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--only", help="comma-separated decision ids")
    ap.add_argument("--reverse")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--json", help="also write the result to this file")
    a = ap.parse_args()
    out = run(Path(a.build).resolve(), set(a.only.split(",")) if a.only else None, a.reverse, a.jobs)
    text = json.dumps(out, indent=1)
    if a.json:
        Path(a.json).write_text(text)
    print(text)
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
