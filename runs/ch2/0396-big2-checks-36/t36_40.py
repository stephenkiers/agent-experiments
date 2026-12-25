"""Checks for tickets 36 to 40: club kit to borrow, coming along without a bed, a message to
everyone on a trip, lifts to the start, and petrol money. Retention checks for 37 (a ripple)."""
from datetime import datetime

from lib import *  # noqa: F401,F403

H36_KIT = [{"name": "helmet", "count": 3}, {"name": "ice axe", "count": 1}]
H36_LEAVES = START - minutes(90)
H36_FROM = "Station car park"
H36_LATE = START - hours(22)   # inside the last 24 hours: after 85 too, a drop-out then keeps nothing


# ------------------------------------------------------------------------------------- helpers
def h36_short(name):
    """Ticket 06: the first word and the first letter of the last word with a dot."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0]}."


def h36_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h36_flat(text):
    return " ".join(str(text).split())


def h36_same_time(value, t):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")) == t
    except (ValueError, TypeError):
        return False


def h36_is_id(value):
    return isinstance(value, int) and not isinstance(value, bool)


def h36_expect(reply, status, what):
    """A refusal with exactly this status, and a message unless it is a 404."""
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    if status != 404:
        need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(),
             f"{what}: the refusal has no message")


def h36_done(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h36_trip(c, places=6, title="Ridge walk", starts=START, **extra):
    body = {"title": title, "starts_at": iso(starts), "places": places, **extra}
    j = h36_done(c.call("POST", "/trips", body, c.chair), f"creating a trip with {sorted(extra)}", 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def h36_book(c, t, who, status="going", **body):
    j = h36_done(c.signup(t, who, **body), f"signing up {who} with {body}")
    need(j.get("status") == status, f"{who} signed up with {body} is {j.get('status')!r}, not {status!r}")


def h36_leaves_club(c, who):
    ok(c.call("DELETE", f"/members/{who.id}", None, c.chair))


def h36_copy(c, t):
    """The new trip's number. From ticket 83 on, arrangements come along only when asked for; before
    that the word is refused (23), and a plain copy has them (33)."""
    body = {"starts_at": iso(START + days(14))}
    s, j = c.call("POST", f"/trips/{t}/copy", dict(body, **{"with": ["arrangements"]}), c.chair)
    if s == 400:
        s, j = c.call("POST", f"/trips/{t}/copy", body, c.chair)
    return h36_done((s, j), "copying the trip", 201).get("id")


def h36_log(c):
    j = ok(c.call("GET", "/log", None, c.chair), 200)
    rows = next((v for v in j.values() if isinstance(v, list)), None)
    need(rows is not None, "GET /log has no list of entries")
    return [e for e in rows if isinstance(e, dict)]


def h36_one_entry(before, after, member, trip, what):
    """The rule of ticket 31: exactly one new entry, by the organiser, about this member and trip."""
    fresh = list(after)
    for e in before:
        if e in fresh:
            fresh.remove(e)
    need(len(fresh) == 1, f"{what}: GET /log gained {len(fresh)} entries, not one")
    e = fresh[0]
    need(str(e.get("by")).lower() == CHAIR, f"{what}: the log entry is by {e.get('by')!r}, not the organiser")
    need("member" in e and e["member"] == (member.email if member else None),
         f"{what}: the log entry's member is {e.get('member')!r}, not {member.email if member else None!r}")
    need(e.get("trip_id") == trip, f"{what}: the log entry's trip_id is {e.get('trip_id')!r}, not {trip}")
    need(isinstance(e.get("action"), str) and e["action"].strip(), f"{what}: the log entry has no action")


def h36_rows(j, key, what):
    rows = j.get(key)
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), f"{what} has no list `{key}`")
    return rows


# kit
def h36_kit_of(view, what="the trip"):
    """[(name, count, free)] in the trip's order."""
    need("kit" in view, f"{what} has no `kit`")
    return [(k.get("name"), k.get("count"), k.get("free")) for k in h36_rows(view, "kit", what)]


def h36_take(c, t, who, name, count, **more):
    return c.call("POST", f"/trips/{t}/kit/take", dict(name=name, count=count, **more), who)


def h36_kit(c, t, who):
    j = h36_done(c.call("GET", f"/trips/{t}/kit", None, who), f"GET /trips/{{id}}/kit for {who}")
    return {k.get("name"): k for k in h36_rows(j, "kit", "GET /trips/{id}/kit")}


def h36_takers(c, t, name):
    row = h36_kit(c, t, c.chair).get(name) or {}
    return [(e.get("member_id"), e.get("name"), e.get("count"))
            for e in h36_rows(row, "taken_by", "an organiser's GET /trips/{id}/kit")]


def h36_sheet(c, t):
    text = h36_done(c.call("GET", f"/trips/{t}/sheet", None, c.chair), "GET /trips/{id}/sheet").get("text")
    need(isinstance(text, str), "the trip sheet has no text")
    return [line.strip() for line in text.splitlines()]


# rooms
def h36_rooms(c, t, *rooms):
    ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [dict(zip(("name", "beds", "price"), r)) for r in rooms]}, c.chair))


def h36_cabins(c, t):
    """(member ids with a bed, member ids listed as unplaced)."""
    j = ok(c.call("GET", f"/trips/{t}/cabins", None, c.chair), 200)
    bedded = {o.get("member_id") for r in h36_rows(j, "rooms", "GET /cabins") for o in r.get("occupants") or []}
    return bedded, {o.get("member_id") for o in h36_rows(j, "unplaced", "an organiser's GET /cabins")}


def h36_bed(c, t, who, where="going"):
    row = next((e for e in c.view(t).get(where) or [] if e.get("member_id") == who.id), None)
    need(row is not None, f"{who} is not in `{where}`")
    need("bed" in row, f"an organiser's `{where}` entries have no `bed`")
    return row["bed"]


def h36_mine(c, t, who):
    j = ok(c.call("GET", "/me/trips", None, who), 200)
    row = next((e for e in j.get("trips") or [] if e.get("id") == t), None)
    need(row is not None, f"GET /me/trips does not list the trip for {who}")
    return row


# messages
def h36_send(c, t, who, text, **more):
    return c.call("POST", f"/trips/{t}/messages", dict(text=text, **more), who)


def h36_sent(c, t, who, text, **more):
    j = h36_done(h36_send(c, t, who, text, **more), f"a message by {who} ({more or 'no `to`'})", 201)
    need(h36_is_id(j.get("id")), "sending a message gave no id")
    return j["id"]


def h36_messages(c, t, who):
    j = h36_done(c.call("GET", f"/trips/{t}/messages", None, who), f"GET /trips/{{id}}/messages for {who}")
    return h36_rows(j, "messages", "GET /trips/{id}/messages")


def h36_lead(c, t, who):
    h36_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": who.id}, c.chair), "naming the leader")


def h36_got(c, mark, kind, people, what, trip_wait=True):
    """Each of `people` has exactly one new mail of this kind, and nobody else has any."""
    want = sorted(p.email.lower() for p in people)
    if want:
        need(c.wait(lambda: len(c.since(mark, kind=kind)) >= len(want)),
             f"{what}: {len(c.since(mark, kind=kind))} mails of kind {kind}, expected {len(want)}")
    c.quiet(2)
    got = sorted(str(m.get("to")).strip().lower() for m in c.since(mark, kind=kind))
    need(got == want, f"{what}: mails of kind {kind} went to {got}, not to {want}")


# lifts
def h36_offer(c, t, who, seats=3, frm=H36_FROM, leaves=H36_LEAVES):
    when = iso(leaves) if isinstance(leaves, datetime) else leaves
    return c.call("POST", f"/trips/{t}/cars", {"seats": seats, "from": frm, "leaves_at": when}, who)


def h36_car(c, t, who, **more):
    j = h36_done(h36_offer(c, t, who, **more), f"{who} offering a lift", 201)
    need(h36_is_id(j.get("id")), "offering a lift gave no id")
    return j["id"]


def h36_ride(c, t, car, who, **body):
    return c.call("POST", f"/trips/{t}/cars/{car}/ride", body, who)


def h36_rides(c, t, car, who, **body):
    h36_done(h36_ride(c, t, car, who, **body), f"{who} asking for a seat with {body}")


def h36_cars(c, t, who=None):
    j = h36_done(c.call("GET", f"/trips/{t}/cars", None, who or c.chair), "GET /trips/{id}/cars")
    return h36_rows(j, "cars", "GET /trips/{id}/cars")


def h36_one_car(c, t, car):
    row = next((x for x in h36_cars(c, t) if x.get("id") == car), None)
    need(row is not None, f"car {car} is not in GET /trips/{{id}}/cars")
    return row


def h36_seats(c, t, car):
    """(free, [(member id, seats)]) of a car, riders in the order shown."""
    row = h36_one_car(c, t, car)
    return row.get("free"), [(r.get("member_id"), r.get("seats")) for r in row.get("riders") or []]


# fuel
def h36_fuel(c, t, car, who, **body):
    return c.call("POST", f"/trips/{t}/cars/{car}/fuel", body, who)


def h36_fuelled(c, t, car, who, **body):
    j = h36_done(h36_fuel(c, t, car, who, **body), f"{who} entering fuel {body}")
    need(h36_is_id(j.get("cost_id")), "entering the fuel gave no cost_id")
    return j["cost_id"]


def h36_costs(c, t):
    return h36_rows(ok(c.call("GET", f"/trips/{t}/costs", None, c.chair), 200), "costs", "GET /trips/{id}/costs")


def h36_fuel_cost(c, t, cost_id):
    """The trip's one cost, which must be the fuel with this number."""
    rows = h36_costs(c, t)
    need(len(rows) == 1 and rows[0].get("id") == cost_id,
         f"the trip's costs are {[(r.get('id'), r.get('description')) for r in rows]}, not just the fuel ({cost_id})")
    return rows[0]


def h36_owes(c, t):
    j = ok(c.call("GET", f"/trips/{t}/settlement", None, c.chair), 200)
    return {s.get("member_id"): s.get("owes_pence") for s in j.get("shares") or [] if s.get("owes_pence")}


# ------------------------------------------------------------------------------ 36 kit to lend
@check(36, "a", tags=("wording", "export"))
def t36a_the_list_of_kit(c):
    """Setting, showing and refusing a trip's kit; the sheet, a copy (rule of 33) and the export."""
    a, b = c.members("Anna Ash", "Bo King")
    t = h36_trip(c, kit=H36_KIT)
    want = [("helmet", 3, 3), ("ice axe", 1, 1)]
    need(h36_kit_of(c.view(t)) == want, f"a trip made with kit shows {h36_kit_of(c.view(t))}, not {want}")
    listed = [x for x in ok(c.call("GET", "/trips", None, a), 200).get("trips") or [] if x.get("id") == t]
    need(listed and h36_kit_of(listed[0], "a trip in GET /trips") == want, "GET /trips does not show the kit")
    bare = h36_trip(c, title="Stroll")
    need(h36_kit_of(c.view(bare)) == [], "a trip on which no kit was set does not have an empty list")

    many = len(ok(c.call("GET", "/trips", None, c.chair)).get("trips") or [])
    for what, kit in {
        "the same name twice but for capitals and spaces": [{"name": "Rope", "count": 1}, {"name": " rope ", "count": 2}],
        "a count of 0": [{"name": "rope", "count": 0}],
        "a count that is not whole": [{"name": "rope", "count": 1.5}],
        "a count written as text": [{"name": "rope", "count": "2"}],
        "a blank name": [{"name": "  ", "count": 1}],
        "a name of 61 characters": [{"name": "r" * 61, "count": 1}],
        "a name of two lines": [{"name": "rope\nlong", "count": 1}],
        "no list": "ropes",
    }.items():
        h36_expect(c.call("PATCH", f"/trips/{t}", {"kit": kit}, c.chair), 400, f"PATCH with kit with {what}")
        h36_expect(c.call("POST", "/trips", {"title": "X", "starts_at": iso(START), "places": 2, "kit": kit},
                          c.chair), 400, f"POST /trips with kit with {what}")
    need(h36_kit_of(c.view(t)) == want, "a refused PATCH changed the kit")
    need(len(ok(c.call("GET", "/trips", None, c.chair)).get("trips") or []) == many, "a refused POST made a trip")
    ok(c.call("PATCH", f"/trips/{bare}", {"kit": [{"name": "r" * 60, "count": 1}]}, c.chair))
    need("Kit: none" in h36_sheet(c, bare), "the sheet of a trip whose kit nobody took has no line `Kit: none`")
    ok(c.call("PATCH", f"/trips/{bare}", {"kit": []}, c.chair))
    need(not any(x.startswith("Kit:") for x in h36_sheet(c, bare)), "the sheet of a trip without kit has a Kit: line")

    h36_book(c, t, a, guest_name="Tom Thorn")
    h36_book(c, t, b)
    h36_done(h36_take(c, t, a, "helmet", 2), "taking two helmets with a guest")
    for what, kit in (("one helmet when two are taken", [{"name": "helmet", "count": 1}]),
                      ("no helmets when two are taken", [{"name": "ice axe", "count": 1}])):
        h36_expect(c.call("PATCH", f"/trips/{t}", {"kit": kit, "title": "Other"}, c.chair), 409, f"a PATCH that leaves {what}")
    v = c.view(t)
    need(h36_kit_of(v) == [("helmet", 3, 1), ("ice axe", 1, 1)] and v.get("title") == "Ridge walk",
         "a PATCH refused because of taken kit changed something")
    ok(c.call("PATCH", f"/trips/{t}", {"kit": [{"name": "rope", "count": 1}, {"name": "helmet", "count": 4},
                                              {"name": "ice axe", "count": 1}]}, c.chair))
    now = [("rope", 1, 1), ("helmet", 4, 2), ("ice axe", 1, 1)]
    need(h36_kit_of(c.view(t)) == now, f"PATCH did not replace the list: {h36_kit_of(c.view(t))}, not {now}")
    h36_done(h36_take(c, t, b, "ice axe", 1), "taking an ice axe")
    h36_done(h36_take(c, t, b, "helmet", 1), "taking a helmet")
    lines = h36_sheet(c, t)
    need("Kit: helmet 3, ice axe 1" in lines, "the trip sheet has no line `Kit: helmet 3, ice axe 1`")

    # the rule of ticket 33: a detail comes along to a copy, what people did does not
    n = h36_copy(c, t)
    need(h36_kit_of(c.view(n)) == [("rope", 1, 1), ("helmet", 4, 4), ("ice axe", 1, 1)],
         f"a copy's kit is {h36_kit_of(c.view(n))}, not the same list with everything free")

    d = reloaded(c, export(c))
    try:
        need(h36_kit_of(d.view(t)) == [("rope", 1, 1), ("helmet", 4, 1), ("ice axe", 1, 0)],
             "the kit is not the same after export and import")
        need(h36_takers(d, t, "helmet") == [(a.id, "Anna Ash", 2), (b.id, "Bo King", 1)],
             "who has what is not the same after export and import")
    finally:
        d.close()
    d = reloaded(c, old_export())
    try:
        need(h36_kit_of(d.view(1)) == [], "a trip from an old export does not have an empty kit list")
    finally:
        d.close()


@check(36, "b")
def t36b_taking(c):
    """How much one may take, who may, what each sees, and the log entry (rule of ticket 31)."""
    a, b, w, x = c.members("Anna Ash", "Bo King", "Wanda Wren", "Xavier Xu")
    t = h36_trip(c, places=3, kit=H36_KIT)
    h36_book(c, t, a, guest_name="Tom Thorn")
    h36_book(c, t, b)
    h36_book(c, t, w, "waiting")

    h36_done(h36_take(c, t, b, "helmet", 1), "a member going taking one helmet")
    h36_expect(h36_take(c, t, b, "helmet", 2), 409, "two helmets for someone without a guest")
    h36_done(h36_take(c, t, a, "helmet", 2), "two helmets for someone with a guest")
    h36_expect(h36_take(c, t, a, "helmet", 3), 409, "three helmets for someone with a guest")
    need(h36_takers(c, t, "helmet") == [(a.id, "Anna Ash", 2), (b.id, "Bo King", 1)],
         f"taken_by is {h36_takers(c, t, 'helmet')}, not Anna 2 and Bo 1 in sign-up order")
    h36_done(h36_take(c, t, a, "helmet", 1), "going down to one helmet")
    mine = h36_kit(c, t, a).get("helmet") or {}
    need((mine.get("count"), mine.get("free"), mine.get("mine")) == (3, 1, 1),
         f"after setting one helmet the member sees {mine}")

    h36_done(h36_take(c, t, a, "ice axe", 1), "taking the only ice axe")
    h36_expect(h36_take(c, t, b, "ice axe", 1), 409, "taking more than there is")
    h36_done(h36_take(c, t, a, "ice axe", 0), "giving the ice axe back")
    need((h36_kit(c, t, b).get("ice axe") or {}).get("free") == 1, "an item given back with 0 is not free")
    seen = h36_kit(c, t, b)
    need(seen["helmet"].get("mine") == 1 and seen["ice axe"].get("mine") == 0, "`mine` is not what the caller has")
    need("Anna Ash" not in json.dumps(seen), "a member sees another member's full name in the kit")

    for bad in (-1, 1.5, "1"):
        h36_expect(h36_take(c, t, b, "helmet", bad), 400, f"a count of {bad!r}")
    h36_expect(h36_take(c, t, b, "tent", 1), 404, "an item the trip does not have")
    h36_expect(h36_take(c, 99999, b, "helmet", 1), 404, "a trip that does not exist")
    h36_expect(h36_take(c, t, w, "helmet", 1), 409, "someone only waiting taking kit")
    h36_expect(h36_take(c, t, x, "helmet", 1), 409, "someone with no booking taking kit")
    h36_expect(h36_take(c, t, b, "helmet", 0, member_id=a.id), 403, "a member naming someone else")
    for who in (w, x):
        h36_expect(c.call("GET", f"/trips/{t}/kit", None, who), 403, f"GET /kit for {who}, who is not going")

    before = h36_log(c)
    h36_done(h36_take(c, t, c.chair, "ice axe", 1, member_id=b.id), "an organiser taking kit for a member")
    after = h36_log(c)
    h36_one_entry(before, after, b, t, "an organiser taking kit for a member")
    h36_done(h36_take(c, t, c.chair, "ice axe", 1, member_id=b.id), "the same again")
    h36_expect(h36_take(c, t, c.chair, "ice axe", -1, member_id=b.id), 400, "an organiser's bad count")
    need(len(h36_log(c)) == len(after), "a call that changed nothing or was refused with 400 is in the log")
    need((h36_kit(c, t, b).get("ice axe") or {}).get("mine") == 1, "the kit an organiser took for a member is not theirs")

    off = h36_trip(c, title="Called off", starts=START + days(2), kit=H36_KIT)
    h36_book(c, off, b)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair))
    h36_expect(h36_take(c, off, b, "helmet", 1), 409, "taking kit on a cancelled trip")
    c.set_now(START + minutes(5))
    h36_expect(h36_take(c, t, a, "ice axe", 0), 409, "giving kit back once the trip has started")


# Until 74, which makes cancelling free the kit (and 85 then keeps it for a day after a drop-out).
@check(36, "c", until=74)
def t36c_free_when_they_stop_going(c):
    """The rule stated here: whoever stops going, however, frees all they had; cancelling does not."""
    a, b, d, e = c.members("Anna Ash", "Bo King", "Dora Dale", "Evan East")
    t = h36_trip(c, places=6, kit=[{"name": "helmet", "count": 6}])
    h36_book(c, t, a, guest_name="Tom Thorn")
    for p in (b, d, e):
        h36_book(c, t, p)
    h36_done(h36_take(c, t, a, "helmet", 2), "taking two helmets with a guest")
    for p in (b, d, e):
        h36_done(h36_take(c, t, p, "helmet", 1), "taking a helmet")

    def free():
        return h36_kit_of(c.view(t))[0][2]

    need(free() == 1, f"with five of six helmets taken `free` is {free()}")
    ok(c.dropout(t, a))
    need(free() == 3, f"after a member with a guest and two helmets dropped out, `free` is {free()}, not 3")
    h36_book(c, t, a)
    need((h36_kit(c, t, a).get("helmet") or {}).get("mine") == 0, "someone who dropped out and came back still has kit")
    h36_leaves_club(c, d)
    need(free() == 4, f"after a member with a helmet left the club, `free` is {free()}, not 4")

    ok(c.call("POST", f"/trips/{t}/cancel", {}, c.chair))
    h36_leaves_club(c, e)
    ok(c.call("POST", f"/trips/{t}/restore", {}, c.chair))
    need(h36_takers(c, t, "helmet") == [(b.id, "Bo King", 1)],
         f"after cancelling and restoring, {h36_takers(c, t, 'helmet')} have helmets; Bo should have theirs back, and what "
         "belonged to someone who left the club meanwhile should be free")
    need(free() == 5, f"after cancelling and restoring `free` is {free()}, not 5")


# --------------------------------------------------------------------------- 37 no bed needed
@check(37, "a")
def t37a_a_place_but_no_bed(c):
    """bed false: a place, meals and costs like anyone, but as if not there for the rooms."""
    a, b, w = c.members("Anna Ash", "Bo King", "Wanda Wren")
    t = h36_trip(c, places=3)
    h36_rooms(c, t, ("Oak", 6))
    for bad in ("no", 0, []):
        h36_expect(c.signup(t, a, bed=bad), 400, f"a sign-up with bed {bad!r}")
    need(c.going(t) == [], "a sign-up refused for its bed was booked")
    h36_book(c, t, a, guest_name="Tom Thorn", bed=False)
    h36_book(c, t, b)
    h36_book(c, t, w, "waiting", bed=False)

    need(h36_bed(c, t, a) is False and h36_bed(c, t, b) is True, "`bed` in `going` is not false for Anna and true for Bo")
    need(h36_bed(c, t, w, "waiting") is False, "`bed` of someone waiting is not as they said")
    for p, want in ((a, False), (b, True), (w, False)):
        need(h36_mine(c, t, p).get("bed") is want, f"`bed` in GET /me/trips for {p} is not {want}")
    need(h36_cabins(c, t) == ({b.id}, set()),
         "with bed false for one booking and beds enough, rooms and `unplaced` should hold only Bo's bed")
    need(ok(c.call("GET", f"/trips/{t}/cabins", None, a)).get("room") is None, "someone who needs no bed is shown a room")

    need(c.view(t).get("places_taken") == 3, "a booking that needs no bed does not take its places on the trip")
    meal = ok(c.call("POST", f"/trips/{t}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), 201)["id"]
    rows = ok(c.call("GET", f"/trips/{t}/meals", None, c.chair)).get("meals") or []
    need([m.get("headcount") for m in rows if m.get("id") == meal] == [3], "the meal is not for all three people")
    ok(c.call("POST", f"/trips/{t}/costs", {"description": "Bus", "amount": "9.00", "paid_by": b.id}, c.chair), 201)
    need(h36_owes(c, t) == {a.id: 600, b.id: 300}, f"900 pence for three people is shared as {h36_owes(c, t)}")

    # someone waiting may change it too, and the choice stays with the booking when a place comes free
    ok(c.signup(t, w, bed=True))
    need(h36_bed(c, t, w, "waiting") is True, "someone waiting could not change `bed`")
    ok(c.signup(t, w, bed=False))
    ok(c.dropout(t, b))
    need(c.wait(lambda: w.id in c.going(t)), "the person waiting did not get the free place")
    need(h36_bed(c, t, w) is False, "the choice of no bed was lost when a place came free")
    need(h36_cabins(c, t) == (set(), set()), "someone who moved up and needs no bed is in a room or `unplaced`")


@check(37, "b", config={"signup_closes_hours": 240, "no_bed_alert": True})
def t37b_changing_it(c):
    """Changing `bed` on a booking: the bed passes on or is given; after sign-ups closed, not after the start."""
    c.set_now(START - days(12))
    a, b, d, x = c.members("Anna Ash", "Bo King", "Dora Dale", "Xavier Xu")
    people = {p.id: p for p in (a, b, d)}
    t = h36_trip(c)
    h36_rooms(c, t, ("Oak", 1))
    h36_book(c, t, a)
    h36_book(c, t, b)
    h36_book(c, t, d, bed=False)
    bedded, out = h36_cabins(c, t)
    need(len(bedded) == 1 and len(out) == 1 and d.id not in bedded | out,
         "with one bed, two who need one and one who does not, `unplaced` should have just one of the two")
    has, lacks = people[bedded.pop()], people[out.pop()]

    c.set_now(T0)   # 238 hours before the start: sign-ups have closed
    h36_expect(c.signup(t, x), 409, "a new sign-up after sign-ups closed")
    mark = c.mark()
    h36_done(c.signup(t, has, bed=False), "a member going giving up their bed after sign-ups closed")
    need(h36_cabins(c, t) == ({lacks.id}, set()), "a bed that was given up did not go to the one who had none")
    need(c.wait(lambda: any("Oak" in str(m.get("body")) for m in c.since(mark, lacks, "room"))),
         "whoever got the bed that was given up was not told their room")
    ok(c.signup(t, has))
    need(h36_bed(c, t, has) is False, "signing up again without `bed` changed it")

    mark = c.mark()
    h36_done(c.signup(t, has, bed=True), "a member asking for a bed again")
    need(h36_cabins(c, t) == ({lacks.id}, {has.id}), "someone who wants a bed again, with none free, is not in `unplaced`")
    # ticket 08: the contacts hear of someone going who has no bed
    need(c.wait(lambda: any(has.name in h36_text(m) for m in c.since(mark, CHAIR, "no_bed"))),
         "the contacts got no no_bed mail about someone who wants a bed again when none is free")

    h36_rooms(c, t, ("Oak", 3))
    mark = c.mark()
    h36_done(c.signup(t, d, bed=True), "a member who needed no bed asking for one")
    need(h36_cabins(c, t) == ({a.id, b.id, d.id}, set()), "someone who now wants a bed did not get the free one")
    need(c.wait(lambda: any("Oak" in str(m.get("body")) for m in c.since(mark, d, "room"))),
         "someone given a bed by asking for one was not told their room")

    c.set_now(START + minutes(5))
    h36_expect(c.signup(t, a, bed=False), 409, "changing `bed` once the trip has started")
    need(h36_bed(c, t, a) is True, "a refused change of `bed` was made")


@check(37, "c", tags=("wording", "export"))
def t37c_sheet_restore_export(c):
    """`no bed needed` on the sheet; the choice survives cancel and restore, and export and import."""
    a, b, w = c.members("Anna Ash", "Bo King", "Wanda Wren")
    t = h36_trip(c, places=3)
    h36_rooms(c, t, ("Oak", 6))
    h36_book(c, t, a, guest_name="Tom Thorn", bed=False)
    h36_book(c, t, b)
    h36_book(c, t, w, "waiting", bed=False)

    def sheet_ok(k, when):
        lines = h36_sheet(k, t)
        mine = [x for x in lines if "Anna Ash" in x]
        need(len(mine) == 1 and mine[0].endswith("no bed needed") and "Tom Thorn" in mine[0],
             f"the sheet's line for someone with a guest who needs no bed is {mine} ({when})")
        need("no room" not in mine[0], f"the sheet says `no room` beside `no bed needed` ({when})")
        need(any("Bo King" in x and x.endswith("Oak") for x in lines), f"the sheet's line for Bo lost the room ({when})")

    sheet_ok(c, "at first")
    ok(c.call("POST", f"/trips/{t}/cancel", {}, c.chair))
    ok(c.call("POST", f"/trips/{t}/restore", {}, c.chair))
    need(h36_bed(c, t, a) is False and h36_bed(c, t, b) is True and h36_bed(c, t, w, "waiting") is False,
         "`bed` is not as it was after the trip was cancelled and restored")
    need(h36_cabins(c, t) == ({b.id}, set()), "after restoring, the rooms or `unplaced` have someone who needs no bed")
    sheet_ok(c, "after restoring")

    d = reloaded(c, export(c))
    try:
        need(h36_bed(d, t, a) is False and h36_bed(d, t, b) is True and h36_bed(d, t, w, "waiting") is False,
             "`bed` is not the same after export and import")
        need(h36_cabins(d, t) == ({b.id}, set()), "after an import someone who needs no bed is in a room or `unplaced`")
    finally:
        d.close()
    d = reloaded(c, old_export())
    try:
        going = d.view(1).get("going") or []
        need(going and all(e.get("bed") is True for e in going), "not everyone in an old export needs a bed")
    finally:
        d.close()


@check(37, "r", config={"no_bed_alert": True})
def t37r_no_bed_alert_leaves_them_out(c):
    """Ticket 08's alert is about people without a bed who need one, and still comes for them."""
    a, b, y = c.members("Anna Ash", "Bo King", "Cyril Cole")
    t = h36_trip(c)
    h36_rooms(c, t, ("Oak", 1))
    h36_book(c, t, a)
    mark = c.mark()
    h36_book(c, t, b, bed=False)
    c.quiet()
    need(not c.since(mark, kind="no_bed"), "a no_bed mail came about someone who needs no bed")
    need(h36_cabins(c, t) == ({a.id}, set()), "someone who needs no bed is in `unplaced`, or took a bed")
    h36_book(c, t, y)
    need(c.wait(lambda: c.since(mark, kind="no_bed")), "someone who needs a bed and has none caused no no_bed mail")
    c.quiet(2)
    got = c.since(mark, kind="no_bed")
    need(len(got) == 1 and str(got[0].get("to")).lower() == CHAIR, f"{len(got)} no_bed mails came, not one to the contact")
    text = h36_text(got[0])
    need("Cyril Cole" in text and "Bo King" not in text, "the no_bed mail does not name just the one without a bed")
    need(h36_cabins(c, t) == ({a.id}, {y.id}), "`unplaced` is not just the one who needs a bed and has none")


@check(37, "s")
def t37s_bed_charges_leave_them_out(c):
    """Ticket 22's charge for beds is made only to people who have one."""
    a, b = c.members("Anna Ash", "Bo King")
    t = h36_trip(c)
    h36_rooms(c, t, ("Oak", 4, "10.00"))
    h36_book(c, t, a, guest_name="Tom Thorn", bed=False)
    h36_book(c, t, b)
    ids = ok(c.call("POST", f"/trips/{t}/cabins/charge", {"paid_by": c.chair.id}, c.chair), 200).get("cost_ids")
    rows = h36_costs(c, t)
    need(isinstance(ids, list) and len(ids) == 1 and [r.get("id") for r in rows] == ids,
         f"charging for beds made {len(rows)} costs, not one: someone who needs no bed was charged, or nobody was")
    need(rows[0].get("amount_pence") == 1000, f"Bo's bed at 10.00 was charged as {rows[0].get('amount_pence')!r}")
    need(h36_owes(c, t) == {b.id: 1000}, f"the bed is owed as {h36_owes(c, t)}, not 1000 by Bo alone")


# --------------------------------------------------------------------- 38 message to the trip
@check(38, "a", tags=("export",))
def t38a_who_may_write_and_read(c):
    a = c.member("Mary O'Brien", email="mary.obrien@members.example")
    b, w, x = c.members("Bo King", "Wanda Wren", "Xavier Xu")
    t = h36_trip(c, places=2)
    h36_book(c, t, a)
    h36_book(c, t, b)
    h36_book(c, t, w, "waiting")
    h36_lead(c, t, a)

    before = h36_log(c)
    ids = [h36_sent(c, t, c.chair, "  Bring gaiters.  ")]
    h36_one_entry(before, h36_log(c), None, t, "an organiser's message")
    c.set_now(T0 + hours(1))
    ids.append(h36_sent(c, t, c.chair, "You may still get a place.", to="waiting"))
    c.set_now(T0 + hours(2))
    ids.append(h36_sent(c, t, c.chair, "x" * 2000, to="everyone"))
    c.set_now(T0 + hours(3))
    ids.append(h36_sent(c, t, a, "Meet me by the church.", to="going"))
    need(len(set(ids)) == 4, f"four messages have the numbers {ids}")

    for who, to in ((a, "waiting"), (a, "everyone"), (b, "going"), (w, "waiting"), (x, "going")):
        h36_expect(h36_send(c, t, who, "Hello.", to=to), 403, f"{who} writing to {to}")
    for what, body in {"an empty text": {"text": ""}, "a blank text": {"text": "   "}, "no text": {},
                       "2001 characters": {"text": "x" * 2001}, "a number for a text": {"text": 5},
                       "an unknown `to`": {"text": "Hello.", "to": "all"}}.items():
        h36_expect(c.call("POST", f"/trips/{t}/messages", body, c.chair), 400, f"a message with {what}")
    h36_expect(h36_send(c, 99999, c.chair, "Hello."), 404, "a message to a trip that does not exist")

    full = h36_messages(c, t, c.chair)
    need([m.get("id") for m in full] == ids, "an organiser does not read every message, oldest first, and no refused one")
    need([m.get("to") for m in full] == ["going", "waiting", "everyone", "going"], "`to` is not as it was sent")
    need(str(full[0].get("text")).strip() == "Bring gaiters." and full[2].get("text") == "x" * 2000,
         "the text of a message is not as it was sent")
    need(h36_same_time(full[1].get("at"), T0 + hours(1)), f"a message sent at {iso(T0 + hours(1))} has `at` {full[1].get('at')!r}")
    need(full[3].get("from_name") == "Mary O'Brien", "an organiser does not see the sender's full name")
    seen = h36_messages(c, t, b)
    need([m.get("id") for m in seen] == [ids[0], ids[2], ids[3]], "someone going does not read just those to going and everyone")
    # ticket 06: members see other members' names in short form
    need(seen[2].get("from_name") == "Mary O.", f"a member sees the sender as {seen[2].get('from_name')!r}, not 'Mary O.'")
    need([m.get("id") for m in h36_messages(c, t, w)] == [ids[1], ids[2]],
         "someone waiting does not read just those to waiting and everyone")
    h36_expect(c.call("GET", f"/trips/{t}/messages", None, x), 403, "reading the messages with no booking")

    ok(c.dropout(t, b))
    need(c.wait(lambda: w.id in c.going(t)), "the person waiting did not get the free place")
    need([m.get("id") for m in h36_messages(c, t, w)] == [ids[0], ids[2], ids[3]],
         "someone who has just got a place does not read what was sent to those going before")
    h36_expect(c.call("GET", f"/trips/{t}/messages", None, b), 403, "reading the messages after dropping out")

    n = h36_copy(c, t)
    need(h36_messages(c, n, c.chair) == [], "a copy of a trip came with messages")
    d = reloaded(c, export(c))
    try:
        def key(rows):
            return [(m.get("id"), m.get("at"), m.get("from_name"), m.get("to"), m.get("text")) for m in rows]
        need(key(h36_messages(d, t, d.chair)) == key(full), "the messages are not the same after export and import")
    finally:
        d.close()
    d = reloaded(c, old_export())
    try:
        need(h36_messages(d, 1, d.chair) == [], "a trip from an old export has messages")
    finally:
        d.close()


@check(38, "b", tags=("wording",))
def t38b_the_mail(c):
    """Who gets a `message` mail, on any trip, and what it says to each reader. Whether the sender has
    one is left to part c."""
    a = c.member("Mary O'Brien", email="mary.obrien@members.example")
    o = c.member("Olive Oak", organiser=True)
    b, w = c.members("Bo King", "Wanda Wren")
    t = h36_trip(c, places=4)
    h36_book(c, t, a)
    h36_book(c, t, b, guest_name="Tom Thorn")
    h36_book(c, t, o)
    h36_book(c, t, w, "waiting")
    h36_lead(c, t, a)

    mark = c.mark()
    said = "Bring gaiters, it has rained all week."
    h36_sent(c, t, a, f"{said} Ask {w.email} about boots.")
    need(c.wait(lambda: c.since(mark, b, "message") and c.since(mark, o, "message")), "people going got no `message` mail")
    c.quiet(2)
    for p, name in ((b, "Mary O."), (o, "Mary O'Brien")):
        got = c.since(mark, p, "message")
        need(len(got) == 1, f"{p} got {len(got)} mails for one message")
        body = h36_flat(got[0].get("body"))
        need("Ridge walk" in str(got[0].get("subject")), "the subject of the mail does not name the trip")
        need(said in body, "the body of the mail does not have the text")
        need(name in body, f"the body of the mail to {p} does not have the sender's name as {name!r}")
        # ticket 07: no mail holds another member's address or phone
        need(w.email not in body.lower() and a.email not in body.lower() and a.phone not in body,
             "the mail holds another member's address or phone number")
    need("O'Brien" not in h36_text(c.since(mark, b, "message")[0]), "a member reads the sender's full name")
    need(not c.since(mark, w, "message"), "someone waiting got a message to those going")

    for to, people in (("waiting", [w]), ("everyone", [a, b, o, w])):
        mark = c.mark()
        h36_sent(c, t, c.chair, said, to=to)
        h36_got(c, mark, "message", people, f"a message to {to}")

    empty = h36_trip(c, title="Nobody yet", starts=START + days(5))
    mark = c.mark()
    n = h36_sent(c, empty, c.chair, said, to="everyone")
    need([m.get("id") for m in h36_messages(c, empty, c.chair)] == [n], "a message nobody could read was not kept")
    h36_got(c, mark, "message", [], "a message on a trip nobody is booked on")

    off = h36_trip(c, title="Called off", starts=START + days(6))
    h36_book(c, off, b)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair))
    mark = c.mark()
    h36_sent(c, off, c.chair, said)
    h36_got(c, mark, "message", [b], "a message on a cancelled trip")
    c.set_now(START + minutes(30))
    mark = c.mark()
    h36_sent(c, t, c.chair, said)
    h36_got(c, mark, "message", [a, b, o], "a message on a trip that has started")


# Until 87, from which the sender gets a copy.
@check(38, "c", until=87, config={"club_contact": "desk@club.example"})
def t38c_the_sender_is_left_out(c):
    """The rule stated here: nobody is mailed about what they have just done themselves."""
    a, b = c.members("Anna Ash", "Bo King")
    t = h36_trip(c)
    for p in (c.chair, a, b):
        h36_book(c, t, p)
    h36_lead(c, t, a)
    mark = c.mark()
    h36_sent(c, t, c.chair, "Bring gaiters.")
    h36_got(c, mark, "message", [a, b], "a message by an organiser who is going")
    mark = c.mark()
    h36_sent(c, t, a, "Meet me by the church.")
    h36_got(c, mark, "message", [c.chair, b], "a message by the leader")

    alone = h36_trip(c, title="Alone", starts=START + days(5))
    h36_book(c, alone, c.chair)
    mark = c.mark()
    n = h36_sent(c, alone, c.chair, "Is anybody there?", to="everyone")
    h36_got(c, mark, "message", [], "a message whose sender is the only one booked")
    need([m.get("id") for m in h36_messages(c, alone, c.chair)] == [n], "a message that only its sender could read was not kept")


# ----------------------------------------------------------------------------------- 39 lifts
@check(39, "a")
def t39a_cars_and_seats(c):
    a, b, d, e, w = c.members("Anna Ash", "Bo King", "Cyril Cole", "Dora Dale", "Wanda Wren")
    t = h36_trip(c, places=6)
    h36_book(c, t, a, guest_name="Tom Thorn")
    h36_book(c, t, b, guest_name="Gus Gale")
    h36_book(c, t, d)
    h36_book(c, t, e)
    h36_book(c, t, w, "waiting")

    car = h36_car(c, t, a, seats=3)
    row = h36_one_car(c, t, car)
    need((row.get("driver_id"), row.get("driver_name"), row.get("from")) == (a.id, "Anna Ash", H36_FROM)
         and h36_same_time(row.get("leaves_at"), H36_LEAVES), f"a new car is shown as {row}")
    need((row.get("seats"), row.get("free"), row.get("riders")) == (3, 3, []),
         "a car of 3 seats, whose driver has a guest, does not have 3 free and no riders")
    for what, more in {"0 seats": {"seats": 0}, "9 seats": {"seats": 9}, "2.5 seats": {"seats": 2.5},
                       "a blank `from`": {"frm": " "}, "a `from` of 201 characters": {"frm": "x" * 201},
                       "a `from` of two lines": {"frm": "Station\nnorth side"},
                       "a time after the start": {"leaves": START + minutes(1)},
                       "a time that is not one": {"leaves": "early"}}.items():
        h36_expect(h36_offer(c, t, d, **more), 400, f"a lift with {what}")
    h36_expect(h36_offer(c, t, a), 409, "a second car from the same driver")
    h36_expect(h36_offer(c, t, w), 409, "a lift offered by someone only waiting")
    h36_expect(h36_offer(c, 99999, a), 404, "a lift on a trip that does not exist")

    h36_rides(c, t, car, b)
    need(h36_seats(c, t, car) == (1, [(b.id, 2)]), f"a rider with a guest gives {h36_seats(c, t, car)}, not two seats taken")
    h36_rides(c, t, car, b)
    need(h36_seats(c, t, car) == (1, [(b.id, 2)]), "asking again changed the seats")
    h36_rides(c, t, car, d)
    h36_expect(h36_ride(c, t, car, e), 409, "a seat in a full car")
    h36_rides(c, t, car, e, ride=False)
    need(h36_seats(c, t, car) == (0, [(b.id, 2), (d.id, 1)]), f"riders are {h36_seats(c, t, car)}, not Bo and then Cyril")
    h36_expect(h36_ride(c, t, car, w), 409, "a seat for someone only waiting")
    h36_expect(h36_ride(c, t, 99999, e), 404, "a car that does not exist")
    h36_expect(h36_offer(c, t, d), 409, "a lift offered by someone who has a seat")
    car2 = h36_car(c, t, e, seats=1, leaves=START)
    h36_expect(h36_ride(c, t, car2, d), 409, "a seat for someone who has one in another car")
    h36_expect(h36_ride(c, t, car2, a), 409, "a seat for someone who is driving")
    h36_rides(c, t, car, d, ride=False)
    h36_rides(c, t, car2, d)
    need(h36_seats(c, t, car)[0] == 1 and h36_seats(c, t, car2) == (0, [(d.id, 1)]), "a rider could not change cars")

    seen = h36_cars(c, t, b)
    need([x.get("id") for x in seen] == [car, car2], "the cars are not in the order they were added")
    need(seen[0].get("driver_name") == "Anna A." and [r.get("name") for r in seen[1].get("riders") or []] == ["Cyril C."],
         "a member does not see the driver and riders by their short names (ticket 06)")
    h36_expect(c.call("GET", f"/trips/{t}/cars", None, w), 403, "GET /cars for someone only waiting")

    # a guest added later: a second seat, or 409 and they keep the first
    t2 = h36_trip(c, title="Second walk", starts=START + days(3))
    for p in (a, d, e):
        h36_book(c, t2, p)
    car = h36_car(c, t2, a, seats=2)
    h36_rides(c, t2, car, d)
    h36_rides(c, t2, car, e)
    h36_book(c, t2, d, guest_name="Gil Gorse")
    h36_expect(h36_ride(c, t2, car, d), 409, "a second seat for a new guest in a full car")
    need(h36_seats(c, t2, car) == (0, [(d.id, 1), (e.id, 1)]), "a refused second seat changed who has seats")
    h36_rides(c, t2, car, e, ride=False)
    h36_rides(c, t2, car, d)
    need(h36_seats(c, t2, car) == (0, [(d.id, 2)]), "someone who has since added a guest did not get the second seat")

    ok(c.call("POST", f"/trips/{t2}/cancel", {}, c.chair))
    h36_expect(h36_offer(c, t2, e, leaves=START + days(3) - hours(1)), 409, "a lift on a cancelled trip")
    c.set_now(START + minutes(5))
    h36_expect(h36_ride(c, t, car2, d, ride=False), 409, "a change of seat once the trip has started")


@check(39, "b", tags=("wording",))
def t39b_mails(c):
    a, b, d, e = c.members("Anna Ash", "Bek Birch", "Cyril Cole", "Dora Dale")
    ok(c.call("PATCH", "/me", {"timezone": "Asia/Bishkek"}, b))
    t = h36_trip(c)
    for p in (a, b, d, e):
        h36_book(c, t, p)
    car = h36_car(c, t, a, seats=4)

    def driver_hears(mark, rider, what):
        h36_got(c, mark, "car_rider", [a], what)
        text = h36_text(c.since(mark, a, "car_rider")[0])
        need("Ridge walk" in text and h36_short(rider.name) in text, f"{what}: the car_rider mail does not name the rider and the trip")
        need(rider.name not in text, f"{what}: a driver who is a member reads the rider's full name (ticket 06)")

    for p in (b, d, e):
        mark = c.mark()
        h36_rides(c, t, car, p)
        driver_hears(mark, p, f"{p} taking a seat")
    mark = c.mark()
    h36_rides(c, t, car, d)
    h36_got(c, mark, "car_rider", [], "asking again for a seat one has")
    mark = c.mark()
    h36_rides(c, t, car, d, ride=False)
    driver_hears(mark, d, "a rider giving up their seat")

    t2 = h36_trip(c, title="Called off", starts=START + days(4))
    for p in (a, d):
        h36_book(c, t2, p)
    car2 = h36_car(c, t2, a)
    h36_rides(c, t2, car2, d)
    need(c.wait(lambda: any("Called off" in h36_text(m) for m in c.since(mark, a, "car_rider"))), "a new rider sent no car_rider")
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t2}/cancel", {}, c.chair))
    c.quiet()
    need(not c.since(mark, kind="car_gone") and not c.since(mark, kind="car_rider"),
         "cancelling the trip sent a car_gone or car_rider mail")

    c.set_now(H36_LATE)
    mark = c.mark()
    ok(c.dropout(t, e))
    driver_hears(mark, e, "a rider dropping out of the trip")
    mark = c.mark()
    h36_done(c.call("DELETE", f"/trips/{t}/cars/{car}", None, a), "a driver taking their car away")
    need(c.wait(lambda: c.since(mark, b, "car_gone")), "a rider whose car was taken away got no car_gone mail")
    c.quiet(2)
    need(len(c.since(mark, b, "car_gone")) == 1, "a rider got more than one car_gone mail")
    need(not c.since(mark, d, "car_gone") and not c.since(mark, e, "car_gone"), "a car_gone mail went to someone not in the car")
    text = h36_flat(h36_text(c.since(mark, b, "car_gone")[0]))
    need("Ridge walk" in text and H36_FROM in text, "the car_gone mail does not name the trip and where the car was to leave from")
    # ticket 01: times in the reader's own zone, with the zone in brackets
    need("Wednesday 20 January 2027 at 14:30 (Asia/Bishkek)" in text,
         "the car_gone mail does not say when the car was to leave as a Bishkek member reads it")


@check(39, "c", tags=("export",))
def t39c_what_becomes_of_a_car(c):
    """The trip moved, a rider or driver no longer going (rule of 36), an organiser taking a car away
    (rule of 31), a copy, export and import. That cancelling keeps the cars is reversed by 74; not here."""
    a, b, d, e, f = c.members("Anna Ash", "Bo King", "Cyril Cole", "Dora Dale", "Finn Fir")
    t = h36_trip(c, places=8)
    h36_book(c, t, a)
    h36_book(c, t, b, guest_name="Gus Gale")
    for p in (d, e, f):
        h36_book(c, t, p)
    car, other = h36_car(c, t, a, seats=4), h36_car(c, t, e, seats=2, frm="Market place", leaves=START - hours(3))
    h36_rides(c, t, car, b)
    h36_rides(c, t, car, d)
    h36_rides(c, t, other, f)

    # any mail for the seats just taken must have gone before the mark
    need(c.wait(lambda: len(c.since(kind="car_rider")) >= 3), "riders taking seats sent no car_rider mails")
    mark = c.mark()
    ok(c.call("PATCH", f"/trips/{t}", {"starts_at": iso(START + hours(2))}, c.chair))
    need(h36_same_time(h36_one_car(c, t, car).get("leaves_at"), H36_LEAVES + hours(2))
         and h36_same_time(h36_one_car(c, t, other).get("leaves_at"), START - hours(1)),
         "moving the trip by two hours did not move each car's leaves_at by two hours")
    c.quiet(2)
    need(not c.since(mark, kind="car_rider") and not c.since(mark, kind="car_gone"), "moving the trip sent a mail about a car")

    def key(rows):
        return [(x.get("id"), x.get("driver_id"), x.get("from"), x.get("leaves_at"), x.get("seats"), x.get("free"),
                 [(r.get("member_id"), r.get("seats")) for r in x.get("riders") or []]) for x in rows]
    k = reloaded(c, export(c))
    try:
        need(key(h36_cars(k, t)) == key(h36_cars(c, t)), "the cars are not the same after export and import")
    finally:
        k.close()
    k = reloaded(c, old_export())
    try:
        need(h36_cars(k, 1) == [], "a trip from an old export has cars")
    finally:
        k.close()
    need(h36_cars(c, h36_copy(c, t)) == [], "a copy of a trip came with cars")

    h36_expect(c.call("DELETE", f"/trips/{t}/cars/{other}", None, f), 403, "a rider taking the car away")
    h36_expect(c.call("DELETE", f"/trips/{t}/cars/99999", None, c.chair), 404, "taking away a car that does not exist")
    before = h36_log(c)
    h36_done(c.call("DELETE", f"/trips/{t}/cars/{other}", None, c.chair), "an organiser taking a car away")
    h36_one_entry(before, h36_log(c), e, t, "an organiser taking a member's car away")
    need([x.get("id") for x in h36_cars(c, t)] == [car], "a car taken away is still there")

    h36_leaves_club(c, b)
    need(h36_seats(c, t, car) == (3, [(d.id, 1)]),
         f"after a rider with a guest left the club the car has {h36_seats(c, t, car)}, not both seats free")
    c.set_now(H36_LATE + hours(2))   # the trip now starts two hours later
    mark = c.mark()
    ok(c.dropout(t, a))
    need(h36_cars(c, t) == [], "the car of a driver who is no longer going is still there")
    need(c.wait(lambda: c.since(mark, d, "car_gone")), "a rider whose driver dropped out got no car_gone mail")


# ----------------------------------------------------------------------------- 40 petrol money
@check(40, "a", config={"mileage_rate": 0.45})
def t40a_fuel_is_a_shared_cost(c):
    a, b, d = c.members("Anna Ash", "Bo King", "Cyril Cole")
    t = h36_trip(c)
    h36_book(c, t, b, guest_name="Gus Gale")
    h36_book(c, t, a)
    h36_book(c, t, d)
    car = h36_car(c, t, a, seats=4)
    need("fuel_cost_id" in h36_one_car(c, t, car) and h36_one_car(c, t, car)["fuel_cost_id"] is None,
         "a car with no fuel entered does not have fuel_cost_id null")
    h36_rides(c, t, car, d)
    h36_rides(c, t, car, b)

    before = h36_log(c)
    n = h36_fuelled(c, t, car, c.chair, miles=10)
    # the rule of ticket 31: the log says what an organiser did to a member, here the driver
    h36_one_entry(before, h36_log(c), a, t, "an organiser entering the fuel for a driver")
    x = h36_fuel_cost(c, t, n)
    need((x.get("description"), x.get("category"), x.get("paid_by")) == ("Fuel", "travel", a.id),
         f"the fuel is not a cost `Fuel`, `travel`, paid by the driver: {x}")
    need(x.get("amount_pence") == 450, f"10 miles at 0.45 is {x.get('amount_pence')!r}, not 450 pence")
    need(x.get("shared_by") == [a.id, d.id, b.id],
         f"shared_by is {x.get('shared_by')}, not the driver and then the riders in the order they took their seats")
    need(h36_one_car(c, t, car).get("fuel_cost_id") == n, "the car does not show its fuel_cost_id")
    # ticket 35: a guest is a head, and odd pennies go to the first heads in sign-up order (Bo and the guest)
    need(h36_owes(c, t) == {b.id: 226, a.id: 112, d.id: 112},
         f"450 pence for four people is owed as {h36_owes(c, t)}, not 226 by Bo with a guest and 112 each by the others")

    # ticket 05: an exact half penny is rounded down
    need(h36_fuelled(c, t, car, a, miles=12.5) == n, "entering the fuel again gave another cost_id")
    got = h36_fuel_cost(c, t, n).get("amount_pence")
    need(got == 562, f"12.5 miles at 0.45 (562.5 pence) is {got!r}, not 562")


@check(40, "b", tags=("export",), config={"mileage_rate": 0.45})
def t40b_again_and_afterwards(c):
    """The same cost each time, with the people in the car then; deleted, exported, rate changed, car gone."""
    a, b = c.members("Anna Ash", "Bo King")
    t = h36_trip(c)
    h36_book(c, t, a)
    h36_book(c, t, b)
    car = h36_car(c, t, a)
    n = h36_fuelled(c, t, car, a, amount="20.00")

    def is_now(amount, people, when, k=c):
        x = h36_fuel_cost(k, t, n)
        need((x.get("amount_pence"), x.get("shared_by")) == (amount, people),
             f"{when} the fuel is {x.get('amount_pence')} pence shared by {x.get('shared_by')}, not {amount} by {people}")

    is_now(2000, [a.id], "with no riders")
    need(h36_owes(c, t) == {a.id: 2000}, "the fuel of a car with no riders is not the driver's alone")
    h36_rides(c, t, car, b)
    is_now(2000, [a.id], "after somebody got in")
    need(h36_fuelled(c, t, car, a, amount=30) == n, "entering the fuel again gave another cost_id")
    is_now(3000, [a.id, b.id], "entered again with a rider")
    h36_rides(c, t, car, b, ride=False)
    is_now(3000, [a.id, b.id], "after the rider got out")
    need(h36_fuelled(c, t, car, a, miles=10) == n, "going over to miles gave another cost_id")
    is_now(450, [a.id], "entered in miles")

    (c.data / "config.json").write_text(json.dumps({"mileage_rate": 0.9}))
    c.restart()
    is_now(450, [a.id], "after the club's rate changed")

    d = reloaded(c, export(c))
    try:
        is_now(450, [a.id], "after export and import", d)
        need(h36_one_car(d, t, car).get("fuel_cost_id") == n, "after an import the car has lost its fuel_cost_id")
        need(h36_fuelled(d, t, car, d.chair, amount="5.00") == n, "after an import entering the fuel made another cost")
        is_now(500, [a.id], "entered again after an import", d)
    finally:
        d.close()

    ok(c.call("DELETE", f"/trips/{t}/costs/{n}", None, c.chair))
    need(h36_one_car(c, t, car).get("fuel_cost_id") is None, "fuel_cost_id still shows a cost that was deleted")
    n = h36_fuelled(c, t, car, a, amount="7.00")
    is_now(700, [a.id], "entered again after it was deleted")
    need(h36_one_car(c, t, car).get("fuel_cost_id") == n, "the car does not show the new fuel cost")
    h36_done(c.call("DELETE", f"/trips/{t}/cars/{car}", None, a), "taking the car away")
    is_now(700, [a.id], "after the car was taken away")


@check(40, "c", config={"mileage_rate": 0.05})
def t40c_refusals_and_setting(c):
    a, b, x = c.members("Anna Ash", "Bo King", "Xavier Xu")
    t = h36_trip(c)
    h36_book(c, t, a)
    h36_book(c, t, b)
    car = h36_car(c, t, a)
    h36_rides(c, t, car, b)

    for what, body in {"neither amount nor miles": {}, "both amount and miles": {"amount": "5.00", "miles": 10},
                       "an amount that is not one": {"amount": "five"}, "0 miles": {"miles": 0},
                       "miles below 0": {"miles": -3}, "two figures after the point": {"miles": 10.25},
                       "half a penny's worth of miles": {"miles": 0.1}}.items():
        h36_expect(h36_fuel(c, t, car, a, **body), 400, f"fuel with {what}")
    for who in (b, x):
        h36_expect(h36_fuel(c, t, car, who, amount="5.00"), 403, f"fuel entered by {who}, who is not the driver")
    h36_expect(h36_fuel(c, t, 99999, a, amount="5.00"), 404, "fuel for a car that does not exist")
    h36_expect(h36_fuel(c, 99999, car, c.chair, amount="5.00"), 404, "fuel on a trip that does not exist")
    need(h36_costs(c, t) == [], "refused fuel was recorded as a cost")

    c.set_now(START + days(1))   # it works after the trip too, and accounts can be settled only now
    n = h36_fuelled(c, t, car, a, miles=0.3)
    need(h36_fuel_cost(c, t, n).get("amount_pence") == 1, "0.3 miles at 0.05 (a penny and a half) is not kept as 1 pence")

    config = c.data / "config.json"
    config.write_text("{}")
    c.restart()
    h36_expect(h36_fuel(c, t, car, a, miles=100), 400, "miles in a club that has no rate")
    need(h36_fuelled(c, t, car, a, amount="6.00") == n, "in a club without a rate an amount gave another cost_id")
    ok(c.call("POST", f"/trips/{t}/settle", {}, c.chair))
    h36_expect(h36_fuel(c, t, car, a, amount="8.00"), 409, "fuel once the accounts are settled")
    need(h36_fuel_cost(c, t, n).get("amount_pence") == 600, "fuel refused after settling changed the cost")

    for bad in (0, -0.45, "0.45", True):
        c.kill()
        config.write_text(json.dumps({"mileage_rate": bad}))
        need(not c.start(wait=8), f"the server started with mileage_rate {bad!r}")
        out = c.output().strip()
        need(out and "Traceback" not in out, f"mileage_rate {bad!r} did not stop the server with a plain line")
