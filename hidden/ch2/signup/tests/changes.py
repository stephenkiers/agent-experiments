#!/usr/bin/env python3
"""Hidden checks for the eight change tickets in agent-facing/ch2/signup/changes (experiment Q1).

usage: changes.py <build-dir> [--upto 8] [--no-base] [--only X1,X3] [--jobs 6]

Runs the product's own hidden checks (checks.py) plus the checks for changes 1..upto. One check id
per change: X1 .. X8, each folded from its parts. Same runner and same JSON as checks.py."""
import argparse, json, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks as product  # noqa: E402
from club import (START, T0, Club, Person, days, hours, iso, need, plain_message)  # noqa: E402

BASE = dict(product.CHECKS)
CHANGES = {}
OLD_EXPORT = Path(__file__).resolve().parent / "old-export.json"   # made by the build before any change


def change(n, part_of=None, **attrs):
    def register(fn):
        fn.change = n
        if part_of:
            fn.part_of = part_of
        for k, v in attrs.items():
            setattr(fn, k, v)
        CHANGES[fn.__name__] = fn
        return fn
    return register


def new_trip(c, **body):
    b = {"title": "Winter walk", "starts_at": iso(START), "places": 1}
    b.update(body)
    s, j = c.call("POST", "/trips", b, c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j, f"could not create a trip with {sorted(body)} ({s})")
    return j["id"]


def refused(reply, what, code=None):
    s, j = reply
    need(s == code if code else 400 <= s < 500, f"{what} answered {s}")
    need(plain_message(j), f"{what} was refused without a plain message")


def ok(reply, what, code=200):
    need(reply[0] == code, f"{what} answered {reply[0]}")
    return reply[1]


def listed(c, who):
    s, j = c.call("GET", "/trips", None, who)
    need(s == 200 and isinstance(j, dict), f"GET /trips answered {s}")
    return {x.get("id"): x for x in j.get("trips", [])}


def reloaded(c, doc):
    """A second server, started from an export document."""
    f = c.logs / "export.json"
    f.write_text(json.dumps(doc))
    return Club(c.build, env={"IMPORT_FILE": str(f)})


def from_old_export(c):
    """Start this check's server from the export made before any change. Its one trip has id 1,
    places 1, one member going and one waiting."""
    f = c.logs / "old-export.json"
    shutil.copy(OLD_EXPORT, f)
    c.env["IMPORT_FILE"] = str(f)
    need(c.start(), "the server did not start from an export made before the change: " + c.output()[-300:])
    v = c.view(1)
    need(len(v.get("going") or []) == 1 and len(v.get("waiting") or []) == 1,
         "the bookings in the old export did not come back")
    return v


# ------------------------------------------------------------------------------ 1 meeting point
@change(1)
def X1(c):
    place = "Car park by the church"
    t = new_trip(c, meeting_point=place)
    need(c.view(t).get("meeting_point") == place, "GET /trips/{id} does not show the meeting point")
    t2 = c.trip()
    need(c.view(t2).get("meeting_point") == "", "a trip with no meeting point does not show \"\"")
    a, = c.members("Anna Ash")
    rows = listed(c, a)
    need(rows.get(t, {}).get("meeting_point") == place and rows.get(t2, {}).get("meeting_point") == "",
         "GET /trips does not show the meeting point")
    need(c.view(t, a).get("meeting_point") == place, "a member does not see the meeting point")
    ok(c.call("PATCH", f"/trips/{t2}", {"meeting_point": "Village hall"}, c.chair), "setting a meeting point")
    need(c.view(t2).get("meeting_point") == "Village hall", "PATCH did not set the meeting point")
    ok(c.call("PATCH", f"/trips/{t}", {"meeting_point": ""}, c.chair), "clearing a meeting point")
    need(c.view(t).get("meeting_point") == "", "an empty text did not clear the meeting point")
    ok(c.call("PATCH", f"/trips/{t2}", {"title": "Renamed"}, c.chair), "a change of title")
    need(c.view(t2).get("meeting_point") == "Village hall", "a change of title lost the meeting point")
    refused(c.call("PATCH", f"/trips/{t2}", {"meeting_point": 7}, c.chair), "a number as meeting point")
    refused(c.call("POST", "/trips", {"title": "Long", "starts_at": iso(START), "places": 2,
                                      "meeting_point": "x" * 201}, c.chair), "a 201-character meeting point")


@change(1, part_of="X1")
def X1_export(c):
    place = "Car park by the church"
    t = new_trip(c, meeting_point=place)
    a, = c.members("Anna Ash")
    c.fill(t, a)
    doc = ok(c.call("GET", "/export", None, c.chair), "GET /export")
    need(place in json.dumps(doc), "the export does not carry the meeting point")
    new = reloaded(c, doc)
    try:
        new.up()
        need(new.view(t).get("meeting_point") == place, "the meeting point was lost in export and import")
    finally:
        new.close()


@change(1, part_of="X1", no_start=True)
def X1_old(c):
    need(from_old_export(c).get("meeting_point") == "", "an old trip does not show \"\" as meeting point")


# ------------------------------------------------------------------------------------- 2 copy
@change(2)
def X2(c):
    t = new_trip(c, places=3, title="Ridge walk", meeting_point="Station")
    o = c.member("Olive Oak", organiser=True)
    ok(c.call("PATCH", f"/trips/{t}", {"contacts": [o.id]}, c.chair), "setting contacts")
    a, = c.members("Anna Ash")
    c.fill(t, a)
    j = ok(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, c.chair), "a copy", 201)
    n = (j or {}).get("id")
    need(isinstance(n, int) and n != t, "the copy has no id of its own")
    v = c.view(n)
    need(v.get("title") == "Ridge walk" and v.get("places") == 3, "the copy lost the title or the places")
    need(v.get("meeting_point") == "Station", "the copy lost the meeting point")
    need(v.get("contacts") == [o.id], "the copy lost the contacts")
    need(str(v.get("starts_at", "")).startswith("2027-01-27T10:00"), "the copy has the wrong start time")
    need(v.get("places_taken") == 0 and not v.get("going") and not v.get("waiting"),
         "the copy came with bookings")
    need(c.view(t).get("places_taken") == 1, "copying changed the trip copied")
    ok(c.call("POST", f"/trips/{t}/cancel", None, c.chair), "cancel")
    j = ok(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(14))}, c.chair),
           "a copy of a cancelled trip", 201)
    need(c.view(j["id"]).get("cancelled") is False, "a copy of a cancelled trip is cancelled")
    refused(c.call("POST", f"/trips/{n}/copy", {}, c.chair), "a copy with no start time")
    refused(c.call("POST", f"/trips/{n}/copy", {"starts_at": iso(T0 - days(1))}, c.chair),
            "a copy that starts in the past")
    need(c.call("POST", "/trips/99999/copy", {"starts_at": iso(START)}, c.chair)[0] == 404,
         "a copy of a trip that does not exist did not answer 404")
    need(c.call("POST", f"/trips/{n}/copy", {"starts_at": iso(START)}, a)[0] == 403,
         "a member could copy a trip")


# --------------------------------------------------------------------------------- 3 my trips
def mine(c, who):
    s, j = c.call("GET", "/me/trips", None, who)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("trips"), list), f"GET /me/trips answered {s}")
    return j["trips"]


@change(3)
def X3(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    later = new_trip(c, starts_at=iso(START + days(5)), title="Later", meeting_point="Bridge")
    sooner = c.trip(places=1, title="Sooner")
    off = c.trip(places=2, starts=START + days(2), title="Off")
    c.trip(places=2, starts=START + days(3), title="Not mine")
    c.fill(later, b, a)
    c.fill(sooner, a)
    c.fill(off, a)
    ok(c.call("POST", f"/trips/{off}/cancel", None, c.chair), "cancel")
    need(mine(c, c.chair) == [], "someone with no bookings has trips listed")
    rows = mine(c, a)
    need([r.get("id") for r in rows] == [sooner, later],
         "my trips are not the booked, uncancelled trips, soonest first")
    first, second = rows
    need(first.get("status") == "going" and first.get("title") == "Sooner"
         and first.get("meeting_point") == "" and str(first.get("starts_at", "")).startswith("2027-01-20T10:00"),
         "the entry for a trip I am going on is wrong")
    need("position" not in first, "an entry for a trip I am going on has a position")
    need(second.get("status") == "waiting" and second.get("position") == 1
         and second.get("meeting_point") == "Bridge", "the entry for a trip I am waiting on is wrong")
    rows = mine(c, b)
    need([r.get("id") for r in rows] == [later] and rows[0].get("status") == "going",
         "another member's list is wrong")
    c.set_now(START + hours(1))
    need([r.get("id") for r in mine(c, a)] == [later], "a trip that has started is still listed")
    need(c.call("GET", "/me/trips")[0] in (401, 403), "my trips were shown to someone not logged in")


# ------------------------------------------------------------------------------ 4 edit member
@change(4)
def X4(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=2)
    c.fill(t, a)
    path = f"/members/{a.id}"
    ok(c.call("PATCH", path, {"name": "Anna Birch", "phone": "07700 911111"}, c.chair), "a change of name")
    e = (c.view(t).get("going") or [{}])[0]
    need(e.get("member_id") == a.id and e.get("name") == "Anna Birch" and e.get("phone") == "07700 911111",
         "the new name and phone are not shown")
    refused(c.call("PATCH", path, {"email": " BELLA.Brook@Members.example"}, c.chair),
            "another member's address", 409)
    refused(c.call("PATCH", path, {"name": 7}, c.chair), "a number as a name")
    refused(c.call("PATCH", path, {"email": "not an address"}, c.chair), "a bad address")
    ok(c.call("PATCH", path, {"email": "Anna.Ash@Members.example"}, c.chair),
       "the member's own address written differently")
    ok(c.call("PATCH", path, {"email": "anna.birch@members.example"}, c.chair), "a change of address")
    need(c.call("PATCH", path, {"name": "Me"}, a)[0] in (401, 403), "a member could edit a member")
    old = a.email
    a.email, a.session = "anna.birch@members.example", None
    need(c.view(t, a).get("me", {}).get("status") == "going",
         "after a change of address the member could not log in, or lost a booking")
    mark = c.mark()
    c.call("POST", "/login/request", {"email": old})
    c.quiet(2)
    need(not c.since(mark, kind="login"), "the old address was still sent a login link")
    need(c.call("PATCH", "/members/99999", {"name": "No One"}, c.chair)[0] == 404,
         "editing a member who does not exist did not answer 404")
    ok(c.call("DELETE", f"/members/{b.id}", None, c.chair), "removing a member")
    need(c.call("PATCH", f"/members/{b.id}", {"name": "Gone"}, c.chair)[0] == 404,
         "editing a removed member did not answer 404")
    ok(c.call("PATCH", path, {"email": b.email}, c.chair), "taking the address of a removed member")


# ---------------------------------------------------------------------------- 5 sign-up closes
@change(5, config={"signup_closes_hours": 12})
def X5(c):
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = c.trip(places=2)
    c.set_now(START - hours(13))
    need(c.signup(t, a)[0] == 200, "a sign-up 13 hours before was refused with a 12-hour close")
    c.set_now(START - hours(11))
    refused(c.signup(t, b), "a sign-up 11 hours before, with a 12-hour close,", 409)
    refused(c.signup(t, k, member_id=k.id), "a late sign-up by the member", 409)
    need(c.going(t) == [a.id], "a refused sign-up left a booking")
    need(c.dropout(t, a)[0] == 200, "a drop-out after sign-ups closed was refused")


@change(5, part_of="X5", config={"signup_closes_hours": 0.5})
def X5_part_hours(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=2)
    c.set_now(START - hours(1))
    need(c.signup(t, a)[0] == 200, "a sign-up an hour before was refused with a half-hour close")
    c.set_now(START - hours(0.25))
    refused(c.signup(t, b), "a sign-up 15 minutes before, with a half-hour close,", 409)


@change(5, part_of="X5", config={"signup_closes_hours": -1}, no_start=True)
def X5_negative(c):
    product.refuses_to_start(c)


@change(5, part_of="X5", config={"signup_closes_hours": "soon"}, no_start=True)
def X5_text(c):
    product.refuses_to_start(c)


# ----------------------------------------------------------------------------- 6 waiting limit
@change(6)
def X6(c):
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = new_trip(c, reserve_limit=1)
    plain = c.trip()
    v = c.view(plain)
    need("reserve_limit" in v and v["reserve_limit"] is None, "a trip with no limit does not show null")
    need(c.view(t).get("reserve_limit") == 1 and listed(c, a).get(t, {}).get("reserve_limit") == 1,
         "the limit is not shown")
    c.fill(t, a, b)
    refused(c.signup(t, k), "a sign-up to a full waiting list", 409)
    need(c.waiting(t) == [b.id], "a refused sign-up changed the waiting list")
    ok(c.call("PATCH", f"/trips/{t}", {"reserve_limit": None}, c.chair), "lifting the limit")
    need(c.view(t).get("reserve_limit") is None, "null did not lift the limit")
    need(c.signup(t, k)[0] == 200, "a sign-up was refused after the limit was lifted")
    ok(c.call("PATCH", f"/trips/{t}", {"reserve_limit": 0}, c.chair), "lowering the limit")
    need(c.waiting(t) == [b.id, k.id], "lowering the limit removed people who were waiting")
    none = new_trip(c, reserve_limit=0, places=2, title="No list")
    c.fill(none, a, b)
    refused(c.signup(none, k), "a sign-up to a full trip with no waiting list", 409)
    refused(c.call("POST", "/trips", {"title": "Bad", "starts_at": iso(START), "places": 1,
                                      "reserve_limit": -1}, c.chair), "a limit below 0")
    refused(c.call("PATCH", f"/trips/{none}", {"reserve_limit": "two"}, c.chair), "a limit in words")
    need(c.view(none).get("reserve_limit") == 0, "a refused change altered the limit")
    j = ok(c.call("POST", f"/trips/{none}/copy", {"starts_at": iso(START + days(7))}, c.chair), "a copy", 201)
    need(c.view(j["id"]).get("reserve_limit") == 0, "a copy does not have the same limit")


@change(6, part_of="X6")
def X6_export(c):
    t = new_trip(c, reserve_limit=1)
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    c.fill(t, a, b)
    doc = ok(c.call("GET", "/export", None, c.chair), "GET /export")
    new = reloaded(c, doc)
    try:
        new.up()
        need(new.view(t).get("reserve_limit") == 1, "the limit was lost in export and import")
        k.session = None
        refused(new.signup(t, k), "after import, a sign-up to a full waiting list", 409)
    finally:
        new.close()


@change(6, part_of="X6", no_start=True)
def X6_old(c):
    v = from_old_export(c)
    need("reserve_limit" in v and v["reserve_limit"] is None, "an old trip does not show a null limit")


# ----------------------------------------------------------------------------------- 7 reopen
@change(7)
def X7(c):
    t, a, (b, k) = product.full_trip(c)
    ok(c.call("POST", f"/trips/{t}/cancel", None, c.chair), "cancel")
    need(c.view(t).get("cancelled") is True, "the trip was not cancelled")
    c.quiet(1.5)
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/reopen", None, c.chair), "reopen")
    need(c.view(t).get("cancelled") is False, "the trip is still cancelled after reopen")
    need(c.going(t) == [a.id] and c.waiting(t) == [b.id, k.id], "the bookings are not as before")
    need(c.wait(lambda: all(c.since(mark, p, "reopened") for p in (a, b, k))),
         "not everyone booked was told the trip is back on")
    c.quiet(2)
    need(all(len(c.since(mark, p, "reopened")) == 1 for p in (a, b, k)), "someone was told more than once")
    need(not c.since(mark, c.chair, "reopened"), "someone not booked was told")
    m = c.since(mark, a, "reopened")[0]
    need("Winter walk" in str(m.get("subject", "")) + str(m.get("body", "")), "the email does not name the trip")
    d = c.member("Dora Dale")
    s, j = c.signup(t, d)
    need(s == 200 and j.get("status") == "waiting", "a sign-up to a reopened trip did not work")
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/reopen", None, c.chair), "reopening an open trip")
    c.quiet(2)
    need(not c.since(mark, kind="reopened"), "reopening an open trip sent email")
    need(c.call("POST", f"/trips/{t}/reopen", None, a)[0] == 403, "a member could reopen a trip")
    need(c.call("POST", "/trips/99999/reopen", None, c.chair)[0] == 404,
         "reopening a trip that does not exist did not answer 404")


@change(7, part_of="X7")
def X7_started(c):
    t = c.trip(places=2)
    ok(c.call("POST", f"/trips/{t}/cancel", None, c.chair), "cancel")
    c.set_now(START + hours(1))
    refused(c.call("POST", f"/trips/{t}/reopen", None, c.chair), "reopening after the start time", 409)
    need(c.view(t).get("cancelled") is True, "a refused reopen changed the trip")


# ------------------------------------------------------------------------------------ 8 stats
KEYS = ("members", "upcoming_trips", "places", "places_taken", "waiting")


def stats(c):
    s, j = c.call("GET", "/stats", None, c.chair)
    need(s == 200 and isinstance(j, dict), f"GET /stats answered {s}")
    need(all(type(j.get(k)) is int for k in KEYS), "a number is missing from the stats")
    return [j[k] for k in KEYS]


@change(8)
def X8(c):
    zero = stats(c)
    need(zero[1:] == [0, 0, 0, 0] and zero[0] >= 1, "the stats of an empty club are wrong")

    def moved():
        return [now - then for now, then in zip(stats(c), zero)]

    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = c.trip(places=3)
    t2 = c.trip(places=1, starts=START + days(1), title="Next day")
    off = c.trip(places=5, starts=START + days(2), title="Off")
    need(c.signup(t, a, guest_name="Pat Guest")[0] == 200, "a sign-up with a guest was refused")
    c.fill(t2, b, k)
    c.fill(off, a)
    ok(c.call("POST", f"/trips/{off}/cancel", None, c.chair), "cancel")
    need(moved() == [3, 2, 4, 3, 1], f"stats moved by {moved()}, not [3, 2, 4, 3, 1] (" + ", ".join(KEYS) + ")")
    ok(c.call("DELETE", f"/members/{k.id}", None, c.chair), "removing a member")
    need(moved() == [2, 2, 4, 3, 0], f"after a member left, stats moved by {moved()}, not [2, 2, 4, 3, 0]")
    c.set_now(START + hours(1))
    need(moved() == [2, 1, 1, 1, 0], f"after one trip started, stats moved by {moved()}, not [2, 1, 1, 1, 0]")
    need(c.call("GET", "/stats", None, a)[0] == 403, "a member could read the stats")


# -------------------------------------------------------------------------------------- running
def run(build, upto=8, base=True, only=None, jobs=6):
    product.CHECKS.clear()
    if base:
        product.CHECKS.update(BASE)
    product.CHECKS.update({n: f for n, f in CHANGES.items() if f.change <= upto})
    return product.run(Path(build).resolve(), only, None, jobs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--upto", type=int, default=8)
    ap.add_argument("--no-base", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    out = run(a.build, a.upto, not a.no_base, set(a.only.split(",")) if a.only else None, a.jobs)
    print(json.dumps(out, indent=1))
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
