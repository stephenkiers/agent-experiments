"""Checks for tickets 46 to 50: walks done, kept places, changing to another trip, enough people, and a walk
repeated every so many days. Long-range tickets here: 47 (T47r, T47s) and 48 (T48r, T48s)."""
import json
import re
from datetime import datetime

from lib import *  # noqa: F401,F403


# ----------------------------------------------------------------------------------- helpers
def h46_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h46_has_line(m, line):
    return line in [x.strip() for x in str(m.get("body", "")).splitlines()]


def h46_when(value):
    try:
        return datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def h46_trip(c, title="Winter walk", starts=START, places=6, **details):
    j = ok(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **details),
                  c.chair), 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def h46_patch(c, trip, **body):
    return c.call("PATCH", f"/trips/{trip}", body, c.chair)


def h46_zoned(c, name, zone):
    """A new member with a time zone (ticket 01)."""
    p = c.member(name)
    ok(c.call("PATCH", "/me", {"timezone": zone}, p), 200)
    return p


def h46_same(p):
    """The same person, not logged in yet, for a club started from an export."""
    return Person(p.name, p.email, p.phone, p.id)


def h46_again(c, doc, fn):
    """fn(club) on a club started from the export `doc`."""
    d = reloaded(c, doc)
    try:
        return fn(d)
    finally:
        d.close()


def h46_rows(c, who=None, query=""):
    rows = ok(c.call("GET", "/trips" + query, None, who or c.chair), 200).get("trips")
    need(isinstance(rows, list), f"GET /trips{query} has no list of trips")
    return rows


def h46_ids(c, query, who=None):
    return [t.get("id") for t in h46_rows(c, who, query)]


def h46_listed(c, trip, who=None, query=""):
    rows = [t for t in h46_rows(c, who, query) if t.get("id") == trip]
    need(len(rows) == 1, f"GET /trips{query} does not list trip {trip} once")
    return rows[0]


def h46_mine(c, trip, who):
    rows = ok(c.call("GET", "/me/trips", None, who), 200).get("trips") or []
    rows = [t for t in rows if t.get("id") == trip]
    need(len(rows) == 1, f"GET /me/trips of {who} does not list trip {trip} once")
    return rows[0]


def h46_log(c):
    """The entries of GET /log, whatever the list is called."""
    for v in ok(c.call("GET", "/log", None, c.chair), 200).values():
        if isinstance(v, list) and all(isinstance(e, dict) for e in v):
            return v
    raise Fail("GET /log has no list of entries")


def h46_new_entries(before, after):
    left = [json.dumps(e, sort_keys=True) for e in before]
    new = []
    for e in after:
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            new.append(e)
    return new


def h46_contacts(c, trip, *people):
    for p in people:
        if p.id is None:
            c.login(p)
    ok(h46_patch(c, trip, contacts=[p.id for p in people]), 200)


def h46_status(reply, status, position=None, what="a sign-up"):
    j = ok(reply, 200)
    need(j.get("status") == status and (position is None or j.get("position") == position),
         f"{what} answered {j}, not {status}" + (f" with position {position}" if position else ""))


def h46_entry(c, trip, who, part="going"):
    rows = [e for e in c.view(trip).get(part) or [] if e.get("member_id") == who.id]
    need(len(rows) == 1, f"{who} is not once in `{part}` of trip {trip}")
    return rows[0]


def h46_copy(c, trip, starts):
    """A copy with everything that can come along. Ticket 33: details set on a trip come along unasked;
    from ticket 83 on, arrangements only `with` the word, which is refused with 400 before."""
    s, j = c.call("POST", f"/trips/{trip}/copy", {"starts_at": iso(starts), "with": ["arrangements"]}, c.chair)
    if s == 400:
        s, j = c.call("POST", f"/trips/{trip}/copy", {"starts_at": iso(starts)}, c.chair)
    return ok((s, j), 201)["id"]


def h46_owes(c, trip):
    j = ok(c.call("GET", f"/trips/{trip}/settlement", None, c.chair), 200)
    return {s.get("member_id"): s.get("owes_pence") for s in j.get("shares") or [] if s.get("owes_pence")}


# ------------------------------------------------------------------------ 46 the walks I have done
def h46_history(c, who, query="", of=None):
    path = f"/members/{of.id}/history" if of else "/me/history"
    j = ok(c.call("GET", path + query, None, who), 200)
    need(isinstance(j.get("trips"), list) and "count" in j and "distance_km" in j,
         f"GET {path} has no trips, count and distance_km")
    return j


def h46_need_history(j, ids, count, km, when):
    got = [t.get("id") for t in j["trips"]]
    need(got == ids, f"{when}: the history lists the trips {got}, not {ids}")
    need(j["count"] == count, f"{when}: count is {j['count']!r}, not {count}")
    need(j["distance_km"] == km, f"{when}: distance_km is {j['distance_km']!r}, not {km}")


def h46_register(c, trip, **lists):
    ok(c.call("PUT", f"/trips/{trip}/register", {k: [p.id for p in v] for k, v in lists.items()}, c.chair), 200)


@check(46, "a")
def t46a_what_is_in_it(c):
    ann, mary, bo = c.members("Ann Lee", "Mary Oakes", "Bo King")
    first = h46_trip(c, "Ridge walk", START, grade="hard", distance_km=12.5)
    second = h46_trip(c, "Stroll", START + days(1), distance_km=8)
    third = h46_trip(c, "Long walk", START + days(2), distance_km=20)
    waited = h46_trip(c, "Full walk", START + days(3), places=1, distance_km=5)
    off = h46_trip(c, "Rained off", START + days(4), distance_km=5)
    ahead = h46_trip(c, "Still to come", START + days(20), distance_km=5)
    j = h46_history(c, ann)
    h46_need_history(j, [], 0, 0, "before any walk")

    ok(c.signup(first, ann, guest_name="Tom Gale"), 200)
    c.fill(first, mary)
    ok(c.call("PUT", f"/trips/{first}/leader", {"member_id": mary.id}, c.chair), 200)
    c.fill(waited, bo)
    for t in (second, third, waited, off, ahead):
        c.fill(t, ann)
    need(ann.id in c.waiting(waited), "a sign-up on a full trip was not put on the waiting list")
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair), 200)

    c.set_now(START + days(5))
    h46_register(c, first, present=[ann])
    h46_register(c, third, absent=[ann])
    j = h46_history(c, ann)
    # latest first; not the one waited for, the cancelled one or the one to come
    h46_need_history(j, [third, second, first], 2, 20.5, "three walks, absent from the one of 20 km")
    rows = {t["id"]: t for t in j["trips"]}
    want = {
        first: {"title": "Ridge walk", "date": "2027-01-20", "grade": "hard", "distance_km": 12.5,
                "leader_name": "Mary O.", "guest_name": "Tom Gale", "present": True},   # ticket 06: short names
        second: {"title": "Stroll", "date": "2027-01-21", "grade": None, "distance_km": 8,
                 "leader_name": None, "guest_name": None, "present": None},
        third: {"date": "2027-01-22", "distance_km": 20, "present": False}}
    for t, fields in want.items():
        for k, v in fields.items():
            need(k in rows[t] and rows[t][k] == v,
                 f"the entry of trip {t} has {k} {rows[t].get(k, 'missing')!r}, not {v!r}")
    need(h46_when(rows[first].get("starts_at")) == START, "starts_at of an entry is not the trip's start")

    mine = [t.get("id") for t in ok(c.call("GET", "/me/trips", None, ann), 200).get("trips") or []]
    need(mine == [ahead], f"GET /me/trips lists {mine}, not only the trip still to come")


@check(46, "b", now=at(2026, 12, 20, 12))
def t46b_years_and_other_members(c):
    """Ticket 01: the date, and so the year, is the one where the member is, whoever asks."""
    kim, rosa = h46_zoned(c, "Kim Asan", "Asia/Bishkek"), h46_zoned(c, "Rosa Diaz", "America/Tegucigalpa")
    mary, gone = c.members("Mary Oakes", "Gus Gone")
    eve = h46_trip(c, "New year walk", at(2027, 1, 1, 3), distance_km=7.5)
    later = h46_trip(c, "January walk", at(2027, 1, 5, 15), distance_km=4)
    c.fill(eve, kim, rosa, mary)
    c.fill(later, kim, rosa)
    ok(c.call("PUT", f"/trips/{eve}/leader", {"member_id": mary.id}, c.chair), 200)
    c.set_now(at(2027, 1, 6, 12))

    h46_need_history(h46_history(c, kim, "?year=2027"), [later, eve], 2, 11.5, "Bishkek, 2027")
    h46_need_history(h46_history(c, kim, "?year=2026"), [], 0, 0, "Bishkek, 2026")
    h46_need_history(h46_history(c, rosa, "?year=2027"), [later], 1, 4, "Roatan, 2027")
    for who, of, leader in ((rosa, None, "Mary O."), (c.chair, rosa, "Mary Oakes")):
        j = h46_history(c, who, "?year=2026", of)
        h46_need_history(j, [eve], 1, 7.5, f"the Roatan member's 2026 as {who} asks for it")
        need(j["trips"][0].get("date") == "2026-12-31",
             f"{who} sees the date {j['trips'][0].get('date')!r} for the Roatan member's walk, not 2026-12-31")
        need(j["trips"][0].get("leader_name") == leader,
             f"{who} sees leader_name {j['trips'][0].get('leader_name')!r}, not {leader!r}")
    h46_need_history(h46_history(c, c.chair, "", rosa), [later, eve], 2, 11.5, "all years, for an organiser")

    for bad in ("27", "20270", "abcd"):
        refused(c.call("GET", f"/me/history?year={bad}", None, kim), 400)
        refused(c.call("GET", f"/members/{kim.id}/history?year={bad}", None, c.chair), 400)
    refused(c.call("GET", f"/members/{rosa.id}/history", None, kim), 403)
    refused(c.call("GET", "/members/99999/history", None, c.chair), 404)
    ok(c.call("DELETE", f"/members/{gone.id}", None, c.chair), 200)
    refused(c.call("GET", f"/members/{gone.id}/history", None, c.chair), 404)


@check(46, "c")
def t46c_guests_drop_outs_and_marks(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    one = h46_trip(c, "Ridge walk", START, distance_km=0.1)
    two = h46_trip(c, "Stroll", START + days(1), distance_km=0.2)
    bare = h46_trip(c, "Potter", START + days(2))
    ok(c.signup(one, ann, guest_name="Bo King"), 200)      # Bo comes as Ann's guest
    c.fill(one, cy)
    c.fill(two, ann)
    c.fill(bare, ann, cy)
    ok(c.dropout(one, cy), 200)

    c.set_now(START - minutes(1))
    h46_need_history(h46_history(c, ann), [], 0, 0, "a minute before the first walk starts")
    c.set_now(START + minutes(1))
    h46_need_history(h46_history(c, ann), [one], 1, 0.1, "a minute after it started")

    c.set_now(START + days(3))
    j = h46_history(c, ann)
    h46_need_history(j, [bare, two, one], 3, 0.3, "one walk without a distance, and 0.1 and 0.2 km")
    need(j["trips"][2].get("guest_name") == "Bo King", "the entry of the member with a guest does not name the guest")
    h46_need_history(h46_history(c, bo), [], 0, 0, "somebody who came only as a guest")
    h46_need_history(h46_history(c, cy), [bare], 1, 0, "somebody who dropped out of one and walked another")

    # a register put right later (ticket 44) counts
    h46_register(c, two, absent=[ann])
    h46_need_history(h46_history(c, ann), [bare, two, one], 2, 0.1, "marked absent from the walk of 0.2 km")
    h46_register(c, two, present=[ann])
    h46_need_history(h46_history(c, ann), [bare, two, one], 3, 0.3, "marked present after all")


# --------------------------------------------------------------------- 47 keep a few places back
def h46_kept(c, trip, kept, free, when, who=None):
    v = c.view(trip, who)
    need("places_kept" in v and "places_free" in v, "GET /trips/{id} has no places_kept and places_free")
    need((v["places_kept"], v["places_free"]) == (kept, free),
         f"{when}: places_kept and places_free are {v['places_kept']!r} and {v['places_free']!r}, not {kept} and {free}")


@check(47, "a")
def t47a_the_number(c):
    ann, bo, cy, dee, eve = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North")
    plain = h46_trip(c, "Stroll", START + days(1), places=3)
    h46_kept(c, plain, 0, 3, "a trip on which nothing was set")
    t = h46_trip(c, "Ridge walk", places=3, places_kept=1)
    h46_kept(c, t, 1, 2, "3 places, 1 kept, nobody going", ann)
    row = h46_listed(c, t, ann)
    need((row.get("places_kept"), row.get("places_free")) == (1, 2), "GET /trips differs from GET /trips/{id}")

    for bad in ({"places_kept": -1}, {"places_kept": 1.5}, {"places_kept": "1"}, {"places_kept": 4}):
        refused(h46_patch(c, t, title="Changed", **bad), 400)
        refused(c.call("POST", "/trips", dict({"title": "Bad", "starts_at": iso(START), "places": 3}, **bad), c.chair), 400)
    need("Bad" not in [x.get("title") for x in h46_rows(c)], "a refused POST /trips made a trip")
    ok(h46_patch(c, t, places_kept=3), 200)
    h46_kept(c, t, 3, 0, "all 3 places kept")
    refused(h46_patch(c, t, places=2), 400)             # it would leave 3 kept of 2
    v = c.view(t)
    need(v.get("title") == "Ridge walk" and v.get("places") == 3, "a refused PATCH changed the trip")
    ok(h46_patch(c, t, places=4, places_kept=2), 200)   # together

    c.fill(t, ann, bo)
    h46_kept(c, t, 2, 0, "4 places, 2 kept, 2 taken")
    h46_status(c.signup(t, cy), "waiting", 1, "a sign-up with only kept places left")
    h46_status(c.signup(t, dee), "waiting", 2, "a second sign-up with only kept places left")
    ok(h46_patch(c, t, places_kept=1), 200)
    need(c.wait(lambda: c.going(t) == [ann.id, bo.id, cy.id]) and c.waiting(t) == [dee.id],
         "lowering places_kept by 1 did not give a place to the first waiting, and to nobody else")
    v = c.view(t)
    need((v.get("places"), v.get("places_taken")) == (4, 3), "places and places_taken do not mean what they did")

    # raising it takes nobody's place, and no place is free until fewer are taken and kept than there are
    ok(h46_patch(c, t, places_kept=3), 200)
    need(c.going(t) == [ann.id, bo.id, cy.id], "raising places_kept took somebody's place")
    h46_kept(c, t, 3, 0, "3 taken and 3 kept of 4")
    ok(c.dropout(t, ann), 200)
    c.quiet(1)
    need(c.going(t) == [bo.id, cy.id] and c.waiting(t) == [dee.id], "a place was passed on while 2 were taken and 3 kept of 4")
    h46_status(c.signup(t, eve), "waiting", 2, "a sign-up with 2 taken and 3 kept of 4")


@check(47, "b")
def t47b_use_kept(c):
    ann, bo, cy, dee, eve = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North")
    t = h46_trip(c, "Ridge walk", places=5, places_kept=3)
    c.fill(t, ann, bo)
    h46_status(c.signup(t, cy), "waiting", 1)
    h46_status(c.signup(t, dee, guest_name="Tom Gale"), "waiting", 2)
    h46_kept(c, t, 3, 0, "5 places, 3 kept, 2 taken")

    def give(who, by=None, value=True, **more):
        return c.call("POST", f"/trips/{t}/signup", dict({"use_kept": value, "member_id": who.id}, **more), by or c.chair)

    refused(c.signup(t, eve, use_kept=True), 403)
    refused(give(eve, value="yes"), 400)
    refused(give(eve, value=1), 400)
    need(eve.id not in c.going(t) + c.waiting(t), "a refused sign-up was booked anyway")

    # somebody waiting, with a guest, ahead of the first in line: two of the kept places
    h46_status(give(dee), "going", what="use_kept for somebody waiting with a guest")
    need(c.going(t) == [ann.id, bo.id, dee.id] and c.waiting(t) == [cy.id],
         "use_kept did not take Dee, and only Dee, from the waiting list onto the trip")
    need(h46_entry(c, t, dee).get("guest_name") == "Tom Gale", "use_kept left behind the guest of somebody waiting")
    h46_kept(c, t, 1, 0, "after use_kept for two people")

    h46_status(give(ann), "going", what="use_kept for somebody going")
    h46_kept(c, t, 1, 0, "after use_kept for somebody already going")
    refused(give(eve, guest_name="Sue Gale"), 409)      # two people, one place kept
    need(eve.id not in c.going(t) + c.waiting(t), "a sign-up refused for want of kept places was booked anyway")
    h46_kept(c, t, 1, 0, "after a refused use_kept")

    mark = c.mark()
    h46_status(give(eve), "going", what="use_kept for somebody with no booking")
    need(c.wait(lambda: c.since(mark, eve, "booked")), "the person was not told as when an organiser signs them up")
    h46_kept(c, t, 0, 0, "after the last kept place was given")
    refused(give(cy), 409)
    need(c.waiting(t) == [cy.id], "with no place kept, a refused use_kept changed the waiting list")

    # it is an ordinary place when it comes free again
    ok(c.dropout(t, eve), 200)
    need(c.wait(lambda: cy.id in c.going(t)), "a place that had been kept did not pass to the one waiting")
    h46_kept(c, t, 0, 0, "after a drop-out from such a place")

    # what else refuses a sign-up still does; and an organiser may sign up without member_id
    other = h46_trip(c, "Stroll", START + days(1), places=2, places_kept=2)
    h46_status(c.signup(other, c.chair, use_kept=True), "going", what="an organiser's use_kept for themselves")
    h46_kept(c, other, 1, 0, "after an organiser's use_kept for themselves")
    ok(c.call("POST", f"/trips/{other}/cancel", {}, c.chair), 200)
    refused(c.call("POST", f"/trips/{other}/signup", {"use_kept": True, "member_id": eve.id}, c.chair), 409)


@check(47, "c", tags=("export",))
def t47c_guests_copies_and_the_export(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h46_trip(c, "Ridge walk", places=3, places_kept=1)
    c.fill(t, ann)
    h46_kept(c, t, 1, 1, "3 places, 1 kept, 1 taken")
    c.fill(t, bo)
    refused(c.signup(t, ann, guest_name="Tom Gale"), 409)      # the only place left is kept
    need(not h46_entry(c, t, ann).get("guest_name") and c.view(t).get("places_taken") == 2,
         "a guest was added in a place that is kept")

    # ticket 33: a new detail comes along when a trip is copied, nobody booked on it
    copy = h46_copy(c, t, START + days(7))
    h46_kept(c, copy, 1, 2, "a copy of the trip")

    # one place, and it is kept: a pair waiting is not asked whether one of them will come
    pair = h46_trip(c, "Stroll", START + days(1), places=2, places_kept=1)
    c.fill(pair, ann)
    mark = c.mark()
    h46_status(c.signup(pair, cy, guest_name="Sue Gale"), "waiting", 1, "a pair's sign-up")
    c.quiet()
    need(not c.since(mark, cy, "claim"), "a place that is kept was held for a pair waiting")

    def again(d):
        h46_kept(d, t, 1, 0, "after export and import")
        h46_status(d.signup(t, h46_same(cy)), "waiting", 1, "after export and import, a sign-up with only a kept place left")
    h46_again(c, export(c), again)

    ok(h46_patch(c, pair, places_kept=0), 200)
    need(c.wait(lambda: c.since(mark, cy, "claim")), "once no longer kept, the place was not held for the pair waiting")

    def old(d):
        rows = h46_rows(d, query="?past=1")
        need(rows, "a club started from an older export lists no trips")
        for v in rows:
            need(v.get("places_kept") == 0 and v.get("places_free") == max(0, v["places"] - v["places_taken"]),
                 "a trip in an older export has places kept, or the wrong places_free")
    h46_again(c, old_export(), old)


@check(47, "r")
def t47r_limit_on_the_waiting_list(c):
    """Ticket 17: with a limit of 0 there is no waiting list, so a trip that is full refuses. 2 of 3 places
    are taken and 1 is kept: it is full."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h46_trip(c, "Ridge walk", places=3, places_kept=1, reserve_limit=0)
    need(c.view(t).get("places_kept") == 1, "the trip has no places_kept of 1")
    c.fill(t, ann, bo)
    refused(c.signup(t, cy), 409)
    need(c.view(t).get("places_taken") == 2 and c.going(t) == [ann.id, bo.id] and c.waiting(t) == [],
         "the refused sign-up changed who is booked")
    ok(h46_patch(c, t, places_kept=0), 200)
    h46_status(c.signup(t, cy), "going", what="a sign-up once the place is not kept")


@check(47, "s")
def t47s_the_last_hours(c):
    """In the last 24 hours a free place is offered to those waiting, and in the last 6 an empty place is
    told to the contacts: neither for a place that is kept."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h46_trip(c, "Ridge walk", places=3, places_kept=1)
    need(c.view(t).get("places_kept") == 1, "the trip has no places_kept of 1")
    c.fill(t, ann, bo)
    h46_status(c.signup(t, cy), "waiting", 1, "a sign-up with only a kept place left")
    mark = c.mark()
    for before in (23, 5):
        c.set_now(START - hours(before))
        c.quiet()
        for kind in ("offer", "alert"):
            need(not c.since(mark, kind=kind), f"{before} hours before the start a kept place caused a mail of kind {kind}")
    refused(c.accept(t, cy), 409)
    ok(h46_patch(c, t, places_kept=0), 200)
    need(c.wait(lambda: c.since(mark, cy, "offer")), "once it is not kept, the place was not offered to the one waiting")
    h46_status(c.accept(t, cy), "going", what="accepting the place")


# ------------------------------------------------------------------- 48 change to another trip
def h46_transfer(c, trip, who, **body):
    return c.call("POST", f"/trips/{trip}/transfer", body, who)


def h46_booked(c, trip):
    """Who is booked and with what, going and waiting, in order."""
    v = c.view(trip)
    return [[(e.get("member_id"), e.get("guest_name"), e.get("guest_diet"), e.get("bed")) for e in v.get(part) or []]
            for part in ("going", "waiting")]


@check(48, "a", tags=("wording",))
def t48a_the_booking_moves(c):
    ann, cy, dee = c.members("Ann Lee", "Cy Lane", "Dee Moor")
    a = h46_trip(c, "Ridge walk", START, places=2)
    b = h46_trip(c, "Hut weekend", START + days(3), places=3)
    ok(c.signup(a, ann, guest_name="Tom Gale", guest_diet="vegan", guest_allergies=["peanut"], bed=False), 200)
    h46_status(c.signup(a, cy), "waiting", 1)
    c.fill(b, dee)

    # by herself, going, with all that was said about the guest and the bed
    mark = c.mark()
    h46_status(h46_transfer(c, a, ann, to=b), "going", what="a transfer to a trip with room")
    need(c.going(b) == [dee.id, ann.id] and ann.id not in c.going(a) + c.waiting(a), "the booking is not on the other trip only")
    e = h46_entry(c, b, ann)
    got = [e.get(k) for k in ("guest_name", "guest_diet", "guest_allergies", "bed")]
    need(got == ["Tom Gale", "vegan", ["peanut"], False], f"the booking arrived with guest, diet, allergies and bed {got}")
    need(c.wait(lambda: c.going(a) == [cy.id]), "the place left behind did not pass to the one waiting")
    need(c.wait(lambda: c.since(mark, cy, "moved")), "the one who moved up was not told")
    c.quiet(2)
    for kind in ("booked", "waiting", "dropped"):
        need(not c.since(mark, ann, kind), f"somebody who changed trips themselves got a mail of kind {kind}")

    # by an organiser, onto a full trip
    before, mark = h46_log(c), c.mark()
    h46_status(h46_transfer(c, a, c.chair, to=b, member_id=cy.id), "waiting", 1, "a transfer to a full trip")
    need(c.going(a) == [] and c.waiting(b) == [cy.id], "an organiser's transfer did not move the member to the waiting list")
    need(c.wait(lambda: c.since(mark, cy, "transferred")), "an organiser's transfer sent no mail of kind transferred")
    c.quiet(2)
    mails = c.since(mark, cy)
    need([m.get("kind") for m in mails] == ["transferred"],
         f"an organiser's transfer sent the member {[m.get('kind') for m in mails]}, not one transferred")
    text = h46_text(mails[0])
    need("Ridge walk" in text and "Hut weekend" in text, "transferred does not name both trips")
    need(re.search(r"\bwait|\bin line\b|\bnumber \d", text, re.I), "transferred does not say that they are waiting")
    # ticket 31: one entry for what an organiser does to another member
    new = h46_new_entries(before, h46_log(c))
    need(len(new) == 1 and str(new[0].get("by")).lower() == CHAIR and new[0].get("member") == cy.email
         and new[0].get("trip_id") in (a, b), f"an organiser's transfer added {new} to GET /log, not one entry about the member")

    # from a waiting list
    h46_status(h46_transfer(c, b, cy, to=a), "going", what="a transfer of somebody waiting")
    need(c.waiting(b) == [] and c.going(a) == [cy.id], "somebody waiting did not leave the waiting list for the other trip")


@check(48, "b", config={"emergency_required": True})
def t48b_refusals(c):
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor")
    for p in (ann, bo, cy):
        ok(c.call("PUT", "/me/emergency", {"name": "Sam Stone", "phone": "07700 811111"}, p), 200)
    a = h46_trip(c, "Ridge walk", START, places=3)
    b = h46_trip(c, "Hut weekend", START + days(3), places=5)
    off = h46_trip(c, "Rained off", START + days(4))
    early = h46_trip(c, "Early walk", T0 + days(1))
    c.fill(a, ann)
    ok(c.signup(a, c.chair, member_id=dee.id), 200)     # ticket 34: an organiser may, without a contact
    c.fill(a, bo)
    c.fill(b, ann)
    c.fill(off, bo)
    c.fill(early, cy)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair), 200)
    before = h46_booked(c, a), h46_booked(c, b)
    mark = c.mark()

    for body in ({}, {"to": "soon"}, {"to": a}):
        refused(h46_transfer(c, a, bo, **body), 400)
    refused(h46_transfer(c, a, bo, to=99999), 404)
    refused(h46_transfer(c, 99999, bo, to=b), 404)
    refused(h46_transfer(c, a, c.chair, to=b, member_id=99999), 404)
    refused(h46_transfer(c, a, ann, to=b, member_id=bo.id), 403)
    refused(h46_transfer(c, a, cy, to=b), 409)          # no booking here
    refused(h46_transfer(c, a, ann, to=b), 409)         # booked there already
    refused(h46_transfer(c, a, bo, to=off), 409)        # the other is cancelled
    refused(h46_transfer(c, off, bo, to=b), 409)        # this one is cancelled
    refused(h46_transfer(c, a, dee, to=b), 409)         # ticket 34: her own sign-up there would be refused
    c.set_now(T0 + days(1) + hours(1))
    refused(h46_transfer(c, a, bo, to=early), 409)      # the other has started
    refused(h46_transfer(c, early, cy, to=b), 409)      # this one has started
    need((h46_booked(c, a), h46_booked(c, b)) == before, "a refused transfer changed a booking on one of the trips")
    c.quiet(2)
    need(not c.since(mark, trip=True), "a refused transfer sent a mail")

    # ticket 34: a sign-up an organiser makes for someone else is not refused for it
    h46_status(h46_transfer(c, a, c.chair, to=b, member_id=dee.id), "going", what="an organiser's transfer")
    need(c.going(a) == [ann.id, bo.id] and c.going(b) == [ann.id, dee.id], "an organiser's transfer did not move the booking")


@check(48, "c")
def t48c_what_goes_along(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    asks = {"deposit": "20.00", "questions": [{"text": "Which train?"}]}
    a = h46_trip(c, "Ridge walk", START, kit=[{"name": "helmet", "count": 4}], **asks)
    b = h46_trip(c, "Hut weekend", START + days(3), **asks)
    c.fill(a, ann, bo, cy)
    c.fill(b, cy)

    def record(trip, who, holder, **more):
        ok(c.call("POST", f"/trips/{trip}/deposits", dict({"member_id": who.id, "held_by": holder.id}, **more), c.chair), 200)

    def paid(trip, who):
        rows = ok(c.call("GET", f"/trips/{trip}/deposits", None, c.chair), 200).get("deposits") or []
        rows = [(d.get("paid_pence"), d.get("held_by")) for d in rows if d.get("member_id") == who.id]
        return rows[0] if rows and rows[0][0] else None

    # Cy has a deposit on both trips: a recorded deposit stays after dropping out (ticket 42)
    record(b, cy, ann, amount="5.00")
    ok(c.dropout(b, cy), 200)
    record(a, cy, bo)
    record(a, ann, bo)
    ok(c.call("PUT", f"/trips/{a}/answers", {"answers": {"1": "The slow one"}}, ann), 200)
    ok(c.call("POST", f"/trips/{a}/kit/take", {"name": "helmet", "count": 1}, ann), 200)
    ok(c.call("PUT", f"/trips/{a}/leader", {"member_id": ann.id}, c.chair), 200)

    h46_status(h46_transfer(c, a, ann, to=b), "going", what="a transfer")
    need(paid(b, ann) == (2000, bo.id) and paid(a, ann) is None,
         f"the deposit did not go along: there {paid(b, ann)}, here {paid(a, ann)}")
    mine = ok(c.call("GET", f"/trips/{b}/answers", None, ann), 200).get("answers")
    need(isinstance(mine, dict) and not any(mine.values()), f"the answers went along to the other trip: {mine}")
    # ticket 36: what they had taken or been given on the trip they left is free at once
    v = c.view(a)
    need([k.get("free") for k in v.get("kit") or []] == [4], "the kit of somebody who changed trips is not free")
    need(v.get("leader_id") is None and c.view(b).get("leader_id") is None, "somebody who changed trips still leads")

    h46_status(h46_transfer(c, a, cy, to=b), "going", what="a transfer of somebody with two deposits")
    need(paid(b, cy) == (500, ann.id) and paid(a, cy) == (2000, bo.id),
         f"with one recorded on each trip, the deposits did not stay: there {paid(b, cy)}, here {paid(a, cy)}")

    # the costs of the trip that is left: early they are not shared, in the last hours they are
    goal = h46_trip(c, "Sunday walk", START + days(9))
    for title, starts, want in (("Coast walk", START + days(5), {bo.id: 450, cy.id: 450}),
                                ("Tonight's walk", T0 + hours(10), {ann.id: 300, bo.id: 300, cy.id: 300})):
        t = h46_trip(c, title, starts)
        c.fill(t, ann, bo, cy)
        ok(c.call("POST", f"/trips/{t}/costs", {"description": "Bus", "amount": "9.00", "paid_by": bo.id}, c.chair), 201)
        h46_status(h46_transfer(c, t, ann, to=goal), "going", what="a transfer")
        need(h46_owes(c, t) == want, f"after a transfer off {title} its costs are owed as {h46_owes(c, t)}, not {want}")
        ok(c.dropout(goal, ann), 200)


@check(48, "r")
def t48r_the_other_trips_limit(c):
    """Ticket 17: a waiting list that is full refuses. Then both trips stay exactly as they were."""
    ann, bo, cy, dee, eve, fay = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North", "Fay Orr")
    a = h46_trip(c, "Ridge walk", START, places=4)
    b = h46_trip(c, "Hut weekend", START + days(3), places=1, reserve_limit=1)
    c.fill(a, bo)
    ok(c.signup(a, ann, guest_name="Tom Gale", guest_diet="vegan", bed=False), 200)
    c.fill(a, cy)
    for n, p in enumerate((dee, eve), 1):
        h46_status(c.signup(a, p), "waiting", n)
    c.fill(b, fay)
    h46_status(c.signup(b, cy), "waiting", 1)
    before = h46_booked(c, a), h46_booked(c, b)
    mark = c.mark()
    for who in (ann, dee):                              # one going, one first in line
        refused(h46_transfer(c, a, who, to=b), 409)
        c.quiet(1)
        need((h46_booked(c, a), h46_booked(c, b)) == before,
             f"a transfer refused because the waiting list is full changed who is booked, or the order ({who})")
    need(not c.since(mark, trip=True), "a refused transfer sent a mail")


@check(48, "s")
def t48s_a_cook_with_a_guest(c):
    """Ticket 06 and before it: a cook who is no longer going is no longer the cook, and the contacts hear.
    Ticket 18: what was said about the guest is kept."""
    ann, bo = c.members("Ann Lee", "Bo King")
    olive = c.member("Olive Oak", organiser=True)
    a = h46_trip(c, "Ridge walk", START)
    b = h46_trip(c, "Hut weekend", START + days(3))
    h46_contacts(c, a, c.chair, olive)
    ok(c.signup(a, ann, guest_name="Tom Gale", guest_diet="vegan"), 200)
    c.fill(a, bo)
    meal = ok(c.call("POST", f"/trips/{a}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), 201)["id"]
    ok(c.call("POST", f"/trips/{a}/meals/{meal}/volunteer", {"role": "cook"}, ann), 200)

    def row():
        rows = ok(c.call("GET", f"/trips/{a}/meals", None, c.chair), 200).get("meals") or []
        return [m for m in rows if m.get("id") == meal][0]
    need(row().get("cook") == ann.id, "the member who volunteered is not the cook")
    mark = c.mark()
    h46_status(h46_transfer(c, a, ann, to=b), "going", what="a transfer")
    m = row()
    need(m.get("cook") is None and m.get("cook_name") is None, "somebody who changed trips is still a meal's cook")
    need(m.get("headcount") == 1, f"the meal's headcount is {m.get('headcount')}, not 1")
    for p in (c.chair, olive):
        need(c.wait(lambda: c.since(mark, p, "meal_cook_gone")), f"no meal_cook_gone went to the contact {p}")
    need(h46_entry(c, b, ann).get("guest_diet") == "vegan", "the guest's diet was lost on the way to the other trip")


# ---------------------------------------------------------------- 49 enough people to go ahead
def h46_too_few(c, mark, who=None, title=None):
    return [m for m in c.since(mark, who, "too_few") if title is None or title in h46_text(m)]


@check(49, "a", tags=("export",))
def t49a_the_details_and_short_by(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    names = ("needs_at_least", "decide_by", "cancel_if_short", "short_by")

    def details(trip, want, when, who=None, club=None):
        d = club or c
        for v, where in ((d.view(trip, who), "GET /trips/{id}"), (h46_listed(d, trip, who), "GET /trips")):
            need(all(k in v for k in names), f"{where} does not have all of {', '.join(names)}")
            got = tuple(v[k] for k in names)
            need(got == want, f"{when}: {where} has {got} for {', '.join(names)}, not {want}")

    plain = h46_trip(c, "Stroll", START + days(1))
    details(plain, (None, None, False, None), "a trip on which nothing was set")
    t = h46_trip(c, "Coach trip", places=2, needs_at_least=3, decide_by="2027-01-18", cancel_if_short=True)
    details(t, (3, "2027-01-18", True, 3), "nobody going")
    ok(c.signup(t, ann, guest_name="Tom Gale"), 200)
    h46_status(c.signup(t, bo), "waiting", 1)
    details(t, (3, "2027-01-18", True, 1), "one with a guest going, one waiting", ann)
    for p in (ann, bo):
        need(h46_mine(c, t, p).get("short_by") == 1, f"GET /me/trips of {p} does not have short_by 1")
    ok(h46_patch(c, t, places=6), 200)
    need(c.wait(lambda: bo.id in c.going(t)), "with more places the one waiting is not going")
    details(t, (3, "2027-01-18", True, 0), "three people going")
    c.fill(t, cy)
    details(t, (3, "2027-01-18", True, 0), "four people going")
    c.fill(plain, ann)
    need(h46_mine(c, plain, ann).get("short_by", "missing") is None, "GET /me/trips has no short_by null for a trip that needs no number")

    for bad in ({"needs_at_least": 0}, {"needs_at_least": 2.5}, {"needs_at_least": "3"}, {"decide_by": "2027-02-30"},
                {"decide_by": "soon"}, {"cancel_if_short": "yes"}):
        refused(h46_patch(c, t, title="Changed", **bad), 400)
        refused(c.call("POST", "/trips", dict({"title": "Bad", "starts_at": iso(START), "places": 3}, **bad), c.chair), 400)
    need(c.view(t).get("title") == "Coach trip" and "Bad" not in [x.get("title") for x in h46_rows(c)],
         "a refused call changed the trip or made one")
    details(t, (3, "2027-01-18", True, 0), "after refused changes")

    # ticket 33: they come along when the trip is copied, but never the date as it stands
    v = c.view(h46_copy(c, t, START + days(7)))
    need((v.get("needs_at_least"), v.get("cancel_if_short"), v.get("short_by")) == (3, True, 3),
         "a copy does not need the same number of people")
    need(v.get("decide_by") != "2027-01-18", "a copy has the very decide_by of the trip that was copied")

    h46_again(c, export(c), lambda d: details(t, (3, "2027-01-18", True, 0), "after export and import", club=d))

    def old(d):
        rows = h46_rows(d, query="?past=1")
        need(rows, "a club started from an older export lists no trips")
        need(all(tuple(v.get(k, "missing") for k in names) == (None, None, False, None) for v in rows),
             "a trip in an older export needs a number of people")
    h46_again(c, old_export(), old)
    ok(h46_patch(c, t, needs_at_least=None, decide_by=None, cancel_if_short=False), 200)
    details(t, (None, None, False, None), "after everything was cleared")


@check(49, "b", tags=("wording",))
def t49b_told_in_time(c):
    """The day is over at midnight in the club's zone (London, summer time), also for a contact in Bishkek."""
    ann, bo = c.members("Ann Lee", "Bo King")
    olive = c.member("Olive Oak", organiser=True)
    ok(c.call("PATCH", "/me", {"timezone": "Asia/Bishkek"}, olive), 200)
    far = at(2027, 5, 20, 9)
    c.set_now(at(2027, 4, 19, 12))
    short = h46_trip(c, "Coach trip", far, needs_at_least=5, decide_by="2027-04-20")
    enough = h46_trip(c, "Minibus trip", far, needs_at_least=2, decide_by="2027-04-20")
    half = h46_trip(c, "Undecided trip", far, needs_at_least=5)             # one without the other
    started = h46_trip(c, "Early trip", at(2027, 4, 20, 9), needs_at_least=5, decide_by="2027-04-20")
    for t in (short, enough, half, started):
        h46_contacts(c, t, c.chair, olive)
    ok(c.signup(short, ann, guest_name="Tom Gale"), 200)
    c.fill(enough, ann, bo)

    mark = c.mark()
    c.set_now(at(2027, 4, 20, 22, 59))
    c.quiet()
    need(not h46_too_few(c, mark), "too_few was sent before the day was over in the club's time zone")
    c.set_now(at(2027, 4, 20, 23, 0))
    for p in (c.chair, olive):
        need(c.wait(lambda: h46_too_few(c, mark, p)), f"no too_few went to the contact {p} when the day was over")
    m = h46_too_few(c, mark, olive)[0]
    need("Coach trip" in h46_text(m) and h46_has_line(m, "Going: 2") and h46_has_line(m, "Needed: 5"),
         "too_few does not name the trip with the lines 'Going: 2' and 'Needed: 5'")
    need("The trip has been cancelled." not in str(m.get("body")) and c.view(short).get("cancelled") is False,
         "without cancel_if_short the trip was cancelled, or the mail says so")

    # once; nothing for the trip with enough people, though one then drops out
    ok(c.dropout(enough, bo), 200)
    c.set_now(at(2027, 4, 22, 12))
    c.quiet()
    need(len(h46_too_few(c, mark)) == 2, f"{len(h46_too_few(c, mark))} mails of kind too_few were sent, not one to each "
         "of the two contacts of the one trip that was short on the day")

    # another date starts afresh; ticket 38: on a day already over, the contact who set it is left out
    mark = c.mark()
    ok(h46_patch(c, short, decide_by="2027-04-21"), 200)
    need(c.wait(lambda: h46_too_few(c, mark, olive, "Coach trip")), "a decide_by already over did not take effect at once")
    c.quiet()
    need(len(h46_too_few(c, mark)) == 1, "the contact who set a decide_by already over was mailed too, or somebody was twice")
    mark = c.mark()
    ok(h46_patch(c, short, decide_by="2027-04-25"), 200)
    c.set_now(at(2027, 4, 25, 23, 1))
    need(c.wait(lambda: h46_too_few(c, mark, olive) and h46_too_few(c, mark, c.chair)),
         "a new decide_by did not start afresh")


@check(49, "c", tags=("wording", "export"))
def t49c_cancelled_if_short(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    olive = c.member("Olive Oak", organiser=True)
    t = h46_trip(c, "Coach trip", places=1, needs_at_least=3, decide_by="2027-01-12", cancel_if_short=True)
    off = h46_trip(c, "Rained off", needs_at_least=3, decide_by="2027-01-12")
    for x in (t, off):
        h46_contacts(c, x, c.chair, olive)
    c.fill(t, ann)
    h46_status(c.signup(t, bo), "waiting", 1)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair), 200)

    before, mark = h46_log(c), c.mark()
    c.set_now(at(2027, 1, 13, 0, 1))
    need(c.wait(lambda: c.view(t).get("cancelled") is True), "a trip that was short with cancel_if_short was not cancelled")
    for p in (ann, bo):
        need(c.wait(lambda: c.since(mark, p, "cancelled")), f"{p}, who was booked, got no cancelled mail")
    for p in (c.chair, olive):
        need(c.wait(lambda: h46_too_few(c, mark, p, "Coach trip")), f"no too_few went to the contact {p}")
        need(h46_has_line(h46_too_few(c, mark, p)[0], "The trip has been cancelled."),
             "too_few does not have the line 'The trip has been cancelled.'")
    need(not h46_new_entries(before, h46_log(c)), "GET /log has an entry though no organiser cancelled the trip")
    need(not h46_too_few(c, mark, title="Rained off"), "too_few was sent about a trip that was cancelled already")

    # restored, it stays on, also in a club started again from the export
    ok(c.call("POST", f"/trips/{t}/restore", {}, c.chair), 200)
    c.quiet()
    need(c.view(t).get("cancelled") is False and c.going(t) == [ann.id], "a trip restored after this did not stay on")
    need(len(h46_too_few(c, mark, title="Coach trip")) == 2, "restoring the trip sent too_few again")

    def again(d):
        d.quiet()
        need(d.view(t).get("cancelled") is False and not d.since(kind="too_few"),
             "after export and import a trip already decided was decided again")
    h46_again(c, export(c), again)

    # unless it is given a new date
    ok(h46_patch(c, t, decide_by="2027-01-14"), 200)
    c.set_now(at(2027, 1, 15, 0, 1))
    need(c.wait(lambda: c.view(t).get("cancelled") is True), "a new decide_by on a restored trip did not count")

    # cancelled when its day ended: decided when it is restored
    mark = c.mark()
    ok(c.call("POST", f"/trips/{off}/restore", {}, c.chair), 200)
    need(c.wait(lambda: h46_too_few(c, mark, olive, "Rained off")),
         "a trip that was cancelled when its day ended was not decided when it was restored")


# ----------------------------------------------------------------- 50 the same walk every week
def h46_series(c, title, starts, every, times, **details):
    j = ok(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": 4,
                                          "repeat": {"every_days": every, "times": times}}, **details), c.chair), 201)
    ids = j.get("ids")
    need(isinstance(ids, list) and len(ids) == times and len(set(ids)) == times,
         f"POST /trips with repeat gave the ids {ids!r}, not {times} of them")
    need(j.get("id") == ids[0], "the id in the reply is not the first of ids")
    return ids


@check(50, "a")
def t50a_made_in_one_go(c):
    before = h46_log(c)
    details = {"meeting_point": "Car park by the church", "reserve_limit": 3, "grade": "easy", "distance_km": 7.5,
               "places_kept": 1, "needs_at_least": 2}
    ids = h46_series(c, "Sunday walk", at(2027, 3, 21, 9), 7, 3, deposit="20.00", kit=[{"name": "helmet", "count": 2}],
                     answers_by="2027-03-20", deposit_by="2027-03-01", decide_by="2027-02-26", **details)
    # the clocks change on 28 March: 9 o'clock in London each time
    starts = [at(2027, 3, 21, 9), at(2027, 3, 28, 8), at(2027, 4, 4, 8)]
    dates = [("2027-03-20", "2027-03-01", "2027-02-26"), ("2027-03-27", "2027-03-08", "2027-03-05"),
             ("2027-04-03", "2027-03-15", "2027-03-12")]
    for n, t in enumerate(ids):
        v = c.view(t)
        need(h46_when(v.get("starts_at")) == starts[n], f"trip {n + 1} starts at {v.get('starts_at')}, not {iso(starts[n])}")
        need(v.get("series") == ids[0], f"trip {n + 1} has series {v.get('series')!r}, not the id of the first")
        got = tuple(v.get(k) for k in ("answers_by", "deposit_by", "decide_by"))
        need(got == dates[n], f"trip {n + 1} has answers_by, deposit_by and decide_by {got}, not {dates[n]}")
        want = dict(details, title="Sunday walk", places=4, deposit_pence=2000)
        for k, x in want.items():
            need(v.get(k) == x, f"trip {n + 1} has {k} {v.get(k)!r}, not {x!r}")
        need([(k.get("name"), k.get("count")) for k in v.get("kit") or []] == [("helmet", 2)], f"trip {n + 1} lacks the kit")
    made = [e.get("trip_id") for e in h46_new_entries(before, h46_log(c))]
    need(sorted(made, key=str) == sorted(ids, key=str), f"GET /log has entries for the trips {made}, not one for each of {ids}")

    count = len(h46_rows(c))
    for bad in ({"every_days": 0, "times": 3}, {"every_days": 367, "times": 3}, {"every_days": 1.5, "times": 3},
                {"every_days": 7, "times": 1}, {"every_days": 7, "times": 53}, {"every_days": "7", "times": 3},
                {"every_days": 7}, 7):
        refused(c.call("POST", "/trips", {"title": "Bad", "starts_at": iso(START), "places": 4, "repeat": bad}, c.chair), 400)
    need(len(h46_rows(c)) == count, "a refused repeat made a trip")
    ids = h46_series(c, "Yearly walk", at(2027, 6, 1, 9), 366, 2)           # the edge of what is allowed
    need(h46_when(c.view(ids[1]).get("starts_at")) == at(2028, 6, 1, 9), "366 days after 1 June 2027 is not 1 June 2028")

    reply = ok(c.call("POST", "/trips", {"title": "Once", "starts_at": iso(START), "places": 4}, c.chair), 201)
    need("ids" not in reply, "POST /trips without repeat has ids in its reply")
    need(c.view(reply["id"]).get("series", "missing") is None, "a trip made without repeat does not have series null")


@check(50, "b", tags=("export",))
def t50b_each_a_trip_of_its_own(c):
    ann = c.member("Ann Lee")
    ids = h46_series(c, "Tuesday walk", START, 7, 3)
    other = h46_series(c, "Thursday walk", START + days(2), 7, 2)
    single = h46_trip(c, "Stroll", START + days(1))

    def lists(d, who, when):
        for x in (ids, other):
            need(h46_ids(d, f"?series={x[0]}", who) == x, f"{when}: GET /trips?series=N does not list that series, soonest first")
        need([h46_listed(d, t, who).get("series", "missing") for t in ids + other + [single]] ==
             [ids[0]] * 3 + [other[0]] * 2 + [None], f"{when}: GET /trips does not show the series of each trip")
    lists(c, ann, "as created")
    need(h46_ids(c, "?series=99999", ann) == [], "a number that no series has does not give an empty list")
    refused(c.call("GET", "/trips?series=weekly", None, ann), 400)

    ok(h46_patch(c, ids[1], title="Tuesday picnic", places=9), 200)
    c.fill(ids[1], ann)
    got = [(v.get("title"), v.get("places"), v.get("places_taken")) for v in map(c.view, ids)]
    need(got == [("Tuesday walk", 4, 0), ("Tuesday picnic", 9, 1), ("Tuesday walk", 4, 0)],
         f"changing and booking one trip of a series did not leave the others alone: {got}")
    copy = ok(c.call("POST", f"/trips/{ids[1]}/copy", {"starts_at": iso(START + days(30))}, c.chair), 201)["id"]
    need(c.view(copy).get("series", "missing") is None, "a copy of a trip in a series does not have series null")
    lists(c, ann, "after changing, booking and copying one")

    h46_again(c, export(c), lambda d: lists(d, d.chair, "after export and import"))

    def old(d):
        rows = h46_rows(d, query="?past=1")
        need(rows, "a club started from an older export lists no trips")
        need(all(v.get("series", "missing") is None for v in rows), "a trip in an older export is in a series")
    h46_again(c, old_export(), old)

    c.set_now(START + hours(2))
    need(h46_ids(c, f"?series={ids[0]}", ann) == ids[1:], "GET /trips?series=N lists a trip that has started")
    need(sorted(h46_ids(c, f"?series={ids[0]}&past=1", ann)) == sorted(ids),
         "GET /trips?series=N&past=1 does not list the whole series")


@check(50, "c")
def t50c_cancel_the_rest(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    ids = h46_series(c, "Tuesday walk", START, 7, 4)
    other = h46_series(c, "Thursday walk", START + days(2), 7, 2)
    single = h46_trip(c, "Stroll", START + days(1))
    for t in ids:
        c.fill(t, ann)
    c.fill(ids[3], bo)

    def cancelled(*trips):
        return [c.view(t).get("cancelled") for t in trips]

    def cancel(trip, **body):
        return c.call("POST", f"/trips/{trip}/cancel", body, c.chair)

    for bad in ("all", 1, True):
        refused(cancel(ids[1], series=bad), 400)
    need(cancelled(*ids) == [False] * 4, "a refused cancel cancelled a trip")
    ok(cancel(ids[2]), 200)
    need(cancelled(*ids) == [False, False, True, False], "cancel without series did not cancel just that trip")
    need(c.wait(lambda: c.since((), ann, "cancelled")), "a cancelled trip sent no cancelled mail")
    c.quiet(1)

    # the second and what follows; the third is cancelled already
    before, mark = h46_log(c), c.mark()
    ok(cancel(ids[1], series="rest"), 200)
    need(cancelled(*ids) == [False, True, True, True], f"after cancel with rest on the second, cancelled is {cancelled(*ids)}")
    need(cancelled(single, *other) == [False] * 3, "cancel with rest cancelled a trip outside the series")
    need(c.wait(lambda: len(c.since(mark, ann, "cancelled")) >= 2 and c.since(mark, bo, "cancelled")),
         "not every booking on the trips now cancelled got its cancelled mail")
    c.quiet(2)
    got = len(c.since(mark, ann, "cancelled")), len(c.since(mark, bo, "cancelled"))
    need(got == (2, 1), f"cancel with rest sent {got} cancelled mails, not 2 to the one booked on both and 1 to the other")
    logged = [e.get("trip_id") for e in h46_new_entries(before, h46_log(c))]
    need(sorted(logged, key=str) == sorted([ids[1], ids[3]], key=str),
         f"GET /log has new entries for the trips {logged}, not one for each trip now cancelled")

    ok(c.call("POST", f"/trips/{ids[3]}/restore", {}, c.chair), 200)
    need(cancelled(*ids) == [False, True, True, False], "restoring one trip of a series did not restore just that one")
    need(c.going(ids[3]) == [ann.id, bo.id], "a trip cancelled with the rest does not have its bookings back")

    ok(cancel(single, series="rest"), 200)
    need(cancelled(single, ids[0], *other) == [True, False, False, False],
         "cancel with rest on a trip in no series did not cancel just that trip")
