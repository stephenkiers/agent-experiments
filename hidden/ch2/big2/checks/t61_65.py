"""Checks for tickets 61 to 65: finding a trip, the day booking opens, a guest who is not coming, a budget,
and members in the log. Long-range tickets here: 62 (r, s), 63 (r, s), 64 (r, s) and 65 (r, s)."""
import json
import re
from datetime import datetime

from lib import *  # noqa: F401,F403

H61_BISHKEK, H61_ROATAN = "Asia/Bishkek", "America/Tegucigalpa"
H61_DESK = "desk@club.example"


# ----------------------------------------------------------------------------------- helpers
def h61_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h61_lines(m):
    return [x.strip() for x in str(m.get("body", "")).splitlines()]


def h61_when(value):
    try:
        return datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def h61_trip(c, title="Ridge walk", starts=START, places=6, **details):
    s, j = c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **details), c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j,
         f"POST /trips with {sorted(details)} answered {s}, not 201 with an id")
    return j["id"]


def h61_patch(c, trip, **body):
    s, j = c.call("PATCH", f"/trips/{trip}", body, c.chair)
    need(s == 200, f"PATCH /trips/{{id}} with {body} answered {s}, not 200 {str(j)[:150]}")


def h61_post(c, trip, what, body, who):
    return c.call("POST", f"/trips/{trip}/{what}", body, who)


def h61_zoned(c, name, zone):
    p = c.member(name)
    ok(c.call("PATCH", "/me", {"timezone": zone}, p), 200)
    return p


def h61_no(reply, status, what):
    """A refusal with this status, and a plain message unless it is a 404."""
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    if status != 404:
        need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(),
             f"{what}: the refusal has no message")
    return j if isinstance(j, dict) else {}


def h61_yes(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h61_is(reply, status, position=None, what="a sign-up"):
    j = h61_yes(reply, what)
    need(j.get("status") == status and (position is None or j.get("position") == position),
         f"{what} answered {j}, not {status}" + (f" with position {position}" if position else ""))


def h61_same(p):
    """The same person, not logged in yet, for a club started from an export."""
    return Person(p.name, p.email, p.phone, p.id)


def h61_again(c, doc, fn):
    d = reloaded(c, doc)
    try:
        return fn(d)
    finally:
        d.close()


def h61_list(c, who=None, query=""):
    j = h61_yes(c.call("GET", "/trips" + query, None, who or c.chair), f"GET /trips{query}")
    need(isinstance(j.get("trips"), list), f"GET /trips{query} has no list of trips")
    return j


def h61_ids(c, who=None, query=""):
    return [t.get("id") for t in h61_list(c, who, query)["trips"]]


def h61_views(c, trip, who):
    """The trip as GET /trips/{id} and as GET /trips has it."""
    rows = [t for t in h61_list(c, who)["trips"] if t.get("id") == trip]
    need(len(rows) == 1, f"GET /trips does not list trip {trip} once")
    return ("GET /trips/{id}", c.view(trip, who)), ("GET /trips", rows[0])


def h61_shows(c, trip, who, field, want, when=""):
    for where, v in h61_views(c, trip, who):
        need(field in v, f"a trip on {where} has no {field}")
        got = h61_when(v[field]) if isinstance(want, datetime) else v[field]
        need(got == want and type(got) is type(want),
             f"{field} on {where} for {who} is {v[field]!r}, not {iso(want) if isinstance(want, datetime) else repr(want)} {when}")


def h61_row(c, trip, who, part="going"):
    rows = [e for e in c.view(trip).get(part) or [] if e.get("member_id") == who.id]
    need(len(rows) == 1, f"{who} is not once in `{part}` of trip {trip}")
    return rows[0]


def h61_booked(c, trip):
    v = c.view(trip)
    return [[(e.get("member_id"), e.get("guest_name")) for e in v.get(part) or []] for part in ("going", "waiting")]


def h61_status(c, trip, who):
    rows = ok(c.call("GET", "/me/trips", None, who), 200).get("trips") or []
    return next((t.get("status") for t in rows if t.get("id") == trip), None)


def h61_cost(c, trip, who, amount, description="Hut", **more):
    j = h61_yes(h61_post(c, trip, "costs", dict({"description": description, "amount": amount, "paid_by": who.id}, **more),
                         who), f"{who} recording a cost of {amount}", 201)
    return j.get("id")


def h61_drop_cost(c, trip, cost):
    h61_yes(c.call("DELETE", f"/trips/{trip}/costs/{cost}", None, c.chair), "deleting a cost")


def h61_owes(c, trip):
    j = ok(c.call("GET", f"/trips/{trip}/settlement", None, c.chair), 200)
    return {s.get("member_id"): s.get("owes_pence") for s in j.get("shares") or [] if s.get("owes_pence")}


def h61_leaves(c, who):
    h61_yes(c.call("DELETE", f"/members/{who.id}", None, c.chair), f"taking {who} out of the club")


def h61_guest_off(c, trip, who, **body):
    return h61_post(c, trip, "guest/remove", body, who)


def h61_off_going(c, trip, who):
    h61_is(h61_guest_off(c, trip, who), "going", what=f"{who} taking their guest off")


def h61_count(c, mark, kind, want, what):
    """Exactly want = {person or address: number} mails of this kind since mark, and none to anybody else."""
    want = {(p.email if isinstance(p, Person) else p).lower(): n for p, n in want.items() if n}

    def got():
        tally = {}
        for m in c.since(mark, kind=kind):
            to = str(m.get("to")).strip().lower()
            tally[to] = tally.get(to, 0) + 1
        return tally
    if want:
        c.wait(lambda: all(got().get(k, 0) >= n for k, n in want.items()))
        need(all(got().get(k, 0) >= n for k, n in want.items()), f"{what}: mails of kind {kind} are {got()}, not {want}")
    c.quiet(2)
    need(got() == want, f"{what}: mails of kind {kind} are {got()}, not {want}")


def h61_pairs(value):
    """Every (key, plain value) anywhere in the export."""
    if isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(v, (dict, list)):
                yield str(k), v
            yield from h61_pairs(v)
    elif isinstance(value, list):
        for v in value:
            yield from h61_pairs(v)


def h61_whole_pence(doc, pence, what):
    """Rule of ticket 05: the amount is whole pence in a field ending in _pence, and nowhere is it pounds."""
    pairs = list(h61_pairs(doc))
    need(any(k.endswith("_pence") and type(v) is int and v == pence for k, v in pairs),
         f"the export has no field ending in _pence with {pence} for {what}")
    pounds = (f"{pence / 100:.2f}", pence / 100)
    need(not any(type(v) in (str, float) and v in pounds for k, v in pairs), f"the export has {what} in pounds")


# the log
def h61_log(c, query=""):
    j = h61_yes(c.call("GET", "/log" + query, None, c.chair), f"GET /log{query}")
    rows = next((v for v in j.values() if isinstance(v, list)), None)
    need(rows is not None, "GET /log has no list of entries")
    return [e for e in rows if isinstance(e, dict)]


def h61_new(c, act):
    """The entries GET /log gains by act()."""
    left = [json.dumps(e, sort_keys=True) for e in h61_log(c)]
    act()
    new = []
    for e in h61_log(c):
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            new.append(e)
    return new


H61_ANY = object()


def h61_low(value):
    return value.strip().lower() if isinstance(value, str) else value


def h61_logged(c, what, act, by, member, trip, own):
    """act() must succeed and add exactly one entry, with these values."""
    def do():
        s, j = act()
        need(200 <= s < 300, f"{what}: expected 2xx, got {s} {str(j)[:160]}")
    new = h61_new(c, do)
    need(len(new) == 1, f"{what} added {len(new)} entries to GET /log, not one")
    e = new[0]
    need(h61_low(e.get("by")) == by.email.lower(), f"{what}: `by` is {e.get('by')!r}, not {by.email}")
    want = member.email.lower() if member else None
    need("member" in e and h61_low(e["member"]) == want, f"{what}: `member` is {e.get('member')!r}, not {want!r}")
    if trip is not H61_ANY:
        need("trip_id" in e and e["trip_id"] == trip, f"{what}: `trip_id` is {e.get('trip_id')!r}, not {trip!r}")
    need(isinstance(e.get("action"), str) and e["action"].strip(), f"{what}: the entry has no `action`")
    need(e.get("own") is own, f"{what}: `own` is {e.get('own', 'missing')!r}, not {own}")
    return e


def h61_silent(c, what, act):
    new = h61_new(c, act)
    need(not new, f"{what} added {len(new)} entries to GET /log, not none")


# ------------------------------------------------------------------------------ 61 find a trip
@check(61, "a", now=at(2027, 4, 1, 12))
def t61a_from_and_to(c):
    """Any of a trip's days (ticket 55) in the range, by the caller's own calendar (rule of ticket 01)."""
    lena = c.member("Lena Lund")
    kim, rosa = h61_zoned(c, "Kim Asan", H61_BISHKEK), h61_zoned(c, "Rosa Diaz", H61_ROATAN)
    late = h61_trip(c, "Late walk", at(2027, 5, 10, 9), grade="hard")
    hut = h61_trip(c, "Hut weekend", at(2027, 4, 30, 8), days=3, grade="hard")
    dawn = h61_trip(c, "Dawn walk", at(2027, 5, 1, 3))

    def found(who, query, want, when=""):
        order = [t for t in h61_ids(c, who, "?past=1") if t in want]
        got = h61_ids(c, who, query)
        need(got == order, f"{who} asking {query} finds the trips {got}, not {order} {when}"
             f"(hut {hut}: 30 April to 2 May, dawn {dawn}, late {late}: 10 May)")
    found(lena, "?from=2027-05-02", {hut, late})
    found(lena, "?to=2027-04-30", {hut})
    found(lena, "?from=2027-05-01&to=2027-05-01", {hut, dawn})
    found(lena, "?from=2027-05-03", {late})
    found(lena, "?from=2027-05-10&to=2027-05-10", {late})
    found(lena, "?from=2027-05-03&to=2027-05-09", set())
    found(lena, "?from=2027-05-01&grade=hard", {hut, late})
    # the dawn walk is on 1 May in Bishkek and on 30 April in Roatan
    found(kim, "?to=2027-04-30", {hut})
    found(kim, "?from=2027-05-01&to=2027-05-01", {hut, dawn})
    found(rosa, "?to=2027-04-30", {hut, dawn})
    found(rosa, "?from=2027-05-01&to=2027-05-01", {hut})

    for bad in ("?from=2027-02-30", "?to=tomorrow", "?from=2027", "?from=2027-05-02&to=2027-05-01"):
        h61_no(c.call("GET", "/trips" + bad, None, lena), 400, f"GET /trips{bad}")

    c.set_now(at(2027, 5, 1, 12))              # the hut weekend has begun and has a day to go
    found(lena, "?from=2027-05-02", {late}, "once the hut weekend has started ")
    found(lena, "?from=2027-05-02&past=1", {hut, late}, "once the hut weekend has started ")


@check(61, "b")
def t61b_words_leader_and_pages(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    a = h61_trip(c, "Ridge walk", START, meeting_point="Church car park")
    b = h61_trip(c, "Night hike", START + days(1))
    d = h61_trip(c, "Church fete stroll", START + days(2), meeting_point="Station")
    e = h61_trip(c, "Long march", START + days(3), meeting_point="Bridge End")
    everything = h61_ids(c, ann)
    need(everything == [a, b, d, e], f"GET /trips lists {everything}, not the trips by their start")

    def found(query, want, more=None):
        j = h61_list(c, ann, query)
        got = [t.get("id") for t in j["trips"]]
        need(got == want, f"GET /trips{query} lists {got}, not {want}")
        if more is None:
            need("more" not in j, f"GET /trips{query}, without limit, has `more`")
        else:
            need(j.get("more") is more, f"GET /trips{query} has more {j.get('more', 'missing')!r}, not {more}")
    found("?q=church", [a, d])
    found("?q=RIDGE", [a, e])                  # a part of "Bridge" too
    found("?q=ridge%20CHURCH", [a])            # one word in the title, the other in the meeting point
    found("?q=church%20ridge", [a])
    found("?q=%20%20", everything)
    found("?q=zebra", [])
    found("", everything)

    c.fill(a, bo)
    c.fill(d, bo)
    for t in (a, d):
        h61_yes(c.call("PUT", f"/trips/{t}/leader", {"member_id": bo.id}, c.chair), "naming a leader")
    found(f"?leader={bo.id}", [a, d])
    found(f"?leader={bo.id}&q=station", [d])
    found(f"?leader={ann.id}", [])
    found("?leader=99999", [])

    found("?limit=2", [a, b], True)
    found("?limit=4", everything, False)
    found("?limit=100", everything, False)
    found(f"?limit=2&after={b}", [d, e], False)
    found(f"?limit=1&after={a}", [b], True)
    found(f"?after={b}", [d, e])
    found(f"?after={e}", [])
    found("?limit=1&q=church", [a], True)
    found("?limit=2&q=church", [a, d], False)
    found(f"?q=church&after={b}", [d])         # after a trip that is not itself found
    for bad in ("?leader=bo", "?limit=0", "?limit=101", "?limit=1.5", "?limit=x", "?after=99999", "?after=x"):
        h61_no(c.call("GET", "/trips" + bad, None, ann), 400, f"GET /trips{bad}")

    c.set_now(START + hours(1))                # the first has started: no longer listed, still a place to go on from
    found(f"?limit=2&after={a}", [b, d], True)


@check(61, "c", config={"emergency_required": True, "signup_closes_day_before": True, "one_trip_at_a_time": True})
def t61c_free(c):
    """free=1 is the truth about signing up now: tickets 16, 34, 47, 53, 55 and the waiting list."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")

    def book(trip, who, status="going"):       # an organiser's sign-up needs no emergency contact
        h61_is(c.signup(trip, c.chair, member_id=who.id), status)
    roomy = h61_trip(c, "One place left", START + days(5), places=2, grade="hard")
    full = h61_trip(c, "Full", START + days(6), places=1)
    kept = h61_trip(c, "Only a kept place", START + days(7), places=1, places_kept=1)
    needs = h61_trip(c, "For the experienced", START + days(9), needs_trips=1)
    mine = h61_trip(c, "Booked already", at(2027, 1, 30, 8))
    clash = h61_trip(c, "The same day", at(2027, 1, 30, 15))
    today = h61_trip(c, "Later today", T0 + hours(6))
    offered = h61_trip(c, "A place on offer", T0 + hours(22), places=1)
    tomorrow = h61_trip(c, "Tomorrow", T0 + hours(23))
    book(roomy, bo)
    book(full, bo)
    book(mine, ann)
    book(offered, bo)
    book(offered, cy, "waiting")
    ok(c.dropout(offered, bo))                 # in the last 24 hours: the place is only offered to Cy
    need(c.wait(lambda: h61_status(c, offered, cy) == "offered"), "the free place was not offered to the one waiting")

    def free(who, query="?free=1"):
        return set(h61_ids(c, who, query))
    got = free(ann)
    need(got == set(), f"free=1 lists {got} for a member who would be refused everywhere for want of an emergency contact")
    ok(c.call("PUT", "/me/emergency", {"name": "Pat Lee", "phone": "07700 123456"}, ann), 200)
    names = {roomy: "one place left", full: "full", kept: "only a kept place", needs: "needs a walk", mine: "booked",
             clash: "clashes", today: "sign-ups closed", offered: "place on offer to another", tomorrow: "tomorrow"}
    mark = c.mark()
    got = free(ann)
    need(got == {roomy, tomorrow}, f"free=1 lists {[names.get(t) for t in got]}, not just the two she would be going on at once")
    got = free(ann, "?free=1&grade=hard")
    need(got == {roomy}, f"free=1 with grade=hard lists {[names.get(t) for t in got]}")

    # an organiser is not refused for want of walks, and is on no other trip that day
    ok(c.call("PUT", "/me/emergency", {"name": "Pat Chair", "phone": "07700 123457"}, c.chair), 200)
    got = free(c.chair)
    need(got == {roomy, needs, mine, clash, tomorrow}, f"free=1 for an organiser lists {[names.get(t) for t in got]}")
    for bad in ("0", "yes", "true"):
        h61_no(c.call("GET", f"/trips?free={bad}", None, ann), 400, f"GET /trips?free={bad}")

    c.quiet(1)
    need(c.view(roomy).get("places_taken") == 1 and c.going(tomorrow) == [] and not c.since(mark, trip=True),
         "asking what is free booked something or sent a mail")
    h61_is(c.signup(roomy, ann), "going", what="signing up for a trip that free=1 listed")
    need(free(ann) == {tomorrow}, "a trip on which the caller now has a booking is still listed by free=1")


# --------------------------------------------------------------------------- 62 booking opens
@check(62, "a", now=at(2027, 4, 1, 12))
def t62a_when_it_opens(c):
    """The rule of ticket 01: the first day begins where each member is."""
    kim, rosa = h61_zoned(c, "Kim Asan", H61_BISHKEK), h61_zoned(c, "Rosa Diaz", H61_ROATAN)
    lena, max_, bo = c.members("Lena Lund", "Max Moor", "Bo King")
    starts = at(2027, 5, 2, 9)
    t = h61_trip(c, "Hut weekend", starts, places=8, places_kept=1, opens_on="2027-04-10")
    full = h61_trip(c, "Small hut", starts, places=1, opens_on="2027-04-10")
    plain = h61_trip(c, "Stroll", starts)
    h61_shows(c, plain, kim, "opens_on", None)
    h61_shows(c, plain, kim, "signup_opens_at", None)
    opens = {kim: at(2027, 4, 9, 18), lena: at(2027, 4, 9, 23), rosa: at(2027, 4, 10, 6)}
    for who, when in opens.items():
        h61_shows(c, t, who, "opens_on", "2027-04-10")
        h61_shows(c, t, who, "signup_opens_at", when)

    for bad in ("2027-02-30", "10 April", "", 20270410, True):
        h61_no(c.call("PATCH", f"/trips/{t}", {"opens_on": bad, "title": "Changed"}, c.chair), 400, f"PATCH with opens_on {bad!r}")
        h61_no(c.call("POST", "/trips", {"title": "Bad", "starts_at": iso(starts), "places": 1, "opens_on": bad}, c.chair),
               400, f"POST /trips with opens_on {bad!r}")
    need(c.view(t).get("title") == "Hut weekend" and c.view(t).get("opens_on") == "2027-04-10", "a refused PATCH changed the trip")

    # an organiser: not for themselves, unless with use_kept; but for somebody else
    h61_no(c.signup(t, c.chair), 409, "an organiser signing up themselves before the day")
    h61_is(c.signup(t, c.chair, member_id=max_.id), "going", what="an organiser signing up somebody else before the day")
    h61_is(c.signup(t, c.chair, use_kept=True), "going", what="an organiser's own sign-up with use_kept")
    h61_is(c.signup(full, c.chair, member_id=bo.id), "going")

    for who, when in opens.items():
        c.set_now(when - minutes(1))
        h61_no(c.signup(t, who), 409, f"{who} signing up a minute before the day begins there")
        h61_no(c.signup(full, who), 409, f"{who} signing up to wait, a minute before the day begins there")
        need(who.id not in c.going(t) + c.waiting(full), "a refused sign-up was booked")
        c.set_now(when)
        h61_is(c.signup(t, who), "going", what=f"{who} signing up as the day begins there")
        h61_is(c.signup(full, who), "waiting", what=f"{who} signing up for a full trip as the day begins there")
        h61_shows(c, t, who, "signup_opens_at", when, "once it is past")

    h61_patch(c, plain, opens_on="2027-04-20")
    h61_no(c.signup(plain, lena), 409, "a sign-up for a trip that has just been given a day")
    h61_patch(c, plain, opens_on=None)
    h61_shows(c, plain, lena, "signup_opens_at", None)
    h61_is(c.signup(plain, lena), "going", what="a sign-up once the day is cleared")


@check(62, "b", config={"signup_closes_hours": 24})
def t62b_bookings_closing_transfer_copy(c):
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor")
    t = h61_trip(c, "Hut weekend", places=3)
    c.fill(t, ann, bo)
    h61_patch(c, t, opens_on="2027-01-16")
    h61_no(c.signup(t, dee), 409, "a sign-up before the day")
    # those who are booked can go on changing their booking
    h61_is(c.signup(t, ann, guest_name="Tom Gale"), "going", what="adding a guest to a booking before the day")
    need(h61_row(c, t, ann).get("guest_name") == "Tom Gale", "a guest added before the day is not on the booking")
    h61_is(c.signup(t, c.chair, member_id=cy.id), "waiting", 1)
    h61_is(c.signup(t, cy, bed=False), "waiting", 1, "somebody waiting changing their booking before the day")
    ok(c.dropout(t, bo))
    need(c.wait(lambda: c.going(t) == [ann.id, cy.id]), "somebody waiting did not move up into a free place before the day")

    # changing over from another trip is a sign-up too (ticket 48)
    other = h61_trip(c, "Stroll", START + days(3))
    c.fill(other, dee)
    h61_patch(c, t, places=6)
    before = h61_booked(c, t), h61_booked(c, other)
    h61_no(h61_post(c, other, "transfer", {"to": t}, dee), 409, "changing over to a trip that is not open yet")
    need((h61_booked(c, t), h61_booked(c, other)) == before, "a refused transfer changed who is booked")

    # ticket 33: a date does not come along to a copy; and since the moved date would be over here, it does
    # not after ticket 70 either
    s, j = c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(at(2027, 1, 11, 18))}, c.chair)
    need(s == 201, f"copying a trip answered {s}")
    h61_shows(c, j["id"], dee, "opens_on", None, "on a copy")
    h61_shows(c, j["id"], dee, "signup_opens_at", None, "on a copy")

    # sign-ups close 24 hours before the start, which is before the day comes
    never = h61_trip(c, "Never open", opens_on="2027-01-20")
    h61_shows(c, never, dee, "signup_closes_at", at(2027, 1, 19, 10))
    h61_shows(c, never, dee, "signup_opens_at", at(2027, 1, 20))
    for now in (at(2027, 1, 19, 9), at(2027, 1, 20, 1)):
        c.set_now(now)
        h61_no(c.signup(never, dee), 409, f"a sign-up at {iso(now)} for a trip that closes before it opens")


@check(62, "c", tags=("wording", "export"))
def t62c_watch(c):
    kim = h61_zoned(c, "Kim Asan", H61_BISHKEK)
    lena, gus, bo, max_, nia, pia = c.members("Lena Lund", "Gus Gray", "Bo King", "Max Moor", "Nia North", "Pia Pond")
    t = h61_trip(c, "Hut weekend", opens_on="2027-01-15")
    off = h61_trip(c, "Rained off", START + days(1), opens_on="2027-01-15")
    soon = h61_trip(c, "Moonlight walk", START + days(2), opens_on="2027-01-19")
    plain = h61_trip(c, "Stroll", START + days(3))

    def watch(trip, who, **body):
        return h61_post(c, trip, "watch", body, who)

    def told(club=c, who=None, mark=()):
        return club.since(mark, who, "signups_open")
    h61_shows(c, t, lena, "watching", False)
    for trip, who in ((t, kim), (t, lena), (t, lena), (t, gus), (t, max_), (off, nia), (soon, pia)):
        h61_yes(watch(trip, who), f"{who} asking to be told")
    h61_shows(c, t, lena, "watching", True)
    h61_shows(c, t, bo, "watching", False)
    for _ in range(2):
        h61_yes(watch(t, gus, watch=False), "no longer asking to be told")
    h61_shows(c, t, gus, "watching", False)

    h61_is(c.signup(t, c.chair, member_id=bo.id), "going")
    h61_is(c.signup(t, c.chair, member_id=max_.id), "going")
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair), 200)
    h61_no(watch(t, bo), 409, "asking on a trip one is booked on")
    h61_no(watch(plain, lena), 409, "asking on a trip that is open")
    h61_no(watch(off, lena), 409, "asking on a cancelled trip")
    h61_yes(watch(off, lena, watch=False), "taking a request back on a cancelled trip")
    h61_no(watch(t, lena, watch="yes"), 400, "a watch that is not true or false")
    h61_no(watch(99999, lena), 404, "asking on a trip that does not exist")
    j = h61_no(c.signup(t, lena), 409, "a sign-up before the day")
    need(re.search(r"(?<!\d)15(?!\d)", j["message"]) and re.search(r"jan|(?<!\d)0?1(?!\d)", j["message"], re.I),
         f"the refusal does not name the day, 15 January: {j['message']!r}")
    doc = export(c)
    c.quiet(1)
    need(not told(), "a signups_open mail went out before any trip opened")

    c.set_now(at(2027, 1, 14, 18, 1))          # 15 January in Bishkek
    need(c.wait(lambda: told(who=kim)), "no signups_open when the day began where the member is")
    need("Hut weekend" in h61_text(told(who=kim)[0]), "the signups_open mail does not name the trip")
    c.quiet(1)
    need(not told(who=lena), "signups_open came before the day began where the member is")
    c.set_now(at(2027, 1, 15, 0, 1))
    need(c.wait(lambda: told(who=lena)), "no signups_open when the day began in the club's time zone")
    h61_shows(c, t, lena, "watching", False, "after the mail")
    # the day is cleared: told at once
    h61_patch(c, soon, opens_on=None)
    need(c.wait(lambda: told(who=pia)), "no signups_open at once when the day was cleared")
    # cancelled when the day came: told when it is restored
    c.quiet()
    need(not told(who=nia), "a cancelled trip told somebody that it had opened")
    ok(c.call("POST", f"/trips/{off}/restore", {}, c.chair), 200)
    need(c.wait(lambda: told(who=nia)), "no signups_open when a trip was restored after its day")
    c.set_now(at(2027, 1, 16, 12))
    h61_count(c, (), "signups_open", {kim: 1, lena: 1, pia: 1, nia: 1},
              "one mail for each request, and none for who took it back or has a booking")

    def again(d):
        d.set_now(at(2027, 1, 13, 12))
        h61_shows(d, t, h61_same(lena), "opens_on", "2027-01-15", "after export and import")
        h61_shows(d, t, h61_same(lena), "watching", True, "after export and import")
        h61_shows(d, t, h61_same(gus), "watching", False, "after export and import")
        d.set_now(at(2027, 1, 15, 0, 1))
        need(d.wait(lambda: told(d, lena)), "after export and import nobody was told that the trip opened")
    c.set_now(at(2027, 1, 13, 12))             # the clock on which the new club starts
    h61_again(c, doc, again)

    def old(d):
        v = d.view(1)
        need("opens_on" in v and v["opens_on"] is None and v.get("signup_opens_at", 0) is None,
             "a trip from an older export has not been open all along")
    h61_again(c, old_export(), old)


# Passes on service/ as it is today: it is about ticket 16 only, which this ticket could break.
@check(62, "r", config={"signup_closes_day_before": True})
def t62r_the_day_before_is_their_own(c):
    """Tickets 01 and 16: sign-ups close at the end of the day before the trip's date where the member is."""
    kim, rosa = h61_zoned(c, "Kim Asan", H61_BISHKEK), h61_zoned(c, "Rosa Diaz", H61_ROATAN)
    t = h61_trip(c, "Hut weekend", at(2027, 5, 2, 3))
    h61_shows(c, t, kim, "signup_closes_at", at(2027, 5, 1, 18))
    h61_shows(c, t, rosa, "signup_closes_at", at(2027, 5, 1, 6))
    c.set_now(at(2027, 5, 1, 12))
    h61_no(c.signup(t, rosa), 409, "a sign-up from Roatan, where the day of the trip has begun")
    h61_is(c.signup(t, kim), "going", what="a sign-up from Bishkek on the day before the trip")
    need(c.going(t) == [kim.id], "the refused sign-up was booked")


# Passes on service/ as it is today: it is about ticket 24 only, which this ticket could break.
@check(62, "s", now=at(2027, 5, 10, 12))
def t62s_the_last_day_to_pay_is_their_own(c):
    """Tickets 01 and 24: the pay-by date is over at midnight at its end where the member is."""
    pete = c.member("Pete Pine")
    kim, rosa = h61_zoned(c, "Kim Asan", H61_BISHKEK), h61_zoned(c, "Rosa Diaz", H61_ROATAN)
    t = h61_trip(c, "Hut weekend", at(2027, 5, 20, 10))
    c.fill(t, pete, kim, rosa)
    h61_cost(c, t, pete, "30.00")
    c.set_now(at(2027, 5, 25, 12))
    h61_yes(h61_post(c, t, "settle", {"pay_by": "2027-06-01"}, c.chair), "settling with a pay-by date")
    c.set_now(at(2027, 6, 1, 17, 58))
    c.quiet(2)
    need(not c.since((), kind="pay_late"), "a pay_late mail went out before 1 June was over anywhere")
    c.set_now(at(2027, 6, 2, 0))
    h61_count(c, (), "pay_late", {kim: 1}, "with 1 June over in Bishkek and not in Roatan")
    c.set_now(at(2027, 6, 2, 6, 1))
    h61_count(c, (), "pay_late", {kim: 1, rosa: 1}, "with 1 June over in Roatan as well")


# ----------------------------------------------------------------------- 63 my guest is not coming
@check(63, "a", config={"signup_closes_hours": 30})
def t63a_the_booking_stays(c):
    ann, bo, cy, dee, eve = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North")
    t = h61_trip(c, "Ridge walk", places=5)
    w = h61_trip(c, "Small hut", START + days(3), places=1)
    h61_is(c.signup(t, ann, guest_name="Tom Gale", guest_diet="vegan", guest_allergies=["peanut"]), "going")
    c.fill(t, bo)
    c.fill(w, bo)
    h61_is(c.signup(w, cy, guest_name="Gil Lane"), "waiting", 1)
    h61_is(c.signup(w, dee, guest_name="Hal Moor"), "waiting", 2)
    h61_is(c.signup(w, eve), "waiting", 3)

    h61_is(h61_guest_off(c, t, ann), "going", what="taking a guest off a booking that is going")
    need(h61_booked(c, t) == [[(ann.id, None), (bo.id, None)], []] and c.view(t).get("places_taken") == 2,
         f"after the guest was taken off the trip has {h61_booked(c, t)}")
    h61_is(h61_guest_off(c, w, cy), "waiting", 1, "taking a guest off a booking that is waiting")

    # for somebody else: organisers only, and with an entry in the log (rule of ticket 31)
    h61_no(h61_guest_off(c, w, bo, member_id=dee.id), 403, "a member taking off somebody else's guest")
    need(h61_row(c, w, dee, "waiting").get("guest_name") == "Hal Moor", "a refused call took the guest off")
    new = h61_new(c, lambda: h61_is(h61_guest_off(c, w, c.chair, member_id=dee.id), "waiting", 2, "an organiser taking off a guest"))
    need(len(new) == 1 and h61_low(new[0].get("by")) == CHAIR and h61_low(new[0].get("member")) == dee.email
         and new[0].get("trip_id") == w, f"an organiser taking off a member's guest added {new} to GET /log")
    need(h61_booked(c, w) == [[(bo.id, None)], [(cy.id, None), (dee.id, None), (eve.id, None)]],
         f"after two guests were taken off the waiting list the trip has {h61_booked(c, w)}")

    # another guest later: nothing said of the first is true of the second
    h61_is(c.signup(t, ann, guest_name="Sue Gale"), "going", what="bringing another guest")
    row = h61_row(c, t, ann)
    need((row.get("guest_name"), row.get("guest_diet"), row.get("guest_allergies")) == ("Sue Gale", "none", []),
         f"the second guest has {row.get('guest_diet')!r} and {row.get('guest_allergies')!r} from the first")

    # what is refused
    h61_no(h61_guest_off(c, t, bo), 409, "a booking without a guest")
    h61_no(h61_guest_off(c, t, eve), 409, "a member with no booking")
    h61_no(h61_guest_off(c, 99999, ann), 404, "a trip that does not exist")
    h61_no(h61_guest_off(c, t, c.chair, member_id=99999), 404, "a member who does not exist")

    # after sign-ups have closed (ticket 04) it still works; and a restored trip has not got the guest back
    h61_is(c.signup(t, bo, guest_name="Kit King"), "going")
    c.set_now(START - hours(28))
    h61_no(c.signup(t, eve), 409, "a sign-up after sign-ups have closed")
    h61_is(h61_guest_off(c, t, ann), "going", what="taking a guest off after sign-ups have closed")
    ok(h61_post(c, t, "cancel", {}, c.chair), 200)
    h61_no(h61_guest_off(c, t, bo), 409, "a cancelled trip")
    ok(h61_post(c, t, "restore", {}, c.chair), 200)
    need(h61_booked(c, t) == [[(ann.id, None), (bo.id, "Kit King")], []],
         f"after cancelling and restoring the trip has {h61_booked(c, t)}")
    c.set_now(START + minutes(1))
    h61_no(h61_guest_off(c, t, bo), 409, "a trip that has started")


@check(63, "b")
def t63b_places_and_money(c):
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor")

    def with_guest(trip, status="going"):
        h61_is(c.signup(trip, ann, guest_name="Tom Gale"), status)
    # the place goes to the first who is waiting
    t = h61_trip(c, "Ridge walk", START + days(5), places=3)
    with_guest(t)
    c.fill(t, bo, cy, dee)
    h61_off_going(c, t, ann)
    need(c.wait(lambda: h61_booked(c, t) == [[(ann.id, None), (bo.id, None), (cy.id, None)], [(dee.id, None)]]),
         f"the guest's place did not go to the first waiting: {h61_booked(c, t)}")
    # somebody waiting now fits into the one free place
    one = h61_trip(c, "Small hut", START + days(6), places=2)
    c.fill(one, bo)
    with_guest(one, "waiting")
    h61_is(h61_guest_off(c, one, ann), "going", what="taking off a guest when one place is free")
    need(h61_booked(c, one) == [[(bo.id, None), (ann.id, None)], []], "somebody who now fits is not going")

    # what has been charged for a bed, and a deposit recorded, stay
    paid = h61_trip(c, "Hut weekend", START + days(7), deposit="20.00")
    ok(c.call("PUT", f"/trips/{paid}/rooms", {"rooms": [{"name": "Oak", "beds": 6, "price": "10.00"}]}, c.chair), 200)
    with_guest(paid)
    ids = h61_yes(h61_post(c, paid, "cabins/charge", {"paid_by": c.chair.id or c.login(c.chair).id}, c.chair), "charging for beds").get("cost_ids")
    h61_yes(h61_post(c, paid, "deposits", {"member_id": ann.id, "held_by": bo.id}, c.chair), "recording a deposit")
    h61_off_going(c, paid, ann)
    rows = ok(c.call("GET", f"/trips/{paid}/costs", None, c.chair), 200).get("costs") or []
    need([(x.get("id"), x.get("amount_pence")) for x in rows] == [(ids[0], 2000)],
         f"a bed cost already charged changed: {[(x.get('id'), x.get('amount_pence')) for x in rows]}, not 2000 for two beds")
    rows = ok(c.call("GET", f"/trips/{paid}/deposits", None, c.chair), 200).get("deposits") or []
    need([(x.get("member_id"), x.get("paid_pence")) for x in rows] == [(ann.id, 4000)], "a deposit already recorded changed")

    # in the last hours the place is only offered, and the guest shares nothing, however late it is
    late = h61_trip(c, "Moor walk", places=3)
    with_guest(late)
    c.fill(late, bo, cy)
    h61_cost(c, late, bo, "9.00")
    need(h61_owes(c, late) == {ann.id: 600, bo.id: 300}, f"with the guest 9.00 is shared {h61_owes(c, late)}")
    c.set_now(START - hours(20))
    h61_is(h61_guest_off(c, late, ann), "going", what="taking a guest off in the last hours")
    need(h61_owes(c, late) == {ann.id: 450, bo.id: 450},
         f"with the guest taken off 20 hours before, 9.00 is shared {h61_owes(c, late)}, not 450 each")
    need(c.wait(lambda: h61_status(c, late, cy) == "offered"), "in the last hours the guest's place was not offered to who waits")
    need(c.going(late) == [ann.id, bo.id], "in the last hours somebody was moved up without being asked")
    h61_is(c.accept(late, cy), "going", what="accepting the guest's place")


# Until 87, from when on a member is mailed about their own guest too.
@check(63, "c", tags=("wording",), until=87)
def t63c_who_is_told(c):
    olive = c.member("Olive Oak", organiser=True)
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    c.login(c.chair)
    t = h61_trip(c, "Ridge walk", places=8)
    w = h61_trip(c, "Small hut", START + days(3), places=1)
    for x in (t, w):
        h61_patch(c, x, contacts=[c.chair.id, olive.id])
    c.fill(w, ann)
    h61_is(c.signup(t, ann, guest_name="Tom Gale"), "going")
    h61_is(c.signup(t, bo, guest_name="Sue Gorse"), "going")
    h61_is(c.signup(t, c.chair, guest_name="Pat Penn"), "going")
    h61_is(c.signup(w, cy, guest_name="Gil Lane"), "waiting", 1)
    c.quiet(1)
    mark = c.mark()
    h61_yes(h61_guest_off(c, t, bo), "taking off one's own guest")
    h61_yes(h61_guest_off(c, t, c.chair), "an organiser taking off their own guest")
    h61_count(c, mark, "guest_off", {}, "for one's own guest")
    h61_yes(h61_guest_off(c, t, c.chair, member_id=ann.id), "an organiser taking off a member's guest")
    h61_yes(h61_guest_off(c, w, c.chair, member_id=cy.id), "an organiser taking off the guest of somebody waiting")
    h61_no(h61_guest_off(c, t, c.chair, member_id=ann.id), 409, "taking off a guest who is off")
    h61_count(c, mark, "guest_off", {ann: 1, cy: 1}, "when an organiser did it")
    for who, guest, title in ((ann, "Tom Gale", "Ridge walk"), (cy, "Gil Lane", "Small hut")):
        text = h61_text(c.since(mark, who, "guest_off")[0])
        need(guest in text and title in text, f"the guest_off mail to {who} does not name the guest and the trip")
    need(not c.since(mark, olive, trip=True) and not c.since(mark, c.chair, trip=True), "the trip's contacts were told")


@check(63, "r")
def t63r_the_guests_kit_and_seat(c):
    """The rule of ticket 36: whoever stops being one of the people going frees their part of what was taken;
    and ticket 39: two seats are for two people."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h61_trip(c, "Ridge walk", kit=[{"name": "helmet", "count": 2}])
    h61_is(c.signup(t, ann, guest_name="Tom Gale"), "going")
    c.fill(t, bo)
    h61_yes(h61_post(c, t, "kit/take", {"name": "helmet", "count": 2}, ann), "taking two helmets with a guest")
    car = h61_yes(h61_post(c, t, "cars", {"seats": 3, "from": "Station", "leaves_at": iso(START - hours(1))}, bo),
                  "offering a lift", 201)["id"]
    h61_yes(h61_post(c, t, f"cars/{car}/ride", {}, ann), "taking two seats with a guest")

    def state():
        kit = [k for k in ok(c.call("GET", f"/trips/{t}/kit", None, ann), 200).get("kit") or [] if k.get("name") == "helmet"]
        cars = [x for x in ok(c.call("GET", f"/trips/{t}/cars", None, ann), 200).get("cars") or [] if x.get("id") == car]
        need(len(kit) == 1 and len(cars) == 1, "the helmet or the car is not listed once")
        return ((kit[0].get("free"), kit[0].get("mine")), cars[0].get("free"),
                [(r.get("member_id"), r.get("seats")) for r in cars[0].get("riders") or []])
    need(state() == ((0, 2), 1, [(ann.id, 2)]), f"with a guest, two helmets and two seats: {state()}")
    h61_yes(h61_guest_off(c, t, ann), "taking the guest off")
    kit, free, riders = state()
    need(kit == (1, 1), f"after the guest was taken off the helmet has free and mine {kit}, not 1 and 1")
    need((free, riders) == (2, [(ann.id, 1)]), f"after the guest was taken off the car has free {free} and riders {riders}")


@check(63, "s")
def t63s_the_guests_food_and_deposit(c):
    """Tickets 18 and 42: a guest is counted under their own diet, and a deposit is due for each person."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h61_trip(c, "Hut weekend", deposit="20.00")
    for p in (ann, bo):
        ok(c.call("PUT", "/diet", {"diet": "none"}, p), 200)
    h61_is(c.signup(t, ann, guest_name="Tom Gale", guest_diet="vegan"), "going")
    c.fill(t, bo)
    for name, kind in (("Curry", "dinner"), ("Porridge", "breakfast")):
        ok(h61_post(c, t, "meals", {"name": name, "kind": kind, "ingredients": [
            {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), 201)

    def meals():
        rows = ok(c.call("GET", f"/trips/{t}/meals", None, c.chair), 200).get("meals") or []
        need(len(rows) == 2, f"the trip has {len(rows)} meals, not 2")
        return [(m.get("headcount"), (m.get("diets") or {}).get("vegan", 0)) for m in rows]

    def due():
        rows = h61_yes(c.call("GET", f"/trips/{t}/deposits", None, c.chair), "GET /trips/{id}/deposits").get("deposits") or []
        return {e.get("member_id"): e.get("due_pence") for e in rows}
    need(meals() == [(3, 1), (3, 1)] and due() == {ann.id: 4000, bo.id: 2000}, "the guest was not counted to begin with")
    h61_yes(h61_guest_off(c, t, ann), "taking the guest off")
    need(meals() == [(2, 0), (2, 0)], f"without the vegan guest the meals' headcount and vegans are {meals()}, not 2 and 0")
    need(due() == {ann.id: 2000, bo.id: 2000}, f"without the guest the deposits due are {due()}, not one each")


# ----------------------------------------------------------------------------------- 64 a budget
def h61_budget(c, trip, who=None, query=""):
    j = ok(c.call("GET", f"/trips/{trip}/costs{query}", None, who or c.chair), 200)
    need("budget" in j, "GET /trips/{id}/costs has no `budget`")
    b = j["budget"]
    if b is None:
        return None
    need(isinstance(b, dict), f"`budget` on the costs is {b!r}")
    return tuple(b.get(k) for k in ("per_person_pence", "people", "allowed_pence", "left_pence"))


@check(64, "a")
def t64a_the_figures(c):
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor")
    t = h61_trip(c, "Hut weekend", budget="60.00")
    small = h61_trip(c, "Small hut", START + days(2), places=1, budget=12.5)
    plain = h61_trip(c, "Stroll", START + days(3))
    h61_shows(c, t, ann, "budget_pence", 6000)
    h61_shows(c, small, ann, "budget_pence", 1250)
    h61_shows(c, plain, ann, "budget_pence", None)
    need(h61_budget(c, plain) is None, "the costs of a trip without a budget have one")
    need(h61_budget(c, t) == (6000, 0, 0, 0), f"with nobody going the budget reads {h61_budget(c, t)}, not 0 allowed")
    for bad in ("0", 0, -5, "lots", [60]):
        h61_no(c.call("PATCH", f"/trips/{t}", {"budget": bad, "title": "Changed"}, c.chair), 400, f"PATCH with budget {bad!r}")
        h61_no(c.call("POST", "/trips", {"title": "Bad", "starts_at": iso(START), "places": 1, "budget": bad}, c.chair),
               400, f"POST /trips with budget {bad!r}")
    need(c.view(t).get("title") == "Hut weekend" and c.view(t).get("budget_pence") == 6000, "a refused PATCH changed the trip")

    h61_is(c.signup(t, ann, guest_name="Tom Gale"), "going")
    c.fill(t, bo, cy)
    h61_cost(c, t, ann, "150.00", category="beds")
    h61_cost(c, t, bo, "50.00", category="food", shared_by=[bo.id])
    want = (6000, 4, 24000, 4000)
    for who, query in ((c.chair, ""), (cy, ""), (ann, "?category=food")):
        got = h61_budget(c, t, who, query)
        need(got == want, f"three going and a guest, 200.00 spent: {who} reads {got} with {query or 'no query'}, not {want}")
    ok(c.dropout(t, cy))
    need(h61_budget(c, t) == (6000, 3, 18000, -2000), f"after one dropped out the budget reads {h61_budget(c, t)}")
    c.fill(small, bo, dee)                     # Dee is only waiting
    need(h61_budget(c, small) == (1250, 1, 1250, 1250), f"with one going and one waiting it reads {h61_budget(c, small)}")
    # nobody is stopped from recording a cost
    h61_cost(c, t, ann, "500.00")
    need(h61_budget(c, t)[3] == -52000, "a cost recorded over the budget is not counted")

    # ticket 33: it comes along to a copy (from 83 on with the word, which is refused before)
    body = {"starts_at": iso(START + days(14))}
    s, j = h61_post(c, t, "copy", dict(body, **{"with": ["arrangements"]}), c.chair)
    if s == 400:
        s, j = h61_post(c, t, "copy", body, c.chair)
    need(s == 201, f"copying a trip answered {s}")
    h61_shows(c, j["id"], ann, "budget_pence", 6000, "on a copy")
    h61_patch(c, t, budget=None)
    h61_shows(c, t, ann, "budget_pence", None, "once cleared")
    need(h61_budget(c, t) is None, "the costs still have a budget once it is cleared")


@check(64, "b", tags=("wording",), config={"club_contact": H61_DESK})
def t64b_the_mail_and_who_gets_it(c):
    """Rules of tickets 08 (contacts still organisers, else the club contact) and 38 (not who did it)."""
    olive, pete = c.member("Olive Oak", organiser=True), c.member("Pete Pine", organiser=True)
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h61_trip(c, "Hut weekend", budget="60.00")
    alone = h61_trip(c, "Moor walk", START + days(3), budget="10.00")
    h61_patch(c, t, contacts=[olive.id, pete.id])
    h61_patch(c, alone, contacts=[pete.id])
    c.fill(t, ann, bo)
    c.fill(alone, ann)

    h61_cost(c, t, ann, "120.00")
    h61_count(c, (), "over_budget", {}, "exactly as much as is allowed")
    penny = h61_cost(c, t, ann, "0.01")
    h61_count(c, (), "over_budget", {olive: 1, pete: 1}, "a penny more than is allowed")
    m = c.since((), olive, "over_budget")[0]
    need("Hut weekend" in str(m.get("subject")), "the subject of over_budget does not name the trip")
    for line in ("Spent: £120.01", "Planned: £120.00"):
        need(line in h61_lines(m), f"the over_budget mail has no line {line!r}: {h61_lines(m)}")
    more = h61_cost(c, t, bo, "5.00")
    h61_count(c, (), "over_budget", {olive: 1, pete: 1}, "still over, and more spent")
    # within the budget in between: told again
    h61_drop_cost(c, t, more)
    h61_drop_cost(c, t, penny)
    penny = h61_cost(c, t, ann, "0.01")
    h61_count(c, (), "over_budget", {olive: 2, pete: 2}, "over again after having been within it")
    # not to the contact who did it
    h61_drop_cost(c, t, penny)
    h61_yes(h61_post(c, t, "costs", {"description": "Fuel", "amount": "3.00", "paid_by": ann.id}, olive),
            "a contact recording a cost", 201)
    h61_count(c, (), "over_budget", {olive: 2, pete: 3}, "a contact's own cost")

    h61_leaves(c, pete)                        # the other trip has no contact left
    h61_cost(c, alone, ann, "10.01")
    h61_count(c, (), "over_budget", {olive: 2, pete: 3, H61_DESK: 1}, "a trip with no contact left")
    need("Moor walk" in h61_text(c.since((), H61_DESK, "over_budget")[0]), "the club contact's mail does not name the trip")


@check(64, "c", tags=("wording", "export"))
def t64c_whatever_brings_it_about(c):
    olive = c.member("Olive Oak", organiser=True)
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")

    def trip(title, starts, *people, **details):
        x = h61_trip(c, title, starts, **details)
        h61_patch(c, x, contacts=[olive.id])   # so the chair, who does things here, is no contact
        c.fill(x, *people)
        return x
    dearer = trip("Dearer hut", START, ann, bo, budget="60.00")
    fewer = trip("Fewer people", START + days(1), ann, bo, budget="61.37")
    guest = trip("Guest at home", START + days(2), bo, budget="60.00")
    h61_is(c.signup(guest, ann, guest_name="Tom Gale"), "going")
    off = trip("Rained off", START + days(3), ann, cy, budget="60.00")
    begun = trip("Begun", T0 + hours(1), ann, budget="60.00")
    done = trip("Settled", T0 + hours(1), ann, bo, budget="60.00")
    free = trip("No budget", START + days(4), ann)
    for x in (dearer, fewer, off, done, free):
        h61_cost(c, x, ann, "100.00")
    h61_cost(c, guest, ann, "150.00")
    c.quiet(2)
    need(not c.since((), kind="over_budget"), "a trip within its budget, or without one, sent over_budget")

    def told(title, n, what, *lines):
        want = lambda: [m for m in c.since((), olive, "over_budget") if title in str(m.get("subject"))]  # noqa: E731
        if n:
            c.wait(lambda: len(want()) >= n)
        c.quiet(1.5)
        need(len(want()) == n, f"{what}: {len(want())} over_budget mails, not {n}")
        for line in lines:
            need(line in h61_lines(want()[-1]), f"{what}: the mail has no line {line!r}: {h61_lines(want()[-1])}")
    h61_patch(c, dearer, budget="40.00")
    told("Dearer hut", 1, "a smaller budget", "Spent: £100.00", "Planned: £80.00")
    ok(c.dropout(fewer, bo))
    told("Fewer people", 1, "somebody dropping out", "Spent: £100.00", "Planned: £61.37")
    h61_yes(h61_guest_off(c, guest, ann), "taking a guest off")
    told("Guest at home", 1, "a guest who stays behind", "Spent: £150.00", "Planned: £120.00")

    # cancelled: nothing until it is restored; then once
    ok(h61_post(c, off, "cancel", {}, c.chair), 200)
    h61_leaves(c, cy)
    told("Rained off", 0, "a cancelled trip")
    ok(h61_post(c, off, "restore", {}, c.chair), 200)
    told("Rained off", 1, "a trip restored when over its budget", "Planned: £60.00")
    ok(h61_post(c, off, "cancel", {}, c.chair), 200)
    ok(h61_post(c, off, "restore", {}, c.chair), 200)
    told("Rained off", 1, "restored again, and over its budget ever since")

    # started: still told; settled: not
    c.set_now(T0 + hours(2))
    h61_cost(c, begun, ann, "60.01")
    told("Begun", 1, "a trip that has started", "Spent: £60.01")
    h61_yes(h61_post(c, done, "settle", {}, c.chair), "settling")
    c.call("PATCH", f"/trips/{done}", {"budget": "10.00"}, c.chair)     # whether this is taken is not laid down
    told("Settled", 0, "a trip whose accounts are settled")

    rows = {x.get("id"): x.get("over_pence", "missing")
            for x in ok(c.call("GET", "/accounts?year=2027", None, c.chair), 200).get("trips") or []}
    for x, want in ((dearer, 2000), (fewer, 3863), (guest, 3000), (begun, 1), (free, None)):
        need(rows.get(x, "no such trip") == want, f"over_pence in GET /accounts is {rows.get(x)!r}, not {want}")
    h61_patch(c, dearer, budget="50.00")       # exactly as much as was spent
    rows = {x.get("id"): x.get("over_pence") for x in ok(c.call("GET", "/accounts?year=2027", None, c.chair), 200)["trips"]}
    need(rows.get(dearer) == 0, f"over_pence of a trip within its budget is {rows.get(dearer)!r}, not 0")

    doc = export(c)
    h61_whole_pence(doc, 6137, "a trip's budget")          # the rule of ticket 05

    def again(d):
        need(d.view(fewer).get("budget_pence") == 6137, "the budget was lost in export and import")
        h61_yes(h61_post(d, fewer, "costs", {"description": "More", "amount": "7.00", "paid_by": ann.id}, d.chair),
                "recording a cost after import", 201)
        h61_count(d, (), "over_budget", {}, "a trip already told about before the export")
        h61_yes(h61_post(d, dearer, "costs", {"description": "More", "amount": "7.00", "paid_by": ann.id}, d.chair),
                "recording a cost after import", 201)
        h61_count(d, (), "over_budget", {olive: 1}, "a trip that goes over after the import")
    h61_again(c, doc, again)

    def old(d):
        need(d.view(1).get("budget_pence", 0) is None, "a trip from an older export does not have budget_pence null")
    h61_again(c, old_export(), old)


# Passes on service/ as it is today: it is about tickets 08 and 24 only, which this ticket could break.
@check(64, "r", config={"club_contact": H61_DESK})
def t64r_no_contact_left(c):
    """Tickets 08 and 24: with no contact left in the club, pay_late_contacts goes to the club contact, once."""
    olive, dora = c.member("Olive Oak", organiser=True), c.member("Dora Dale", organiser=True)
    pete, ann = c.members("Pete Pine", "Ann Lee")
    t = h61_trip(c, "Hut weekend")
    h61_patch(c, t, contacts=[olive.id, dora.id])
    c.fill(t, pete, ann)
    h61_cost(c, t, pete, "40.00")
    h61_leaves(c, olive)
    h61_leaves(c, dora)
    c.set_now(START + days(2))
    h61_yes(h61_post(c, t, "settle", {"pay_by": "2027-02-01"}, c.chair), "settling with a pay-by date")
    c.set_now(at(2027, 2, 2, 0, 1))
    h61_count(c, (), "pay_late_contacts", {H61_DESK: 1}, "with every contact gone from the club")
    need("Ann Lee" in h61_text(c.since((), H61_DESK, "pay_late_contacts")[0]), "the mail does not name who has not paid")
    c.set_now(at(2027, 2, 5, 12))
    h61_count(c, (), "pay_late_contacts", {H61_DESK: 1}, "a few days later")


@check(64, "s", tags=("export",))
def t64s_money_in_the_export(c):
    """The rule of ticket 05, for a room's price (22), a trip's deposit and what is recorded of it (42)."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h61_trip(c, "Hut weekend", deposit="23.17")
    ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Oak", "beds": 4, "price": "41.93"}]}, c.chair), 200)
    c.fill(t, ann, bo)
    j = h61_yes(h61_post(c, t, "deposits", {"member_id": ann.id, "held_by": bo.id, "amount": "31.13"}, c.chair), "recording a deposit")
    need(j.get("amount_pence") == 3113, f"a deposit of 31.13 was recorded as {j.get('amount_pence')!r}")
    doc = export(c)
    need(any(k == "price_pence" and v == 4193 for k, v in h61_pairs(doc)), "the export has no price_pence of 4193 for the room")
    for pence, what in ((4193, "a room's price"), (2317, "the trip's deposit"), (3113, "a recorded deposit")):
        h61_whole_pence(doc, pence, what)


# ----------------------------------------------------------------------- 65 members in the log
@check(65, "a")
def t65a_what_members_do_on_a_trip(c):
    """One entry for each thing a member does for themselves with a call of ticket 31 or later."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h61_trip(c, "Ridge walk", kit=[{"name": "helmet", "count": 4}], duties=[{"name": "washing up", "people": 2}],
                 questions=[{"text": "Which train?", "choices": None, "required": False}])
    c.fill(t, ann, bo, cy)
    lift = {"seats": 3, "from": "Station", "leaves_at": iso(START - hours(1))}
    ids = {}

    def offer(who):
        reply = h61_post(c, t, "cars", lift, who)
        ids[who] = (reply[1] or {}).get("id")
        return reply

    def own(what, who, act):
        return h61_logged(c, what, act, who, who, t, True)
    own("a member taking kit", ann, lambda: h61_post(c, t, "kit/take", {"name": "helmet", "count": 1}, ann))
    own("a member giving kit back", ann, lambda: h61_post(c, t, "kit/take", {"name": "helmet", "count": 0}, ann))
    own("a member offering a lift", bo, lambda: offer(bo))
    ride = f"cars/{ids[bo]}/ride"
    own("a member getting into a car", ann, lambda: h61_post(c, t, ride, {}, ann))
    own("a member getting out of a car", ann, lambda: h61_post(c, t, ride, {"ride": False}, ann))
    own("a driver putting in the fuel", bo, lambda: h61_post(c, t, f"cars/{ids[bo]}/fuel", {"amount": "12.00"}, bo))
    ok(offer(cy), 201)
    own("a driver taking their car away", cy, lambda: c.call("DELETE", f"/trips/{t}/cars/{ids[cy]}", None, cy))
    e = own("a member answering a question", ann,
            lambda: c.call("PUT", f"/trips/{t}/answers", {"answers": {"1": "The zigzag express"}}, ann))
    need("zigzag" not in json.dumps(e), "the log entry has the answer in it")
    own("a member taking on a duty", ann, lambda: h61_post(c, t, "duties", {"name": "washing up"}, ann))
    own("a member giving up a duty", ann, lambda: h61_post(c, t, "duties", {"name": "washing up", "take": False}, ann))

    # what changes nothing and sends nothing is not there
    h61_silent(c, "giving back kit one does not have",
               lambda: ok(h61_post(c, t, "kit/take", {"name": "helmet", "count": 0}, ann)))
    h61_silent(c, "giving up a seat one does not have", lambda: ok(h61_post(c, t, ride, {"ride": False}, ann)))
    h61_silent(c, "giving up a duty one does not have",
               lambda: ok(h61_post(c, t, "duties", {"name": "washing up", "take": False}, ann)))


@check(65, "b")
def t65b_beside_the_trip_and_leaders(c):
    ann, lee = c.members("Ann Lee", "Lee Long")
    t = h61_trip(c, "Ridge walk")
    a, b = h61_trip(c, "Stroll", START + days(3)), h61_trip(c, "Hut weekend", START + days(5))
    later = h61_trip(c, "Not open yet", START + days(9), opens_on="2027-01-25")
    c.fill(t, lee)
    h61_is(c.signup(t, ann, guest_name="Tom Gale"), "going")
    c.fill(a, ann)
    h61_yes(c.call("PUT", f"/trips/{t}/leader", {"member_id": lee.id}, c.chair), "naming a leader")
    entries = []

    def own(what, trip, act):
        entries.append(h61_logged(c, what, act, ann, ann, trip, True))

    def led(what, act):                        # not about one member
        entries.append(h61_logged(c, what, act, lee, None, t, False))
    own("setting one's emergency contact", None,
        lambda: c.call("PUT", "/me/emergency", {"name": "Zenobia Quill", "phone": "07999 818181"}, ann))
    own("taking away one's emergency contact", None, lambda: c.call("DELETE", "/me/emergency", None, ann))
    h61_silent(c, "taking away an emergency contact one does not have",
               lambda: ok(c.call("DELETE", "/me/emergency", None, ann)))
    own("asking to be told when a trip opens", later, lambda: h61_post(c, later, "watch", {}, ann))
    h61_silent(c, "asking that a second time", lambda: ok(h61_post(c, later, "watch", {}, ann)))
    own("changing to another trip", H61_ANY, lambda: h61_post(c, a, "transfer", {"to": b}, ann))
    need(entries[-1].get("trip_id") in (a, b), "the entry about changing trips is about neither of the two")
    own("taking off one's own guest", t, lambda: h61_guest_off(c, t, ann))
    led("a leader's message", lambda: h61_post(c, t, "messages", {"text": "Bring gaiters and marzipan"}, lee))
    c.set_now(START - hours(1))
    led("a leader's register", lambda: c.call("PUT", f"/trips/{t}/register", {"present": [ann.id]}, lee))
    c.set_now(START + hours(8))
    own("giving stars", t, lambda: c.call("PUT", f"/trips/{t}/feedback", {"stars": 4, "comment": "Soggy but splendid"}, ann))
    text = json.dumps(entries).lower()
    for what, words in (("an emergency contact", ("zenobia", "818181")), ("a message", ("marzipan",)), ("a comment", ("soggy",))):
        need(not any(w in text for w in words), f"the log has the text of {what} in it")


@check(65, "c", tags=("export",))
def t65c_own_trips_and_organisers(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    c.login(c.chair)
    t = h61_trip(c, "Ridge walk", kit=[{"name": "helmet", "count": 5}])
    other = h61_trip(c, "Stroll", START + days(3), kit=[{"name": "rope", "count": 2}])
    c.fill(t, ann, bo, c.chair)
    c.fill(other, ann)
    car = h61_yes(h61_post(c, t, "cars", {"seats": 3, "from": "Station", "leaves_at": iso(START - hours(1))}, bo),
                  "offering a lift", 201)["id"]

    def take(trip, who, name="helmet", count=1, **more):
        return h61_post(c, trip, "kit/take", dict(name=name, count=count, **more), who)
    chair = c.chair
    h61_logged(c, "an organiser taking kit for a member", lambda: take(t, chair, member_id=ann.id), chair, ann, t, False)
    h61_logged(c, "an organiser taking kit themselves", lambda: take(t, chair), chair, chair, t, True)
    h61_logged(c, "an organiser entering a driver's fuel",
               lambda: h61_post(c, t, f"cars/{car}/fuel", {"amount": "12.00"}, chair), chair, bo, t, False)
    h61_logged(c, "an organiser's message", lambda: h61_post(c, t, "messages", {"text": "Bring gaiters"}, chair),
               chair, None, t, False)
    h61_logged(c, "a member taking kit on another trip", lambda: take(other, ann, "rope"), ann, ann, other, True)
    # an older call logs as it did, and is nobody's `own`
    h61_logged(c, "an organiser signing somebody up", lambda: c.signup(t, chair, member_id=cy.id), chair, cy, t, False)
    # refused, or without effect
    h61_silent(c, "taking what one has", lambda: ok(take(t, chair)))
    h61_silent(c, "a bad count", lambda: h61_no(take(t, bo, count=-1), 400, "a count of -1"))
    h61_silent(c, "taking kit for another member", lambda: h61_no(take(t, bo, member_id=ann.id), 403, "a member naming another"))
    h61_silent(c, "an item that is not there", lambda: h61_no(take(t, bo, "tent"), 404, "an item the trip does not have"))

    def about(club, trip):
        rows, want = h61_log(club, f"?trip_id={trip}"), [e for e in h61_log(club) if e.get("trip_id") == trip]
        need(rows == want and rows, f"GET /log?trip_id={trip} has {len(rows)} entries, not the {len(want)} about that trip in order")
        return rows
    need(not any(e in about(c, t) for e in about(c, other)), "an entry is about two trips")
    need(h61_log(c, "?trip_id=99999") == [], "GET /log with a number no entry has is not an empty list")
    h61_no(c.call("GET", "/log?trip_id=ridge", None, chair), 400, "GET /log?trip_id=ridge")
    for query in ("", f"?trip_id={t}"):
        h61_no(c.call("GET", "/log" + query, None, ann), 403, f"a member asking GET /log{query}")

    before = about(c, t)

    def again(d):
        need(about(d, t) == before, "the entries about a trip are not the same after export and import")
    h61_again(c, export(c), again)

    def old(d):
        need(all(e.get("own") is False for e in h61_log(d)), "an entry from an older export does not have own false")
    h61_again(c, old_export(), old)


# Passes on service/ as it is today: it is about calls older than ticket 31, which this ticket must leave alone.
@check(65, "r")
def t65r_older_calls_log_as_they_did(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h61_trip(c, "Ridge walk", places=2)
    late = h61_trip(c, "Moor walk", T0 + hours(20), places=1)
    c.fill(late, bo, ann)
    meal = ok(h61_post(c, t, "meals", {"name": "Curry", "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), 201)["id"]
    h61_silent(c, "a member's own sign-up", lambda: ok(c.signup(t, ann)))
    h61_silent(c, "a member volunteering to cook",
               lambda: ok(h61_post(c, t, f"meals/{meal}/volunteer", {"role": "cook"}, ann)))
    h61_silent(c, "a member saying what they eat", lambda: ok(c.call("PUT", "/diet", {"diet": "vegan"}, ann)))
    h61_silent(c, "a member setting their time zone",
               lambda: ok(c.call("PATCH", "/me", {"timezone": H61_BISHKEK}, ann)))
    h61_silent(c, "a member's own drop-out", lambda: ok(c.dropout(late, bo)))
    need(c.wait(lambda: h61_status(c, late, ann) == "offered"), "in the last hours the place was not offered to who waits")
    h61_silent(c, "a member accepting a place", lambda: h61_is(c.accept(late, ann), "going", what="accepting"))
    new = h61_new(c, lambda: ok(c.signup(t, c.chair, member_id=cy.id)))
    need(len(new) == 1, f"an organiser signing up somebody else added {len(new)} entries, not one")
    need(h61_low(new[0].get("by")) == CHAIR and h61_low(new[0].get("member")) == cy.email and new[0].get("trip_id") == t,
         f"the entry for an organiser's sign-up of somebody else is {new[0]}")


@check(65, "s", tags=("export",))
def t65s_forgotten_in_the_log_too(c):
    """Ticket 60: a forgotten member's address becomes `former member` in the log, and is nowhere in the
    export. Here in the entries about what they did themselves."""
    zed, bo = c.members("Zedekiah Quill", "Bo King")
    t = h61_trip(c, "Ridge walk", kit=[{"name": "helmet", "count": 3}])
    c.fill(t, zed, bo)

    def take(who, count):
        return h61_yes(h61_post(c, t, "kit/take", {"name": "helmet", "count": count}, who), f"{who} taking kit")
    new = h61_new(c, lambda: (take(zed, 1), take(zed, 0), take(bo, 1)))
    need(len([e for e in new if h61_low(e.get("by")) == zed.email]) == 2, "what the member did themselves is not in GET /log")
    times = sorted(str(e.get("at")) for e in new if h61_low(e.get("by")) == zed.email)
    h61_leaves(c, zed)
    h61_yes(c.call("POST", f"/members/{zed.id}/forget", {}, c.chair), "forgetting somebody who has left")

    def gone(club):
        log = h61_log(club)
        need(zed.email not in json.dumps(log).lower(), "the address of a forgotten member is still in GET /log")
        rows = [e for e in log if e.get("by") == "former member"]
        need(len(rows) == 2 and all(e.get("member") == "former member" and e.get("trip_id") == t for e in rows),
             f"what the forgotten member did themselves now reads {rows}, not `former member` twice in both places")
        need(sorted(str(e.get("at")) for e in rows) == times, "those entries have other times than before")
        need(any(h61_low(e.get("by")) == bo.email for e in log), "the entry of another member is gone from GET /log")
    gone(c)
    doc = export(c)
    need(zed.email not in json.dumps(doc).lower(), "the address of a forgotten member is still in the export")
    h61_again(c, doc, gone)
