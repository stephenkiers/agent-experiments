"""Checks for tickets 51 to 55: the order of the waiting list, late drop-outs who pay a part, walks for
people with experience, stars for a trip, and trips of several days, one at a time. Tickets 51, 52 and 53
each rest on a standing rule, whose old places are tested by the retention checks r and s. Those use calls
of tickets 31 to 49, so on the tree after ticket 30 they fail because those calls are not there yet."""
import json
import re
from datetime import datetime

from lib import *  # noqa: F401,F403

H51_BISHKEK, H51_ROATAN = "Asia/Bishkek", "America/Tegucigalpa"
H51_MAY = at(2027, 5, 1, 3)    # 1 May in Bishkek and London, 30 April in Roatan


# ------------------------------------------------------------------------------------- helpers
def h51_done(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h51_no(reply, status, what):
    """A refusal with exactly this status, and a message unless it is a 403 or 404. Returns the message."""
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    m = j.get("message") if isinstance(j, dict) else None
    if status not in (403, 404):
        need(isinstance(m, str) and m.strip(), f"{what}: the refusal has no message")
    return m or ""


def h51_time(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def h51_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h51_rows(j, key, what):
    rows = j.get(key)
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), f"{what} has no list `{key}`")
    return rows


def h51_trip(c, places=6, title="Ridge walk", starts=START, **more):
    body = {"title": title, "starts_at": iso(starts), "places": places, **more}
    j = h51_done(c.call("POST", "/trips", body, c.chair), f"creating a trip with {sorted(more)}", 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def h51_patch(c, t, what, **body):
    h51_done(c.call("PATCH", f"/trips/{t}", body, c.chair), what)


def h51_book(c, t, who, status="going", by=None, **body):
    if by is not None:
        body["member_id"] = who.id
    j = h51_done(c.signup(t, by or who, **body), f"signing up {who}")
    need(j.get("status") == status, f"{who} signed up and is {j.get('status')!r}, not {status!r}")
    return j


def h51_out(c, t, who):
    h51_done(c.dropout(t, who), f"{who} dropping out")


def h51_do(c, t, word, body=None):
    h51_done(c.call("POST", f"/trips/{t}/{word}", body or {}, c.chair), f"POST /trips/{{id}}/{word}")


def h51_listed(c, who, query=""):
    return h51_rows(h51_done(c.call("GET", "/trips" + query, None, who), f"GET /trips{query}"), "trips", "GET /trips")


def h51_seen(c, t, who):
    """The trip for this reader in GET /trips/{id} and in GET /trips (with past=1, so started ones too)."""
    row = next((x for x in h51_listed(c, who, "?past=1") if x.get("id") == t), None)
    need(row is not None, "GET /trips?past=1 does not list the trip")
    return (("GET /trips/{id}", c.view(t, who)), ("GET /trips", row))


def h51_shows(c, t, who, when, **want):
    for where, row in h51_seen(c, t, who):
        for key, value in want.items():
            need(key in row, f"{where} has no `{key}`")
            need(row[key] == value and type(row[key]) is type(value),
                 f"{when}: {where} shows {who} {key} {row[key]!r}, not {value!r}")


def h51_mine(c, t, who, query=""):
    """The caller's entry in GET /me/trips, or None."""
    j = h51_done(c.call("GET", "/me/trips" + query, None, who), f"GET /me/trips{query}")
    return next((e for e in h51_rows(j, "trips", "GET /me/trips") if e.get("id") == t), None)


def h51_stand(c, t, who):
    row = h51_mine(c, t, who)
    need(row is not None, f"GET /me/trips does not list the trip for {who}")
    return row.get("status"), row.get("position")


def h51_ids(*people):
    return [p.id for p in people]


def h51_zone(c, who, zone):
    h51_done(c.call("PATCH", "/me", {"timezone": zone}, who), "setting a time zone")


def h51_log(c):
    return h51_rows(h51_done(c.call("GET", "/log", None, c.chair), "GET /log"), "log", "GET /log")


def h51_logged(c, before, want, what):
    """The rule of ticket 31. want: the `member` and `trip_id` of the one new entry, or None for no entry."""
    fresh = h51_log(c)
    for e in before:
        if e in fresh:
            fresh.remove(e)
    if want is None:
        need(not fresh, f"{what} added {len(fresh)} entries to GET /log, not none")
        return
    need(len(fresh) == 1, f"{what} added {len(fresh)} entries to GET /log, not one")
    e = fresh[0]
    need(str(e.get("by")).lower() == CHAIR and "member" in e and (e["member"], e.get("trip_id")) == want,
         f"the log entry for {what} has by {e.get('by')!r}, member {e.get('member')!r}, trip_id "
         f"{e.get('trip_id')!r}, not the organiser and {want}")
    need(e.get("at") and isinstance(e.get("action"), str) and e["action"].strip(),
         f"the log entry for {what} has no at or no action")


def h51_config(c, **values):
    """Start the server again with these settings."""
    c.kill()
    (c.data / "config.json").write_text(json.dumps(values))
    c.up()


def h51_bad_setting(c, key, *values):
    """Each value stops the server with one plain line. The server is down afterwards."""
    for value in values:
        c.kill()
        (c.data / "config.json").write_text(json.dumps({key: value}))
        need(not c.start(wait=8), f"the server started with {key} {value!r}")
        out = [x for x in c.output().splitlines() if x.strip()]
        need(len(out) == 1 and "Traceback" not in out[0], f"{key} {value!r} did not stop the server with one plain line")


def h51_with_export(c, doc, fn):
    d = reloaded(c, doc)
    try:
        fn(d)
    finally:
        d.close()


# the waiting list
def h51_order(c, t, *people, by=None):
    return c.call("PUT", f"/trips/{t}/waiting", {"member_ids": h51_ids(*people)}, by or c.chair)


def h51_reorder(c, t, *people):
    h51_done(h51_order(c, t, *people), "PUT /trips/{id}/waiting")


def h51_list(c, t):
    j = h51_done(c.call("GET", f"/trips/{t}/waiting", None, c.chair), "GET /trips/{id}/waiting")
    rows = h51_rows(j, "waiting", "GET /trips/{id}/waiting")
    for r in rows:
        for key in ("member_id", "name", "guest_name", "since", "offered"):
            need(key in r, f"an entry of GET /trips/{{id}}/waiting has no `{key}`")
    return rows


def h51_since(c, t, want, when):
    """want: [(person, time or None)] in order."""
    got = [(r["member_id"], r["since"] and h51_time(r["since"])) for r in h51_list(c, t)]
    need(got == [(p.id, m) for p, m in want],
         f"{when}: GET waiting has {[(i, m and iso(m)) for i, m in got]}, not {[(p.id, m and iso(m)) for p, m in want]}")


def h51_offered(c, t):
    return [r["member_id"] for r in h51_list(c, t) if r["offered"] is True]


# money
def h51_cost(c, t, amount, paid_by, **more):
    body = {"description": "Hut", "amount": amount, "paid_by": paid_by.id, **more}
    return h51_done(c.call("POST", f"/trips/{t}/costs", body, c.chair), "recording a cost", 201).get("id")


def h51_shares(c, t, who=None):
    j = h51_done(c.call("GET", f"/trips/{t}/settlement", None, who or c.chair), "GET /trips/{id}/settlement")
    return {s.get("member_id"): s for s in h51_rows(j, "shares", "GET /trips/{id}/settlement")}


def h51_owes(c, t, when, **more):
    """more: name=(person, pence, late_dropout). Exactly these people owe something."""
    shares = h51_shares(c, t)
    got = {i: s.get("owes_pence") for i, s in shares.items() if s.get("owes_pence")}
    want = {p.id: n for p, n, _ in more.values()}
    need(got == want, f"{when}: the settlement has {got} (member: owes_pence), not {want}")
    for p, _, late in more.values():
        need("late_dropout" in shares[p.id], "an entry in `shares` has no `late_dropout`")
        need(shares[p.id]["late_dropout"] is late,
             f"{when}: late_dropout of {p} is {shares[p.id]['late_dropout']!r}, not {late}")


# feedback
def h51_stars(c, t, who, stars, comment=None):
    body = {"stars": stars} if comment is None else {"stars": stars, "comment": comment}
    return c.call("PUT", f"/trips/{t}/feedback", body, who)


def h51_rate(c, t, who, stars, comment=None):
    h51_done(h51_stars(c, t, who, stars, comment), f"PUT /trips/{{id}}/feedback by {who}")


def h51_feedback(c, t, who):
    j = h51_done(c.call("GET", f"/trips/{t}/feedback", None, who), f"GET /trips/{{id}}/feedback for {who}")
    need("count" in j and "average" in j, "GET /trips/{id}/feedback has no count or average")
    return j


def h51_own(j, stars, comment, when):
    mine = j.get("mine")
    need(isinstance(mine, dict) and (mine.get("stars"), mine.get("comment")) == (stars, comment),
         f"{when}: `mine` is {str(mine)[:80]}, not {stars} stars and the comment sent")


def h51_figures(c, t, who, count, average, when):
    j = h51_feedback(c, t, who)
    need((j["count"], j["average"]) == (count, average),
         f"{when}: {who} sees count {j['count']!r} and average {j['average']!r}, not {count} and {average}")
    return j


def h51_history_stars(c, t, who):
    j = h51_done(c.call("GET", "/me/history", None, who), "GET /me/history")
    row = next((e for e in h51_rows(j, "trips", "GET /me/history") if e.get("id") == t), None)
    need(row is not None, f"GET /me/history does not list the trip for {who}")
    need("stars" in row, "an entry in GET /me/history has no `stars`")
    return row["stars"]


def h51_register(c, t, **body):
    h51_done(c.call("PUT", f"/trips/{t}/register", body, c.chair), "PUT /trips/{id}/register")


# --------------------------------------------------------------- 51 the order of the waiting list
@check(51, "a")
def t51a_a_new_order_holds_everywhere(c):
    a, b, d, e, f = c.members("Anna Ash", "Bo King", "Dora Dale", "Evan East", "Fay Ford")
    t = h51_trip(c, places=1)
    h51_book(c, t, a)
    h51_book(c, t, b, "waiting")
    h51_book(c, t, d, "waiting", guest_name="Tom Thorn")
    h51_book(c, t, e, "waiting")
    before, mark = h51_log(c), c.mark()
    h51_reorder(c, t, e, d, b)
    h51_logged(c, before, (None, t), "a new order of the waiting list")   # the rule of ticket 31
    need(c.waiting(t) == h51_ids(e, d, b), "`waiting` on GET /trips/{id} is not in the new order")
    for n, p in enumerate((e, d, b), 1):
        need(h51_stand(c, t, p) == ("waiting", n), f"{p} should be number {n}, GET /me/trips has {h51_stand(c, t, p)}")
    rows = h51_list(c, t)
    need([(r["member_id"], r["name"], r["guest_name"]) for r in rows]
         == [(e.id, "Evan East", None), (d.id, "Dora Dale", "Tom Thorn"), (b.id, "Bo King", None)],
         "GET /trips/{id}/waiting does not have the people, names and guests in the new order")
    need(h51_offered(c, t) == [], "`offered` is true on a full trip")

    before = h51_log(c)
    h51_reorder(c, t, e, d, b)
    h51_logged(c, before, None, "sending the order the list already has")
    need(h51_book(c, t, f, "waiting").get("position") == 4, "somebody who signs up later is not at the end")
    c.quiet(2)
    need(not c.since(mark, trip=True), "somebody was mailed because the order changed")

    # who comes first when a place comes free: Evan, who signed up last of the three
    h51_out(c, t, a)
    need(c.wait(lambda: c.going(t) == [e.id]), "a free place did not go to the first in the new order")
    need(c.waiting(t) == h51_ids(d, b, f), "the others did not keep the new order")


@check(51, "b", tags=("export",))
def t51b_who_may_what_is_refused_and_since(c):
    a, b, d, e = c.members("Anna Ash", "Bo King", "Dora Dale", "Evan East")
    t = h51_trip(c, places=1)
    h51_book(c, t, a)
    joined = {}
    for n, p in enumerate((b, d, e)):
        c.set_now(T0 + hours(n))
        h51_book(c, t, p, "waiting")
        joined[p] = T0 + hours(n)
    h51_reorder(c, t, e, b, d)
    now = [(p, joined[p]) for p in (e, b, d)]
    h51_since(c, t, now, "after a new order")

    h51_no(h51_order(c, t, b, d, e, by=b), 403, "a member changing the order")
    h51_no(c.call("GET", f"/trips/{t}/waiting", None, b), 403, "a member reading the list")
    for what, people in (("somebody left out", (b, d)), ("somebody twice", (b, d, e, b)),
                         ("somebody who is going", (a, b, d, e)), ("somebody twice and one left out", (b, d, d))):
        h51_no(h51_order(c, t, *people), 409, f"an order with {what}")
    for bad in ({}, {"member_ids": "all"}, {"member_ids": None}, {"member_ids": [str(p.id) for p in (b, d, e)]},
                {"member_ids": [b.id, d.id, e.id + 0.5]}):
        h51_no(c.call("PUT", f"/trips/{t}/waiting", bad, c.chair), 400, f"the body {bad}")
    h51_no(h51_order(c, 99999, b), 404, "a trip that does not exist")
    h51_since(c, t, now, "after calls that were refused")

    c.set_now(T0 + hours(5))
    h51_do(c, t, "cancel")
    h51_no(h51_order(c, t, b, d, e), 409, "a new order on a cancelled trip")
    c.set_now(T0 + hours(6))
    h51_do(c, t, "restore")
    h51_since(c, t, now, "after cancelling and restoring")

    c.set_now(T0 + hours(7))
    h51_out(c, t, e)
    c.set_now(T0 + hours(8))
    h51_book(c, t, e, "waiting")
    now = [(b, joined[b]), (d, joined[d]), (e, T0 + hours(8))]
    h51_since(c, t, now, "after somebody left the waiting list and came back")

    h51_with_export(c, export(c), lambda x: h51_since(x, t, now, "after export and import"))
    old = old_export()
    was = next(x for x in old["trips"] if x["id"] == 1)["waiting"]

    def loaded(x):
        got = [(r["member_id"], r["since"]) for r in h51_list(x, 1)]
        need(got == [(w["member_id"], None) for w in was], f"an older export gives the waiting list {got}")
    h51_with_export(c, old, loaded)

    c.set_now(START + minutes(1))
    h51_no(h51_order(c, t, e, d, b), 409, "a new order on a trip that has started")


@check(51, "c")
def t51c_a_place_held_for_someone(c):
    """One place free and only members with a guest waiting: it is held for each in turn (mail `claim`)."""
    x, y, p, q, r = c.members("Xena Cross", "Yan Young", "Pia Pond", "Quin Quay", "Rob Reed")

    def claims(who=None):
        return sorted(str(m.get("to")).lower() for m in c.since(mark, who, "claim"))

    def full_trip(title, starts):
        t = h51_trip(c, places=2, title=title, starts=starts)
        c.fill(t, x, y)
        for n, who in enumerate((p, q, r)):
            h51_book(c, t, who, "waiting", guest_name=f"Guest {'ABC'[n]}")
        return t

    t = full_trip("Ridge walk", START + days(10))
    h51_reorder(c, t, p, q, r)
    mark = c.mark()
    h51_out(c, t, y)
    need(c.wait(lambda: claims()), "one place free and only pairs waiting: nobody got a `claim`")
    need(claims() == [p.email] and h51_offered(c, t) == [p.id], "the place is not held for the first in line alone")
    h51_reorder(c, t, r, q, p)
    c.quiet(2)
    need(claims() == [p.email], "a new order sent another `claim` while the place was held")
    need(h51_offered(c, t) == [p.id], "after a new order the place is no longer held for the one who was asked")

    # it runs out (how long that takes is not in any ticket): then the new order decides
    def runs_out(who):
        for _ in range(8):
            c.set_now(c.now + hours(24))
            if c.wait(lambda: claims(who), 3):
                return
        raise Fail(f"nobody took the place, and {who}, next in the new order, was never asked")
    runs_out(r)
    need(claims() == sorted([p.email, r.email]), f"the place went to {claims()}, not on to the first in the new order")
    need(h51_offered(c, t) == [r.id], "`offered` is not true for just the one the place is held for now")
    runs_out(q)
    for _ in range(2):
        c.set_now(c.now + hours(24))
        c.quiet(2)
    need(claims() == sorted([p.email, q.email, r.email]),
         f"somebody was asked twice for the same place: {claims()}")

    # somebody it is held for can take it though they are now last
    t2 = full_trip("River walk", c.now + days(12))
    h51_out(c, t2, y)
    need(h51_offered(c, t2) == [p.id], "the place is not held for the first in line")
    h51_reorder(c, t2, r, q, p)
    need(h51_done(c.accept(t2, p), "accepting a held place after a new order").get("status") == "going",
         "accepting a held place did not answer going")
    need(c.going(t2) == h51_ids(x, p) and c.waiting(t2) == h51_ids(r, q), "the place held was not theirs to take")

    # in the last hours everyone waiting may accept
    c.set_now(START + days(10) - hours(5))
    need(c.wait(lambda: set(h51_offered(c, t)) == {p.id, q.id, r.id}, 4),
         "in the last hours a free place is not `offered` to everyone waiting")


@check(51, "r")
def t51r_the_log_for_a_leader_and_a_deposit(c):
    """The rule of ticket 31, in tickets 31 and 42."""
    a, b = c.members("Anna Ash", "Bo King")
    t = h51_trip(c, deposit="20.00")
    c.fill(t, a, b)
    before = h51_log(c)
    h51_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": a.id}, c.chair), "naming a leader")
    h51_logged(c, before, (a.email, t), "naming a leader")
    before = h51_log(c)
    h51_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": a.id}, c.chair), "naming the present leader")
    h51_logged(c, before, None, "naming the present leader")
    h51_done(c.call("POST", f"/trips/{t}/deposits", {"member_id": b.id, "held_by": a.id}, c.chair), "recording a deposit")
    h51_logged(c, before, (b.email, t), "recording a deposit")


@check(51, "s", until=65)
def t51s_the_log_for_kit(c):
    """The rule of ticket 31, in ticket 36: what members do for themselves is not logged (until 65)."""
    a, b = c.members("Anna Ash", "Bo King")
    t = h51_trip(c, kit=[{"name": "helmet", "count": 3}])
    c.fill(t, a, b)
    before = h51_log(c)
    h51_done(c.call("POST", f"/trips/{t}/kit/take", {"name": "helmet", "count": 1}, a), "taking a helmet")
    h51_logged(c, before, None, "a member taking kit for themselves")
    h51_done(c.call("POST", f"/trips/{t}/kit/take", {"name": "helmet", "count": 1, "member_id": b.id}, c.chair),
             "an organiser taking a helmet for a member")
    h51_logged(c, before, (b.email, t), "an organiser taking kit for a member")


# ------------------------------------------------------------------ 52 late drop-outs pay a part
@check(52, "a", config={"late_dropout_percent": 50})
def t52a_a_part_and_the_rest_shared(c):
    a, b, d, e = c.members("Ann Ash", "Bo King", "Cy Cole", "Dee Dale")
    t, t2 = h51_trip(c), h51_trip(c, places=10, title="Hut weekend")
    c.fill(t, a, b, d)
    h51_cost(c, t, "9.00", a)
    h51_book(c, t2, a, guest_name="Tom Thorn")
    c.fill(t2, b, d)
    h51_book(c, t2, e, guest_name="Una Unwin")
    h51_cost(c, t2, "12.00", a)
    h51_owes(c, t, "nobody has dropped out", a=(a, 300, False), b=(b, 300, False), d=(d, 300, False))

    c.set_now(START - hours(10))
    for trip, who in ((t, d), (t2, d), (t2, e)):
        h51_out(c, trip, who)
    # the ticket's own example
    h51_owes(c, t, "900 pence, one of three dropped out late", a=(a, 375, False), b=(b, 375, False), d=(d, 150, True))
    s = h51_shares(c, t)
    need([(s[p.id].get("paid_pence"), s[p.id].get("balance_pence")) for p in (a, b, d)]
         == [(900, 525), (0, -375), (0, -150)], "paid_pence and balance_pence do not go with what each now owes")
    # six people at 200 each: Cy 100, Dee with a guest 200; the other 900 by Ann, her guest and Bo
    h51_owes(c, t2, "1200 pence, guests on both sides, two late drop-outs", a=(a, 600, False), b=(b, 300, False),
             d=(d, 100, True), e=(e, 200, True))


@check(52, "b", config={"late_dropout_percent": 50})
def t52b_rounding_nothing_and_nobody_going(c):
    a, b, d, e = c.members("Ann Ash", "Bo King", "Cy Cole", "Dee Dale")
    t, t2 = h51_trip(c), h51_trip(c, title="River walk")
    c.fill(t, a, b, d, e)
    c.fill(t2, a, b)
    h51_cost(c, t, "10.00", a)
    h51_cost(c, t2, "10.00", a)
    c.set_now(START - hours(25))
    h51_out(c, t, e)     # an hour too early to be a late drop-out
    c.set_now(START - hours(10))
    h51_out(c, t, d)
    h51_out(c, t2, a)
    h51_out(c, t2, b)
    # the rule of ticket 05: half of 333 is 166.5, an exact half penny is rounded down
    h51_owes(c, t, "50 percent of 333 pence", a=(a, 417, False), b=(b, 417, False), d=(d, 166, True))
    h51_cost(c, t, "10.00", a)
    h51_owes(c, t, "each of two costs worked out by itself", a=(a, 834, False), b=(b, 834, False), d=(d, 332, True))
    h51_owes(c, t2, "nobody at all is going", a=(a, 500, True), b=(b, 500, True))

    h51_config(c, late_dropout_percent=0)
    h51_owes(c, t, "at 0 percent", a=(a, 1000, False), b=(b, 1000, False))
    need(d.id not in h51_shares(c, t), "at 0 percent a late drop-out who owes and has paid nothing is in `shares`")
    h51_owes(c, t2, "nobody at all is going, at 0 percent", a=(a, 500, True), b=(b, 500, True))
    # they may still see the costs and their own part
    h51_done(c.call("GET", f"/trips/{t}/costs", None, d), "a late drop-out reading the costs at 0 percent")
    h51_shares(c, t, d)
    h51_cost(c, t, "6.00", d)
    row = h51_shares(c, t).get(d.id)
    need(row and (row.get("owes_pence"), row.get("paid_pence")) == (0, 600),
         f"at 0 percent a late drop-out who paid 600 pence has the share {row}")

    h51_config(c, late_dropout_percent=50, late_dropout_pays=False)
    h51_owes(c, t, "late_dropout_pays false", a=(a, 1300, False), b=(b, 1300, False))


@check(52, "c")
def t52c_what_it_leaves_alone(c):
    a, b, d = c.members("Ann Ash", "Bo King", "Cy Cole")
    t = h51_trip(c)
    c.fill(t, a, b, d)
    h51_cost(c, t, "10.00", a, split=[{"member_id": a.id, "percent": 70}, {"member_id": d.id, "percent": 30}])
    h51_cost(c, t, "10.00", a, shared_by=h51_ids(a, d))
    h51_cost(c, t, "9.00", a)
    c.set_now(START - hours(10))
    h51_out(c, t, d)
    # split 700 and 300, shared_by 500 and 500, whatever the setting is; only the 900 pence change
    whole = dict(a=(a, 1500, False), b=(b, 300, False), d=(d, 1100, True))
    part = dict(a=(a, 1575, False), b=(b, 375, False), d=(d, 950, True))
    h51_owes(c, t, "without the setting", **whole)
    h51_config(c, late_dropout_percent=50)
    h51_owes(c, t, "a split and a shared_by at 50 percent", **part)

    h51_book(c, t, d)
    h51_owes(c, t, "somebody dropped out late and is going again", a=(a, 1500, False), b=(b, 300, False),
             d=(d, 1100, False))
    h51_out(c, t, d)
    h51_owes(c, t, "dropped out late once more", **part)

    c.set_now(START + hours(9))
    h51_do(c, t, "settle")
    h51_config(c, late_dropout_percent=100)
    h51_owes(c, t, "settled at 50 percent, then the setting was changed", **part)
    h51_do(c, t, "reopen")
    h51_do(c, t, "settle")
    h51_owes(c, t, "reopened and settled again at 100 percent", **whole)
    h51_bad_setting(c, "late_dropout_percent", -1, 101, 50.5, "50", None)


@check(52, "r", config={"late_dropout_percent": 50})
def t52r_a_split_is_rounded_as_before(c):
    """Ticket 21 with the rule of ticket 05; first a late drop-out, who shows that the setting is in force."""
    a, b, d = c.members("Ann Ash", "Bo King", "Cy Cole")
    t, t2 = h51_trip(c), h51_trip(c, title="River walk")
    c.fill(t, a, b, d)
    c.fill(t2, a, b, d)
    h51_cost(c, t, "9.00", a)
    h51_cost(c, t2, "10.01", d, split=[{"member_id": b.id, "percent": 50}, {"member_id": a.id, "percent": 50}])
    c.set_now(START - hours(10))
    h51_out(c, t, d)
    got = {i: s.get("owes_pence") for i, s in h51_shares(c, t).items()}
    need(got == {a.id: 375, b.id: 375, d.id: 150}, f"900 pence with a late drop-out at 50 percent: {got}")
    got = {i: s.get("owes_pence") for i, s in h51_shares(c, t2).items() if s.get("owes_pence")}
    need(got == {b.id: 501, a.id: 500}, f"1001 pence split 50 and 50, Bo named first: {got}, not 501 for Bo and 500")


@check(52, "s", config={"late_dropout_percent": 50, "mileage_rate": 0.45})
def t52s_other_sums_are_rounded_as_before(c):
    """The rule of ticket 05 in tickets 05 and 40: an exact half penny is rounded down."""
    a, b = c.members("Ann Ash", "Bo King")
    t = h51_trip(c)
    c.fill(t, a, b)
    cost = h51_done(c.call("POST", f"/trips/{t}/costs", {"description": "Boat", "foreign_amount": "25.00",
                           "currency": "HNL", "rate": "0.0302", "paid_by": a.id}, c.chair), "a cost in lempira", 201).get("id")
    car = h51_done(c.call("POST", f"/trips/{t}/cars", {"seats": 3, "from": "Station", "leaves_at": iso(START - hours(1))}, a),
                   "offering a lift", 201).get("id")
    fuel = h51_done(c.call("POST", f"/trips/{t}/cars/{car}/fuel", {"miles": 12.5}, a), "entering the miles").get("cost_id")
    j = h51_done(c.call("GET", f"/trips/{t}/costs", None, c.chair), "GET /trips/{id}/costs")
    got = {x.get("id"): x.get("amount_pence") for x in h51_rows(j, "costs", "GET /trips/{id}/costs")}
    need(got.get(cost) == 75, f"25 HNL at 0.0302 is {got.get(cost)} pence, not 75")
    need(got.get(fuel) == 562, f"12.5 miles at 0.45 is {got.get(fuel)} pence, not 562")


# ------------------------------------------------------------------------ 53 experience needed
def h51_walk(c, starts, *people, title="Old walk", **more):
    """A trip that these people are going on; it is a walk of theirs once the clock is past its start."""
    t = h51_trip(c, title=title, starts=starts, **more)
    c.fill(t, *people)
    return t


def h51_missing(c, t, who):
    v = c.view(t, who)
    need("walks_missing" in v, "GET /trips/{id} has no `walks_missing`")
    return v["walks_missing"]


@check(53, "a", now=at(2026, 12, 20, 12), tags=("wording",))
def t53a_too_few_walks(c):
    """Two walks in two different years. A member is refused; an organiser's sign-up is not."""
    a, b, d = c.members("Anna Ash", "Bo King", "Dora Dale")
    olive = c.member("Olive Oak", organiser=True)
    h51_walk(c, at(2026, 12, 28, 10), a)
    h51_walk(c, at(2027, 1, 5, 10), a)
    c.set_now(T0)
    plain = h51_trip(c, title="Stroll")
    for p in (a, b):
        h51_shows(c, plain, p, "nothing was set", needs_trips=0, needs_trips_grade=None, walks_missing=0)
    t = h51_trip(c, places=2, needs_trips=5)
    for p, n in ((a, 3), (b, 5), (olive, 5)):
        h51_shows(c, t, p, "5 walks are needed", needs_trips=5, needs_trips_grade=None, walks_missing=n)

    said = h51_no(c.signup(t, a), 409, "a member with 2 of 5 walks signing up")
    for n, word in ((5, "five"), (2, "two")):
        need(re.search(rf"\b({n}|{word})\b", said, re.I), f"the refusal does not say {n}: {said!r}")
    need(not c.going(t), "a member who was refused is going")
    h51_book(c, plain, a)
    h51_no(c.call("POST", f"/trips/{plain}/transfer", {"to": t}, a), 409, "changing to a trip that needs more walks")
    need(c.going(plain) == [a.id], "a change of trips that was refused lost the booking")

    # an organiser's doing: for a member, with a guest, and for themselves
    h51_book(c, t, b, by=c.chair, guest_name="Tom Thorn")
    h51_book(c, t, olive, "waiting")
    h51_no(c.signup(t, a), 409, "a member with too few walks who would only have to wait")
    need(c.waiting(t) == [olive.id], "a member who was refused is waiting")
    need(h51_missing(c, t, olive) == 5, "walks_missing is not the plain difference for an organiser who is booked")

    h51_patch(c, t, "needing 3 walks", needs_trips=3)
    h51_no(c.signup(t, a), 409, "a member one walk short")
    h51_patch(c, t, "needing 2 walks", needs_trips=2)
    h51_shows(c, t, a, "exactly enough walks", walks_missing=0)
    h51_book(c, t, a, "waiting")
    h51_no(c.signup(t, d), 409, "a member with no walks")


@check(53, "b")
def t53b_which_walks_count_and_for_me(c):
    a, b, w = c.members("Anna Ash", "Bo King", "Will West")
    first = T0 + days(1)
    for n, grade in enumerate(("easy", "moderate", None)):
        h51_walk(c, first + hours(n), a, **({"grade": grade} if grade else {}))
    hard = h51_walk(c, first + hours(4), a, b, grade="hard", places=2)
    h51_book(c, hard, w, "waiting")
    off = h51_walk(c, first + hours(5), a, b, w, grade="hard")
    h51_do(c, off, "cancel")
    other = h51_walk(c, first + hours(6), b, grade="hard")
    c.set_now(first + days(1))

    trips = {g: h51_trip(c, title=f"Needs {g}", needs_trips=9, needs_trips_grade=g)
             for g in (None, "easy", "moderate", "hard")}
    for g, n in ((None, 4), ("easy", 3), ("moderate", 2), ("hard", 1)):
        h51_shows(c, trips[g], a, f"{n} walks of grade {g} or harder", needs_trips_grade=g, walks_missing=9 - n)
    need(h51_missing(c, trips[None], w) == 9, "a walk somebody only waited for, or a cancelled one, was counted")

    # Bo has two hard walks, and is then marked absent on one
    t = h51_trip(c, title="Winter ridge", grade="hard", needs_trips=2, needs_trips_grade="hard")
    need(h51_missing(c, t, b) == 0, "two hard walks are not enough for a trip that needs two")
    h51_register(c, other, absent=[b.id])
    need(h51_missing(c, t, b) == 1, "somebody newly marked absent does not have one walk fewer")
    h51_no(c.signup(t, b), 409, "one walk and one marked absent, where two are needed")

    # for_me: not what they lack the walks for, unless they are booked on it
    easy = h51_trip(c, title="Stroll", grade="easy")
    open_hard = h51_trip(c, title="Open ridge", grade="hard", starts=START + days(1))
    booked = h51_trip(c, title="Booked ridge", grade="hard", needs_trips=9, starts=START + days(2))
    h51_book(c, booked, b, by=c.chair)
    j = h51_done(c.call("POST", "/trips", {"title": "Weekly", "starts_at": iso(START + days(3)), "places": 4,
                 "needs_trips": 3, "repeat": {"every_days": 7, "times": 2}}, c.chair), "trips that repeat", 201)
    week1, week2 = j["ids"]
    h51_book(c, week2, b, by=c.chair)

    def ids(query):
        return {x.get("id") for x in h51_listed(c, b, query)}
    for query, want in (("?for_me=1", {easy, open_hard, booked, week2}), ("?for_me=1&grade=hard", {open_hard, booked}),
                        (f"?for_me=1&series={week1}", {week2})):
        need(ids(query) == want, f"GET /trips{query} lists {sorted(ids(query))}, not {sorted(want)}")
    need({easy, hard, other} <= ids("?for_me=1&past=1") and t not in ids("?for_me=1&past=1"),
         "for_me=1 with past=1 does not list the trips that have started, or lists one they lack walks for")
    need({t, week1} <= ids(""), "GET /trips without for_me leaves trips out")

    h51_register(c, other, present=[b.id])
    need(h51_missing(c, t, b) == 0 and t in ids("?for_me=1"), "a mark that is put right does not count at once")
    h51_book(c, t, b)


@check(53, "c", tags=("export",))
def t53c_nobody_is_put_off(c):
    g, h, w, v = c.members("Gail Green", "Hal Hill", "Will West", "Vera Vale")
    t, t2 = h51_trip(c, places=2), h51_trip(c, places=3, title="River walk")
    c.fill(t, g, h)
    for p in (w, v):
        h51_book(c, t, p, "waiting")
    c.fill(t2, g)
    for x in (t, t2):
        h51_patch(c, x, "raising the walks needed", needs_trips=4, needs_trips_grade="moderate")
        h51_shows(c, x, g, "raised after they signed up", needs_trips=4, needs_trips_grade="moderate", walks_missing=4)
    need(c.going(t) == h51_ids(g, h) and c.waiting(t) == h51_ids(w, v), "raising the number put somebody off")
    h51_book(c, t2, g, guest_name="Tom Thorn")
    need(c.view(t2)["going"][0].get("guest_name") == "Tom Thorn", "a guest was not added to a booking")
    h51_out(c, t, h)
    need(c.wait(lambda: c.going(t) == h51_ids(g, w)), "somebody waiting was not given a place for want of walks")
    h51_no(c.signup(t, h), 409, "signing up again after dropping out")

    # bad values change nothing
    for body in ({"needs_trips": -1}, {"needs_trips": 1.5}, {"needs_trips": "2"},
                 {"needs_trips_grade": "steep"}, {"needs_trips_grade": 3}):
        h51_no(c.call("PATCH", f"/trips/{t}", body, c.chair), 400, f"PATCH with {body}")
        h51_no(c.call("POST", "/trips", {"title": "X", "starts_at": iso(START), "places": 2, **body}, c.chair),
               400, f"POST /trips with {body}")
    want = {"needs_trips": 4, "needs_trips_grade": "moderate"}
    h51_shows(c, t, v, "after refused changes", **want)

    # the rule of ticket 33: both come along to a copy
    n = h51_done(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, c.chair), "copying", 201).get("id")
    h51_shows(c, n, v, "a copy", **want)

    h51_with_export(c, export(c), lambda d: h51_shows(d, t, d.chair, "after export and import", **want))
    h51_with_export(c, old_export(), lambda d: h51_shows(d, 1, d.chair, "from an older export", needs_trips=0,
                                                         needs_trips_grade=None, walks_missing=0))

    # in the last hours a free place is only offered, and can be accepted
    c.set_now(START - hours(10))
    h51_out(c, t, w)
    need(c.wait(lambda: h51_stand(c, t, v)[0] == "offered"), "somebody without the walks was not offered a free place")
    need(h51_done(c.accept(t, v), "accepting without the walks").get("status") == "going", "accepting did not answer going")


@check(53, "r", until=83)
def t53r_a_copy_has_the_other_details(c):
    """The rule of ticket 33 for 33, 36, 42, 47 and 49, on a plain copy (from 83 on, only when asked for)."""
    a = c.member("Anna Ash")
    t = h51_trip(c, grade="hard", distance_km=14.5, kit=[{"name": "helmet", "count": 3}, {"name": "ice axe", "count": 1}],
                 deposit="20.00", places_kept=2, needs_at_least=3)
    c.fill(t, a)
    h51_done(c.call("POST", f"/trips/{t}/kit/take", {"name": "helmet", "count": 1}, a), "taking a helmet")
    n = h51_done(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, c.chair), "copying", 201).get("id")
    v = c.view(n)
    for key, value in (("grade", "hard"), ("distance_km", 14.5), ("deposit_pence", 2000), ("places_kept", 2),
                       ("needs_at_least", 3)):
        need(v.get(key) == value, f"the copy has {key} {v.get(key)!r}, not {value!r}")
    kit = [(k.get("name"), k.get("count"), k.get("free")) for k in v.get("kit") or []]
    need(kit == [("helmet", 3, 3), ("ice axe", 1, 1)], f"the copy's kit is {kit}, not the same list with all of it free")


@check(53, "s", until=70)
def t53s_a_copy_has_no_dates_and_no_leader(c):
    """The rule of ticket 33 for 41, 43, 49 and 31: a date, or a member's name, starts empty (dates until 70)."""
    a = c.member("Anna Ash")
    dates = {"answers_by": "2027-01-15", "deposit_by": "2027-01-16", "decide_by": "2027-01-17"}
    t = h51_trip(c, grade="hard", **dates)
    c.fill(t, a)
    h51_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": a.id}, c.chair), "naming a leader")
    v = c.view(t)
    need({k: v.get(k) for k in dates} == dates and v.get("leader_id") == a.id, "the trip does not have its dates and leader")
    n = h51_done(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, c.chair), "copying", 201).get("id")
    v = c.view(n)
    need(v.get("grade") == "hard", "the copy does not have the grade")
    for key in (*dates, "leader_id", "leader_name"):
        need(key in v and v[key] is None, f"the copy has {key} {v.get(key)!r}, not null")


# ---------------------------------------------------------------------------- 54 how was it?
@check(54, "a")
def t54a_who_may_say_and_when(c):
    """Trip on 3 May at 03:00Z. The fourteenth day after it ends at 17 May 18:00Z in Bishkek (3 May there),
    at 06:00Z in Roatan (2 May there), and at 23:00Z in London, for a member with no zone (ticket 01)."""
    bk, rt, pl, gone, w, x = c.members("Bek Bright", "Rosa Reef", "Paul Plain", "Abe Absent", "Will West", "Xena Cross")
    h51_zone(c, bk, H51_BISHKEK)
    h51_zone(c, rt, H51_ROATAN)
    starts = at(2027, 5, 3, 3)
    t, off = h51_trip(c, places=4, starts=starts), h51_trip(c, title="Cancelled walk", starts=starts)
    c.fill(t, bk, rt, pl, gone, w)
    c.fill(off, pl)
    h51_do(c, off, "cancel")
    h51_no(h51_stars(c, t, pl, 4), 409, "stars before the trip starts")

    c.set_now(starts + hours(6))
    h51_register(c, t, absent=[gone.id])
    h51_rate(c, t, pl, 4, "x" * 1000)
    h51_no(h51_stars(c, off, pl, 4), 409, "stars for a cancelled trip")
    h51_no(h51_stars(c, 99999, pl, 4), 404, "stars for a trip that does not exist")
    h51_no(c.call("GET", "/trips/99999/feedback", None, pl), 404, "feedback of a trip that does not exist")
    for who, what in ((gone, "somebody marked absent"), (w, "somebody only waiting"), (x, "somebody not booked")):
        h51_no(h51_stars(c, t, who, 4), 403, f"stars from {what}")
        h51_no(c.call("GET", f"/trips/{t}/feedback", None, who), 403, f"feedback read by {what}")
    h51_no(h51_stars(c, t, c.chair, 4), 403, "stars from an organiser who is not going")
    for bad in ({"stars": 0}, {"stars": 6}, {"stars": 3.5}, {"stars": "4"}, {"comment": "Fine"},
                {"stars": 3, "comment": "x" * 1001}, {"stars": 3, "comment": 7}):
        h51_no(c.call("PUT", f"/trips/{t}/feedback", bad, pl), 400, f"feedback {str(bad)[:60]}")
    h51_own(h51_feedback(c, t, pl), 4, "x" * 1000, "after calls that were refused")

    last = at(2027, 5, 17)
    for closes, who, where in ((last + hours(6), rt, "Roatan"), (last + hours(18), bk, "Bishkek"),
                               (last + hours(23), pl, "the club's zone")):
        c.set_now(closes - minutes(1))
        h51_rate(c, t, who, 5)
        c.set_now(closes)
        h51_no(h51_stars(c, t, who, 3), 409, f"stars once the fourteenth day is over in {where}")
    rows = h51_rows(h51_feedback(c, t, c.chair), "entries", "an organiser's feedback")
    need(sorted((r.get("member_id"), r.get("stars")) for r in rows) == sorted((p.id, 5) for p in (rt, bk, pl)),
         "stars sent too late were kept, or earlier ones lost")


@check(54, "b")
def t54b_what_each_reader_sees(c):
    """The leader is an ordinary member and must not learn who wrote what."""
    mary, anna, bo, dora, evan = c.members("Mary Oakes", "Anna Ash", "Bo King", "Dora Dale", "Evan East")
    olive = c.member("Olive Oak", organiser=True)
    t = h51_trip(c)
    c.fill(t, mary, anna, bo, dora, evan)
    h51_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": mary.id}, c.chair), "naming a leader")

    def say(n, who, stars, comment=None):
        c.set_now(START + hours(n))
        h51_rate(c, t, who, stars, comment)

    def leaders():
        rows = h51_rows(h51_feedback(c, t, mary), "entries", "the leader's feedback")
        need(not any({"member_id", "name", "at"} & set(r) for r in rows), "the leader's `entries` tell who or when")
        return [(r.get("stars"), r.get("comment")) for r in rows]

    c.set_now(START + minutes(30))
    need(h51_figures(c, t, olive, 0, None, "nobody has answered").get("entries") == [], "`entries` is not an empty list")
    say(1, anna, 5, "Bravo view")
    say(2, bo, 4)
    # two answers: hidden from everyone but organisers
    j = h51_figures(c, t, evan, 2, None, "two have answered")
    need("mine" in j and j["mine"] is None and "entries" not in j, "a member who has not answered sees `entries`, or no null `mine`")
    h51_figures(c, t, mary, 2, None, "two have answered")
    need(leaders() == [], "the leader sees entries while fewer than three have answered")
    h51_figures(c, t, olive, 2, 4.5, "two have answered")

    say(3, dora, 4, "Cold but fine")
    say(4, mary, 4, "Alpine glow")
    for who in (evan, mary, olive):      # 17 stars from 4 people is 4.25, and an exact half goes up
        h51_figures(c, t, who, 4, 4.3, "stars 5, 4, 4 and 4")
    want = [(5, "Bravo view"), (4, ""), (4, "Alpine glow"), (4, "Cold but fine")]
    need(leaders() == want, f"the leader's entries are {leaders()}, not {want}")

    say(5, bo, 4, "Boots wet")
    want = [(5, "Bravo view"), (4, "Alpine glow"), (4, "Boots wet"), (4, "Cold but fine")]
    need(leaders() == want, f"after one was replaced the leader's entries are {leaders()}, not {want}")
    say(6, dora, 5)
    rows = h51_rows(h51_figures(c, t, olive, 4, 4.5, "stars 5, 4, 4 and 5"), "entries", "an organiser's feedback")
    got = [(r.get("member_id"), r.get("name"), r.get("stars"), r.get("comment"), h51_time(r.get("at"))) for r in rows]
    want = [(anna.id, "Anna Ash", 5, "Bravo view", START + hours(1)), (mary.id, "Mary Oakes", 4, "Alpine glow", START + hours(4)),
            (bo.id, "Bo King", 4, "Boots wet", START + hours(5)), (dora.id, "Dora Dale", 5, "", START + hours(6))]
    need(got == want, f"an organiser's entries are {got}, not {want}")
    j = h51_feedback(c, t, bo)
    h51_own(j, 4, "Boots wet", "after replacing it")
    need("entries" not in j, "a member who is neither leader nor organiser sees `entries`")


@check(54, "c", tags=("wording", "export"))
def t54c_low_stars_and_marked_absent(c):
    p, q = c.members("Perpetua Quill", "Quentin Reed")
    olive = c.member("Olive Oak", organiser=True)
    t = h51_trip(c)
    h51_patch(c, t, "setting the contacts", contacts=h51_ids_of(c, c.chair, olive))
    c.fill(t, p, q, olive)
    c.set_now(START + hours(8))
    mark = c.mark()

    def told(who):
        return c.since(mark, who, "low_stars")

    def total(chair, oak, when):
        need(c.wait(lambda: len(told(c.chair)) >= chair and len(told(olive)) >= oak),
             f"{when}: the contacts have {len(told(c.chair))} and {len(told(olive))} low_stars mails, not {chair} and {oak}")
        c.quiet(2)
        need((len(told(c.chair)), len(told(olive)), len(c.since(mark, kind="low_stars"))) == (chair, oak, chair + oak),
             f"{when}: low_stars went to {[m.get('to') for m in c.since(mark, kind='low_stars')]}, not {chair} to one "
             f"contact and {oak} to the other")

    h51_rate(c, t, q, 3)
    h51_rate(c, t, p, 5)
    h51_rate(c, t, p, 2, "Far too icy for me")
    total(1, 1, "5 and then 2")
    for m in (told(c.chair)[0], told(olive)[0]):
        text = h51_text(m)
        need(re.search(r"^\s*Stars: 2\s*$", str(m.get("body")), re.M), "low_stars has no line `Stars: 2`")
        need("Far too icy for me" in text and "Ridge walk" in text, "low_stars does not have the comment and the trip")
        need(not re.search(r"Perpetua|Quill", text, re.I), "low_stars says who gave the stars")
    h51_rate(c, t, p, 1)
    total(1, 1, "2 and then 1")
    h51_rate(c, t, p, 4)
    h51_rate(c, t, p, 1, "Still icy")
    total(2, 2, "4 and then 1 again")
    # the rule of ticket 38: a contact is not mailed about their own stars, the other one is
    h51_rate(c, t, olive, 1)
    total(3, 2, "a contact gave 1")

    # marked absent: it counts and shows nowhere, until the mark is put right
    h51_figures(c, t, c.chair, 3, 1.7, "stars 3, 1 and 1")
    need((h51_history_stars(c, t, p), h51_history_stars(c, t, q)) == (1, 3), "GET /me/history does not have the caller's stars")
    h51_register(c, t, absent=[p.id])
    j = h51_figures(c, t, c.chair, 2, 2, "one of three marked absent")
    need(p.id not in [r.get("member_id") for r in h51_rows(j, "entries", "feedback")], "feedback of somebody marked absent still shows")
    need(h51_history_stars(c, t, p) is None, "somebody marked absent still has stars in GET /me/history")
    h51_register(c, t, present=[p.id])
    rows = h51_figures(c, t, c.chair, 3, 1.7, "the mark was put right")["entries"]
    need(h51_history_stars(c, t, p) == 1, "the stars are not back in GET /me/history when the mark is put right")

    def again(d):
        need(h51_figures(d, t, d.chair, 3, 1.7, "after export and import")["entries"] == rows,
             "the feedback is not the same after export and import")
    h51_with_export(c, export(c), again)
    c.set_now(at(2027, 1, 24, 10))
    h51_with_export(c, old_export(), lambda d: h51_figures(d, 2, d.chair, 0, None, "from an older export"))


def h51_ids_of(c, *people):
    for p in people:
        if p.id is None:
            c.login(p)
    return h51_ids(*people)


# --------------------------------------------------------------- 55 days, and one trip at a time
@check(55, "a", tags=("export",))
def t55a_days_and_last_day(c):
    bk, rt, pl = c.members("Bek Bright", "Rosa Reef", "Paul Plain")
    h51_zone(c, bk, H51_BISHKEK)
    h51_zone(c, rt, H51_ROATAN)
    t, one = h51_trip(c, starts=H51_MAY), h51_trip(c, title="Evening stroll", starts=H51_MAY + hours(9))
    c.fill(t, bk, rt, pl)
    c.fill(one, bk)          # with no setting made, two trips on one day do not clash
    h51_shows(c, t, pl, "nothing was set", days=1, last_day="2027-05-01")
    mark = c.mark()
    h51_patch(c, t, "making it three days", days=3)
    for who, first, last in ((bk, "2027-05-01", "2027-05-03"), (rt, "2027-04-30", "2027-05-02"),
                             (pl, "2027-05-01", "2027-05-03")):
        h51_shows(c, t, who, "three days", days=3, last_day=last)
        row = h51_mine(c, t, who) or {}
        need((row.get("days"), row.get("date"), row.get("last_day")) == (3, first, last),
             f"GET /me/trips has days {row.get('days')!r}, date {row.get('date')!r} and last_day {row.get('last_day')!r} "
             f"for {who}, not 3, {first} and {last}")
    # ?date= has the trip on each of its days, as that member's calendar has them
    for who, on in ((bk, ("05-01", "05-02", "05-03")), (rt, ("04-30", "05-01", "05-02"))):
        got = tuple(d for d in ("04-29", "04-30", "05-01", "05-02", "05-03", "05-04") if h51_mine(c, t, who, f"?date=2027-{d}"))
        need(got == on, f"GET /me/trips?date= lists the trip for {who} on {got}, not on {on}")
    need([bool(h51_mine(c, one, bk, f"?date=2027-05-0{n}")) for n in (1, 2)] == [True, False],
         "a trip of one day is not listed on that day only")
    c.quiet(2)
    need(not c.since(mark, trip=True), "changing the number of days sent mail")

    for bad in (0, 31, 1.5, "2", None):
        h51_no(c.call("PATCH", f"/trips/{t}", {"days": bad}, c.chair), 400, f"PATCH with days {bad!r}")
        h51_no(c.call("POST", "/trips", {"title": "X", "starts_at": iso(START), "places": 2, "days": bad}, c.chair),
               400, f"POST /trips with days {bad!r}")
    h51_shows(c, t, pl, "after refused changes", days=3)
    long = h51_trip(c, title="Expedition", starts=H51_MAY, days=30)
    h51_shows(c, long, pl, "thirty days", days=30, last_day="2027-05-30")
    # the rule of ticket 33: it comes along to a copy
    n = h51_done(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(H51_MAY + days(31))}, c.chair), "copying", 201).get("id")
    h51_shows(c, n, pl, "a copy", days=3, last_day="2027-06-03")

    h51_with_export(c, export(c), lambda d: h51_shows(d, t, d.chair, "after export and import", days=3, last_day="2027-05-03"))
    h51_with_export(c, old_export(), lambda d: h51_shows(d, 1, d.chair, "from an older export", days=1, last_day="2027-01-20"))


@check(55, "b", config={"one_trip_at_a_time": True}, tags=("wording",))
def t55b_two_trips_that_clash(c):
    bk, rt, z, v, pl = c.members("Bek Bright", "Rosa Reef", "Zoe Zeal", "Vera Vale", "Paul Plain")
    h51_zone(c, bk, H51_BISHKEK)
    h51_zone(c, rt, H51_ROATAN)
    # 1 May 09:00 and 18:00 in Bishkek; 30 April 21:00 and 1 May 06:00 in Roatan
    dawn = h51_trip(c, title="Dawn ridge", starts=H51_MAY)
    late = h51_trip(c, title="Evening stroll", starts=H51_MAY + hours(9))
    full = h51_trip(c, title="Full walk", starts=H51_MAY + hours(8), places=1)
    c.fill(full, pl)
    for who in (bk, rt):
        h51_book(c, dawn, who)
    for t, by, body, what in ((late, bk, {}, "two trips on one day"), (full, bk, {}, "waiting for a trip that clashes"),
                              (late, c.chair, {"member_id": bk.id}, "an organiser's sign-up for a trip that clashes")):
        said = h51_no(c.signup(t, by, **body), 409, what)
        need("Dawn ridge" in said, f"{what}: the message does not name the trip they are going on: {said!r}")
    need(bk.id not in c.going(late) + c.waiting(full), "somebody who was refused is booked")
    h51_book(c, late, rt)    # different days on that member's calendar

    # several days: 29 April to 1 May clashes, 29 and 30 April does not
    hut = h51_trip(c, title="Hut trip", starts=at(2027, 4, 29, 10), days=3)
    h51_no(c.signup(hut, bk), 409, "a trip whose last day is the day of another")
    h51_patch(c, hut, "making it shorter", days=2)
    h51_book(c, hut, bk)
    # an organiser makes it longer: nobody loses a place, and a guest is not a new sign-up
    h51_patch(c, hut, "making it longer", days=3)
    need(bk.id in c.going(hut) and bk.id in c.going(dawn), "somebody lost a place because a trip was made longer")
    h51_book(c, hut, bk, guest_name="Tom Thorn")
    need(c.view(hut)["going"][0].get("guest_name") == "Tom Thorn", "a guest was not added on a trip that clashes")

    # a cancelled trip does not count; restored, both bookings stand
    c.fill(dawn, z)
    h51_do(c, dawn, "cancel")
    h51_book(c, late, z)
    h51_do(c, dawn, "restore")
    need(z.id in c.going(dawn) and z.id in c.going(late), "restoring a trip cost somebody a place")

    # changing trips: the one that is left does not count, any other does
    far = h51_trip(c, title="Far walk", starts=H51_MAY + days(9))
    c.fill(dawn, v)
    c.fill(far, v)
    j = h51_done(c.call("POST", f"/trips/{dawn}/transfer", {"to": late}, v), "changing to a trip on the same day")
    need(j.get("status") == "going", f"changing trips answered {j}, not going")
    h51_no(c.call("POST", f"/trips/{far}/transfer", {"to": dawn}, v), 409, "changing to a trip that clashes with a third")
    need(v.id in c.going(far) and v.id not in c.going(dawn), "a change that was refused moved the booking")


@check(55, "c", config={"one_trip_at_a_time": True})
def t55c_a_free_place_passes_them_by(c):
    p, q, z, y, v = c.members("Pia Pond", "Quin Quay", "Zoe Zeal", "Yan Young", "Vera Vale")
    ridge, river = h51_trip(c, places=1), h51_trip(c, places=1, title="River walk", starts=START + hours(2))
    c.fill(ridge, p)
    c.fill(river, q)
    h51_book(c, ridge, z, "waiting")
    h51_book(c, river, z, "waiting")     # waiting for both is allowed
    h51_book(c, river, y, "waiting")
    h51_out(c, ridge, p)
    need(c.wait(lambda: c.going(ridge) == [z.id]), "the first in line did not get the first of two trips that clash")
    need(h51_stand(c, river, z) == ("waiting", 1), "they did not keep their position on the other trip")
    mark = c.mark()
    h51_out(c, river, q)
    need(c.wait(lambda: c.going(river) == [y.id]),
         f"a free place went to {c.going(river)}, not past somebody going on a trip that clashes to the next in line")
    need(h51_stand(c, river, z) == ("waiting", 1), "somebody passed by did not keep their position")
    h51_out(c, river, y)
    c.quiet(2)
    need(c.going(river) == [] and h51_stand(c, river, z) == ("waiting", 1), "a place was given or offered in spite of a clash")
    need(not c.since(mark, z, trip=True), "somebody passed by was mailed about the place")
    h51_do(c, ridge, "cancel")
    need(c.wait(lambda: c.going(river) == [z.id]), "once the clash was over they did not get the free place")

    # the last hours: a place is offered to those waiting, but not past a clash
    five = START + days(5)
    c.set_now(five - days(2))
    hill, lake = h51_trip(c, title="Hill walk", starts=five), h51_trip(c, places=1, title="Lake walk", starts=five + hours(1))
    c.fill(lake, q)
    for who in (z, y, v):
        h51_book(c, lake, who, "waiting")
    c.fill(hill, z)
    c.set_now(five - hours(10))
    h51_out(c, lake, q)
    need(c.wait(lambda: h51_stand(c, lake, y)[0] == "offered" and h51_stand(c, lake, v)[0] == "offered"),
         "in the last hours a free place was not offered to those who can take it")
    need(h51_stand(c, lake, z) == ("waiting", 1), "a place was offered to somebody going on a trip that clashes")
    # going on a trip that clashes since the offer: accepting is refused
    c.fill(hill, v)
    said = h51_no(c.accept(lake, v), 409, "accepting a place on a trip that clashes")
    need("Hill walk" in said, f"the refusal does not name the trip they are going on: {said!r}")
    need(v.id not in c.going(lake), "somebody who was refused has the place")
    need(h51_done(c.accept(lake, y), "accepting without a clash").get("status") == "going", "accepting did not answer going")
    h51_bad_setting(c, "one_trip_at_a_time", "yes", 1, None)
