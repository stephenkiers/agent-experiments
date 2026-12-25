"""Checks for tickets 66 to 70: a whole group signed up in one go, a second address for mail, somebody who
must hear when a trip's only contact did it, sign-ups stopped by hand, and dates that come along on a copy.
Long-range tickets here: 67, 68, 69 and 70, each with r and s. The retention checks use calls or details of
tickets 31 to 70 as well, so on the tree after ticket 30 they fail because those are not there yet."""
import json
from datetime import date, timedelta

from lib import *  # noqa: F401,F403

H66_DESK = "desk@club.example"
H66_SENT_ON = "Sent to you because the trip's only contact did this."
H66_DATES = ("opens_on", "answers_by", "deposit_by", "decide_by")


# ------------------------------------------------------------------------------------- helpers
def h66_done(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h66_no(reply, status, what):
    """A refusal with exactly this status; with a message unless it is a 403 or 404. Returns the message."""
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    m = j.get("message") if isinstance(j, dict) else None
    if status not in (403, 404):
        need(isinstance(m, str) and m.strip(), f"{what}: the refusal has no message")
    return m or ""


def h66_trip(c, title="Ridge walk", starts=START, places=6, **more):
    j = h66_done(c.call("POST", "/trips", {"title": title, "starts_at": iso(starts), "places": places, **more},
                        c.chair), f"creating a trip with {sorted(more)}", 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def h66_patch(c, t, **body):
    h66_done(c.call("PATCH", f"/trips/{t}", body, c.chair), f"PATCH /trips/{{id}} with {sorted(body)}")


def h66_do(c, t, word, body=None, who=None):
    return h66_done(c.call("POST", f"/trips/{t}/{word}", body or {}, who or c.chair), f"POST /trips/{{id}}/{word}")


def h66_book(c, t, who, status="going", by=None, **body):
    if by is not None:
        body["member_id"] = who.id
    j = h66_done(c.signup(t, by or who, **body), f"signing up {who}")
    need(j.get("status") == status, f"{who} signed up and is {j.get('status')!r}, not {status!r}")


def h66_lead(c, t, who):
    h66_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": who.id}, c.chair), "PUT /trips/{id}/leader")


def h66_contacts(c, t, *people):
    h66_patch(c, t, contacts=[p.id for p in people])


def h66_remove(c, who):
    h66_done(c.call("DELETE", f"/members/{who.id}", None, c.chair), f"removing {who} from the club")


def h66_rows(c, who=None, query=""):
    rows = h66_done(c.call("GET", "/trips" + query, None, who or c.chair), f"GET /trips{query}").get("trips")
    need(isinstance(rows, list), f"GET /trips{query} has no list `trips`")
    return rows


def h66_seen(c, t, who=None):
    """The trip in GET /trips/{id} and in GET /trips, as (where, trip)."""
    row = next((x for x in h66_rows(c, who, "?past=1") if x.get("id") == t), None)
    need(row is not None, "GET /trips?past=1 does not list the trip")
    return ("GET /trips/{id}", c.view(t, who)), ("GET /trips", row)


def h66_booked(c, t):
    """Who is booked and with what, going and waiting, in order."""
    v = c.view(t)
    return [[(e.get("member_id"), e.get("guest_name"), e.get("guest_diet"), e.get("bed")) for e in v.get(part) or []]
            for part in ("going", "waiting")]


def h66_entry(c, t, who):
    v = c.view(t)
    rows = [e for e in (v.get("going") or []) + (v.get("waiting") or []) if e.get("member_id") == who.id]
    need(len(rows) == 1, f"{who} is booked {len(rows)} times on the trip, not once")
    return rows[0]


def h66_log(c):
    rows = h66_done(c.call("GET", "/log", None, c.chair), "GET /log").get("log")
    need(isinstance(rows, list), "GET /log has no list `log`")
    return rows


def h66_new_log(c, before):
    """The entries since `before` that are about something done (from ticket 79 on, refusals are there too)."""
    fresh = h66_log(c)
    for e in before:
        if e in fresh:
            fresh.remove(e)
    return [e for e in fresh if not e.get("refused")]


def h66_same(p, email=None):
    """The same person, not logged in, for a club started from an export or with another address."""
    return Person(p.name, email or p.email, p.phone, p.id)


def h66_again(c, doc, fn):
    d = reloaded(c, doc)
    try:
        return fn(d)
    finally:
        d.close()


def h66_config(c, **values):
    """Start the server again with these settings."""
    c.kill()
    (c.data / "config.json").write_text(json.dumps(values))
    c.up()


def h66_lines(m):
    return [x.strip() for x in str(m.get("body", "")).splitlines()]


def h66_rooms(c, t, *rooms):
    h66_done(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": n, "beds": b} for n, b in rooms]}, c.chair),
             "PUT /trips/{id}/rooms")


def h66_room_of(c, t, who):
    j = h66_done(c.call("GET", f"/trips/{t}/cabins", None, c.chair), "GET /trips/{id}/cabins")
    found = [r.get("name") for r in j.get("rooms") or [] for o in r.get("occupants") or [] if o.get("member_id") == who.id]
    return found[0] if found else None


# ------------------------------------------------------------------- 66 sign up a whole group
def h66_group(c, t, people, who=None, **more):
    """people: Person, or (Person, {what is said about them})."""
    entries = [{"member_id": p[0].id, **p[1]} if isinstance(p, tuple) else {"member_id": p.id} for p in people]
    return c.call("POST", f"/trips/{t}/signups", {"people": entries, **more}, who or c.chair)


def h66_results(reply, *want):
    """want: (person, status) or (person, "waiting", position), in the order of the list."""
    rows = h66_done(reply, "POST /trips/{id}/signups").get("results")
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "the reply has no list `results`")
    got = [(r.get("member_id"), r.get("status")) + ((r.get("position"),) if r.get("status") == "waiting" else ())
           for r in rows]
    need(got == [(w[0].id,) + w[1:] for w in want], f"results are {got}, not {[(w[0].id,) + w[1:] for w in want]}")
    for r in rows:
        if r.get("status") == "refused":
            need(isinstance(r.get("message"), str) and r["message"].strip(), "somebody who is refused has no message")
    return rows


@check(66, "a")
def t66a_each_in_turn(c):
    """Places, waiting, refused; a booking there was; the caller in the list; who is mailed; the log."""
    ann, bo, cy, dee, eve, fay = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North", "Fay Orr")
    t = h66_trip(c, places=5, reserve_limit=1)
    h66_book(c, t, dee)
    before, mark = h66_log(c), c.mark()
    guest = {"guest_name": "Tom Gale", "guest_diet": "vegan", "guest_allergies": ["peanut"], "bed": False}
    h66_results(h66_group(c, t, [(ann, guest), (dee, {"guest_name": "Sue Gale", "bed": False}), c.chair, bo, cy, eve]),
                (ann, "going"), (dee, "going"), (c.chair, "going"), (bo, "going"), (cy, "waiting", 1), (eve, "refused"))
    need(c.going(t) == [dee.id, ann.id, c.chair.id, bo.id] and c.waiting(t) == [cy.id],
         "the people of the group are not going and waiting in the order of the list")
    need(c.view(t).get("places_taken") == 5, "places_taken is not 5 with four people and a guest going")
    e = h66_entry(c, t, ann)
    got = {k: e.get(k) for k in guest}
    need(got == guest, f"what the entry says about a guest and a bed was kept as {got}")
    e = h66_entry(c, t, dee)
    need(e.get("guest_name") is None and e.get("bed") is True, "the booking somebody already had was changed")

    # the mail of ticket 48's words: booked or waiting, to those newly signed up, the caller excepted
    for who, kind in ((ann, "booked"), (bo, "booked"), (cy, "waiting")):
        need(c.wait(lambda: c.since(mark, who, kind)), f"{who}, newly signed up, got no mail of kind {kind}")
    c.quiet(2)
    got = sorted((str(m.get("to")).lower(), m.get("kind")) for m in c.since(mark, trip=True))
    want = sorted([(ann.email, "booked"), (bo.email, "booked"), (cy.email, "waiting")])
    need(got == want, f"the call sent the mails {got}, not {want}")
    new = h66_new_log(c, before)
    got = sorted(str(e.get("member")).lower() for e in new)
    need(got == sorted(p.email for p in (ann, c.chair, bo, cy)),
         f"GET /log gained entries about {got}, not one for each member newly signed up")
    need(all(str(e.get("by")).lower() == CHAIR and e.get("trip_id") == t for e in new),
         "a new entry in GET /log has not the organiser as `by` or not the trip")

    # somebody waiting already stays where they are
    full = h66_trip(c, "Stroll", START + days(3), places=1)
    h66_book(c, full, dee)
    h66_book(c, full, fay, "waiting")
    h66_results(h66_group(c, full, [bo, (fay, {"guest_name": "Una Gale"})]), (bo, "waiting", 2), (fay, "waiting", 1))
    need(h66_entry(c, full, fay).get("guest_name") is None, "the booking of somebody waiting was changed")


@check(66, "b", tags=("wording",))
def t66b_all_or_none_and_together(c):
    ann, bo, cy, dee, eve, fay = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North", "Fay Orr")
    t = h66_trip(c, places=2)
    h66_book(c, t, dee)
    before, log, mark = h66_booked(c, t), h66_log(c), c.mark()
    m = h66_no(h66_group(c, t, [dee, ann, bo, cy], all_or_none=True), 409, "all_or_none with one place for three")
    need("Bo King" in m, f"the message does not name the first who would have to wait, Bo King: {m!r}")
    need("Cy Lane" not in m and "Ann Lee" not in m, f"the message names somebody else than the first in the way: {m!r}")
    m = h66_no(h66_group(c, t, [(ann, {"guest_name": "Tom Gale"})], all_or_none=True), 409,
               "all_or_none with one place for a member and a guest")
    need("Ann Lee" in m, f"the message does not name Ann Lee, who would have to wait with a guest: {m!r}")
    h66_patch(c, t, reserve_limit=0)
    m = h66_no(h66_group(c, t, [ann, eve], all_or_none=True), 409, "all_or_none where the second would be refused")
    need("Eve North" in m, f"the message does not name the one who would be refused, Eve North: {m!r}")
    c.quiet(2)
    need(h66_booked(c, t) == before, "a call refused with all_or_none signed somebody up")
    need(not c.since(mark, trip=True), "a call refused with all_or_none sent a mail")
    need(not [e for e in h66_new_log(c, log) if e.get("member")], "a call refused with all_or_none put a sign-up in GET /log")
    h66_patch(c, t, places=4)
    h66_results(h66_group(c, t, [dee, ann, bo, cy], all_or_none=True), *[(p, "going") for p in (dee, ann, bo, cy)])

    # somebody who is waiting already does not stand in the way
    full = h66_trip(c, "Stroll", START + days(3), places=1)
    h66_book(c, full, dee)
    h66_book(c, full, fay, "waiting")
    h66_results(h66_group(c, full, [dee, fay], all_or_none=True), (dee, "going"), (fay, "waiting", 1))

    # together: also with the one who is only waiting, once they have a place
    hut = h66_trip(c, "Hut weekend", START + days(6), places=3)
    h66_rooms(c, hut, ("Attic", 2), ("Barn", 4))
    h66_book(c, hut, eve)
    h66_results(h66_group(c, hut, [ann, bo, cy], together=True), (ann, "going"), (bo, "going"), (cy, "waiting", 1))
    # whether the two going have beds before the third is going too is not laid down, only that nobody is apart
    need(h66_room_of(c, hut, ann) == h66_room_of(c, hut, bo), "two people signed up together are not in the same room")
    h66_done(c.dropout(hut, eve), "a drop-out")
    need(c.wait(lambda: cy.id in c.going(hut)), "the first waiting did not get the free place")
    c.wait(lambda: h66_room_of(c, hut, cy))
    rooms = [h66_room_of(c, hut, p) for p in (ann, bo, cy)]
    need(rooms[0] and len(set(rooms)) == 1, f"the three signed up together are in the rooms {rooms}")
    h66_results(h66_group(c, hut, [dee], together=True), (dee, "waiting", 1))


@check(66, "c", config={"one_trip_at_a_time": True, "emergency_required": True})
def t66c_refusals_and_what_an_organiser_may(c):
    ann, bo, gone = c.members("Ann Lee", "Bo King", "Gus Gone")
    crowd = [c.member(f"Pat Number{n}") for n in range(29)]
    h66_remove(c, gone)
    # tickets 34, 53 and 62: an organiser signs up somebody else without a contact, walks or an open day
    t = h66_trip(c, places=40, needs_trips=3, opens_on="2027-01-15")
    other = h66_trip(c, "Stroll", START + hours(1))
    h66_book(c, other, bo, by=c.chair)
    # ticket 55: Bo is going on a trip that clashes, which refuses him and nobody else
    h66_results(h66_group(c, t, [bo] + crowd[:2]), (bo, "refused"), (crowd[0], "going"), (crowd[1], "going"))
    need(c.going(t) == [p.id for p in crowd[:2]], "one who is refused stopped the others, or was signed up")

    before, mark = h66_booked(c, t), c.mark()
    class Nobody:
        id = 99999
    for people, why in (([], "an empty list"), ([ann] + crowd + [bo], "31 people"), ([ann, crowd[3], ann], "the same member twice"),
                        ([ann, Nobody], "somebody who does not exist"), ([ann, gone], "somebody who has left the club"),
                        ([ann, (crowd[3], {"bed": "yes"})], "a bed that is not true or false"),
                        ([ann, (crowd[3], {"guest_name": "Tom", "guest_allergies": 5})], "allergies that are not a list")):
        h66_no(h66_group(c, t, people), 400, f"a group with {why}")
    for body in ({"people": "everyone"}, {"people": {"member_id": ann.id}}):
        h66_no(c.call("POST", f"/trips/{t}/signups", body, c.chair), 400, "people that is not a list")
    h66_no(h66_group(c, t, [ann], who=ann), 403, "a group signed up by a member")
    h66_no(h66_group(c, 99999, [ann]), 404, "a group on a trip that does not exist")
    need(h66_booked(c, t) == before, "a refused call signed somebody up")

    off = h66_trip(c, "Rained off", START + days(5))
    h66_do(c, off, "cancel")
    h66_no(h66_group(c, off, [ann]), 409, "a group on a cancelled trip")
    early = h66_trip(c, "Early walk", T0 + hours(30))
    c.set_now(T0 + hours(31))
    h66_no(h66_group(c, early, [ann]), 409, "a group on a trip that has started")
    c.quiet(1)
    need(not c.since(mark, trip=True), "a refused call sent a mail")

    rows = h66_done(h66_group(c, t, [ann] + crowd), "a group of 30").get("results") or []
    need([r.get("status") for r in rows] == ["going"] * 30, "not all of a group of 30 are going on a trip with 40 places")


# -------------------------------------------------------------- 67 a second address for mail
def h66_second(c, who, value):
    return c.call("PATCH", "/me", {"second_email": value}, who)


def h66_set_second(c, who, value):
    h66_done(h66_second(c, who, value), f"PATCH /me with second_email {value!r}")
    h66_has_second(c, who, value, "after PATCH /me")


def h66_has_second(c, who, value, when):
    j = h66_done(c.call("GET", "/me", None, who), "GET /me")
    need("second_email" in j, "GET /me has no second_email")
    got = j["second_email"]
    need((got and got.strip().lower()) == value, f"{when}: second_email of {who} is {got!r}, not {value!r}")


def h66_both(c, mark, who, second, kind, title):
    """One mail of this kind to each address of the member, the two the same."""
    need(c.wait(lambda: c.since(mark, who, kind) and c.since(mark, second, kind)),
         f"a mail of kind {kind} did not go to both addresses of {who}")
    c.quiet(1)
    one, two = c.since(mark, who, kind), c.since(mark, second, kind)
    need(len(one) == len(two) == 1, f"{who} got {len(one)} and {len(two)} mails of kind {kind}, not one at each address")
    need((one[0].get("subject"), one[0].get("body")) == (two[0].get("subject"), two[0].get("body")),
         f"the {kind} mails to the two addresses of {who} are not the same")
    need(title in f"{one[0].get('subject')} {one[0].get('body')}", f"the {kind} mail does not name the trip")


@check(67, "a", tags=("export",))
def t67a_setting_it(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    h66_has_second(c, ann, None, "at first")
    mark = c.mark()
    h66_set_second(c, ann, "ann.home@post.example")
    h66_done(c.call("PATCH", f"/members/{bo.id}", {"second_email": "bo.home@post.example"}, c.chair),
             "PATCH /members/{id} with second_email")
    h66_has_second(c, bo, "bo.home@post.example", "after PATCH /members/{id}")
    new = {"name": "Cy Lane", "email": "cy@members.example", "phone": "07700 911111", "second_email": "cy.home@post.example"}
    cy = Person(new["name"], new["email"], new["phone"],
                h66_done(c.call("POST", "/members", new, c.chair), "POST /members with second_email", 201).get("id"))
    h66_has_second(c, cy, "cy.home@post.example", "after POST /members")
    h66_done(c.call("PATCH", "/me", {"timezone": "Asia/Bishkek"}, ann), "PATCH /me without second_email")
    h66_has_second(c, ann, "ann.home@post.example", "after a PATCH /me that does not mention it")

    for bad in ("not an address", 5):
        h66_no(h66_second(c, ann, bad), 400, f"second_email {bad!r}")
    for taken, whose in ((" BO.KING@Members.example", "another member's first address"),
                         ("Bo.Home@POST.example ", "another member's second address"),
                         (" Ann.Lee@members.example ", "the member's own first address")):
        h66_no(h66_second(c, ann, taken), 409, whose)
        h66_no(c.call("PATCH", f"/members/{ann.id}", {"second_email": taken}, c.chair), 409, whose + ", by an organiser")
    h66_has_second(c, ann, "ann.home@post.example", "after refused changes")
    # nobody's first address can be another member's second one
    h66_no(c.call("POST", "/members", {"name": "Dee Moor", "email": " ANN.home@post.example", "phone": "07700 922222"},
                  c.chair), 409, "a new member with somebody's second address")
    h66_no(c.call("PATCH", f"/members/{bo.id}", {"email": "Ann.Home@post.example"}, c.chair), 409,
           "a first address changed to another member's second one")

    def again(d):
        h66_has_second(d, h66_same(ann), "ann.home@post.example", "after export and import")
        h66_has_second(d, d.chair, None, "after export and import")
    h66_again(c, export(c), again)
    h66_again(c, old_export(), lambda d: h66_has_second(d, d.chair, None, "in an export from before the change"))
    h66_set_second(c, ann, None)
    h66_set_second(c, bo, "ann.home@post.example")      # free again
    c.quiet(1)
    need(not c.since(mark, trip=True), "setting, changing or clearing a second address sent a mail")


@check(67, "b", tags=("wording",), config={"club_contact": "pia.penn@members.example"})
def t67b_every_mail_to_both(c):
    """Kinds from before and after ticket 38, a contact, and the club contact, which is only an address."""
    ann, bo, pia = c.members("Ann Lee", "Bo King", "Pia Penn")
    olive, quin = c.member("Olive Oak", organiser=True), c.member("Quin Quay", organiser=True)
    for who, second in ((ann, "ann.home@post.example"), (pia, "pia.home@post.example"), (olive, "olive.home@post.example")):
        h66_set_second(c, who, second)
    t = h66_trip(c, "Ridge walk")
    h66_contacts(c, t, olive)
    mark = c.mark()
    h66_book(c, t, ann, by=c.chair)
    h66_both(c, mark, ann, "ann.home@post.example", "booked", "Ridge walk")
    h66_book(c, t, bo)
    h66_done(c.call("POST", f"/trips/{t}/messages", {"text": "Bring gaiters.", "to": "going"}, c.chair),
             "POST /trips/{id}/messages", 201)
    h66_both(c, mark, ann, "ann.home@post.example", "message", "Ridge walk")
    need(len(c.since(mark, bo, "message")) == 1, "somebody with one address did not get one message")

    # as a trip's contact
    h66_lead(c, t, bo)
    h66_done(c.dropout(t, bo), "the leader dropping out")
    h66_both(c, mark, olive, "olive.home@post.example", "leader_gone", "Ridge walk")

    # no contact left: the club contact is an address, though it is that of a member who has two
    alone = h66_trip(c, "Lonely walk", START + days(3))
    h66_contacts(c, alone, quin)
    h66_book(c, alone, bo)
    h66_lead(c, alone, bo)
    h66_remove(c, quin)
    mark = c.mark()
    h66_done(c.dropout(alone, bo), "the leader dropping out")
    need(c.wait(lambda: c.since(mark, pia, "leader_gone")), "with no contact left, the club contact got no leader_gone")
    c.quiet(2)
    need(len(c.since(mark, kind="leader_gone")) == 1,
         f"a mail to the club contact went to {[m.get('to') for m in c.since(mark, kind='leader_gone')]}, not there once")


@check(67, "c")
def t67c_links_and_merges(c):
    home, new = "ann.home@post.example", "ann.new@post.example"
    ann, stay, double, stay2, double2, stay3, double3 = c.members(
        "Ann Lee", "Jo Hill", "Jo Work", "Kay Hill", "Kay Work", "Lou Hill", "Lou Work")
    h66_set_second(c, ann, home)
    c.set_now(T0 + hours(2))

    def ask(address, times=1):
        for _ in range(times):
            h66_done(c.call("POST", "/login/request", {"email": address}), "POST /login/request")

    def links():
        c.quiet(2)
        return len(c.since(mark, ann, "login")), len(c.since(mark, home, "login"))

    mark = c.mark()
    token = c.token_for(h66_same(ann, home))
    need(links() == (0, 1), "a login link asked for with the second address did not go there, and there only")
    j = h66_done(c.call("POST", "/login", {"token": token}), "logging in with a link sent to the second address")
    need(j.get("member_id") == ann.id, "a link sent to the second address logs in somebody else")
    ask(home.upper(), 3)
    ask(ann.email, 4)
    need(links() == (3, 3), f"after four requests for each address they had {links()} links in the hour, not 3 and 3")

    # changed or cleared: links sent there are dead, and the address can ask no more
    c.set_now(T0 + hours(4))
    token = c.token_for(h66_same(ann, home))
    h66_set_second(c, ann, new)
    refused(c.call("POST", "/login", {"token": token}))
    mark = c.mark()
    ask(home)
    need(links() == (0, 0), "an address that is no longer a member's second one still gets a login link")
    token = c.token_for(h66_same(ann, new))
    h66_set_second(c, ann, None)
    refused(c.call("POST", "/login", {"token": token}))

    # ticket 59: the one who stays takes the double's second address if they have none
    h66_set_second(c, double, "jo.home@post.example")
    h66_set_second(c, stay3, "lou.own@post.example")
    h66_set_second(c, double3, "lou.other@post.example")
    for gone, into, want in ((double, stay, "jo.home@post.example"), (double2, stay2, None),
                             (double3, stay3, "lou.own@post.example")):
        h66_done(c.call("POST", f"/members/{gone.id}/merge", {"into": into.id}, c.chair), "POST /members/{id}/merge")
        h66_has_second(c, into, want, "after a merge")


@check(67, "r")
def t67r_reminded_once(c):
    """Ticket 12: nobody is reminded twice for a trip, even if their time zone changes in between."""
    ann = c.member("Ann Lee")
    second = "ann.home@post.example"
    h66_set_second(c, ann, second)
    t = h66_trip(c)
    h66_book(c, t, ann)
    c.set_now(REMIND - minutes(2))
    c.quiet(2)
    need(not c.since((), kind="reminder"), "a reminder went out before its hour")
    c.set_now(REMIND + minutes(1))
    h66_both(c, (), ann, second, "reminder", "Ridge walk")
    h66_done(c.call("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, ann), "setting a time zone")
    for later in (REMIND + hours(6) + minutes(1), REMIND + hours(26)):
        c.set_now(later)
        c.quiet(2)
    need(len(c.since((), kind="reminder")) == 2, "after a change of time zone the member was reminded again")


@check(67, "s", tags=("wording", "export"))
def t67s_nobody_reads_it_and_it_can_be_forgotten(c):
    """Ticket 07: no mail's body has another member's address. Ticket 60: a former member's addresses, now
    and before, are nowhere in the export once they are forgotten."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    h66_set_second(c, ann, "ann.home@post.example")
    t = h66_trip(c, "Lifts from ann.home@post.example")
    mark = c.mark()
    h66_book(c, t, bo, by=c.chair)
    need(c.wait(lambda: c.since(mark, bo, "booked")), "somebody an organiser signed up was not mailed")
    h66_done(c.call("POST", f"/trips/{t}/messages", {"text": "Write to Ann.Home@post.example about lifts."}, c.chair),
             "POST /trips/{id}/messages", 201)
    need(c.wait(lambda: c.since(mark, bo, "message")), "the message did not come")
    need("about lifts" in c.since(mark, bo, "message")[0].get("body", ""), "the message does not have its text")
    for m in c.since(mark, bo):
        need("ann.home@post.example" not in str(m.get("body")).lower(),
             f"the body of a mail of kind {m.get('kind')} has another member's second address")

    addresses = ("cy.before@post.example", "cy.home@post.example", cy.email)
    for second in addresses[:2]:
        h66_set_second(c, cy, second)
    other = h66_trip(c, "Stroll", START + days(3))
    h66_book(c, other, cy, by=c.chair)
    h66_both(c, mark, cy, addresses[1], "booked", "Stroll")
    h66_remove(c, cy)
    h66_done(c.call("POST", f"/members/{cy.id}/forget", {}, c.chair), "POST /members/{id}/forget")
    text = json.dumps(export(c)).lower()
    for a in addresses:
        need(a not in text, f"the export still has {a} after its owner was forgotten")


# ------------------------------------------------------------------- 68 somebody must hear
H66_ALERT = START - days(5)       # in the last days of the usual trip and not in its last 24 hours


def h66_only(c, mark, kind, address, sent_on, when):
    """Exactly one mail of the kind, to this address, with or without the further line."""
    need(c.wait(lambda: c.since(mark, address, kind)), f"{when}: no mail of kind {kind} went to {address}")
    c.quiet(2)
    to = [str(m.get("to")).lower() for m in c.since(mark, kind=kind)]
    need(to == [address], f"{when}: mails of kind {kind} went to {to}, not one to {address}")
    m = c.since(mark, address, kind)[0]
    need((H66_SENT_ON in h66_lines(m)) is sent_on, f"{when}: the {kind} mail {'lacks' if sent_on else 'has'} the line "
         f"{H66_SENT_ON!r}")


def h66_dropped(c, t, who, by=None):
    """A mark, then `who` leaves the trip: by themselves, or an organiser does it."""
    mark = c.mark()
    h66_done(c.dropout(t, by, member_id=who.id) if by else c.dropout(t, who), f"{who} leaving the trip")
    return mark


@check(68, "a", tags=("wording",), config={"dropout_alert_days": 7, "club_contact": H66_DESK})
def t68a_the_only_contact_did_it(c):
    ann, bo, cy, dee, eve = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North")
    olive, quin = c.member("Olive Oak", organiser=True), c.member("Quin Quay", organiser=True)
    t = h66_trip(c)
    c.fill(t, ann, bo, cy, dee, eve)
    h66_contacts(c, t, c.chair)
    c.set_now(H66_ALERT)
    h66_only(c, h66_dropped(c, t, ann, c.chair), "dropout_alert", H66_DESK, True, "the only contact dropped somebody out")
    h66_only(c, h66_dropped(c, t, bo), "dropout_alert", CHAIR, False, "a member dropped out by themselves")
    h66_contacts(c, t, c.chair, olive)
    h66_only(c, h66_dropped(c, t, cy, c.chair), "dropout_alert", olive.email, False, "one of two contacts did it")
    h66_remove(c, olive)         # the other contact has left the club
    h66_only(c, h66_dropped(c, t, dee, c.chair), "dropout_alert", H66_DESK, True, "the other contact has left the club")
    h66_contacts(c, t, quin)
    h66_remove(c, quin)
    h66_only(c, h66_dropped(c, t, eve), "dropout_alert", H66_DESK, False, "the trip has no contact left")


@check(68, "b", tags=("wording",), config={"dropout_alert_days": 7})
def t68b_where_it_goes(c):
    """No club contact: the first organiser. An address of the caller's own: nobody."""
    ann, bo, cy, dee, eve = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North")
    olive = c.member("Olive Oak", organiser=True)
    t = h66_trip(c)
    c.fill(t, ann, bo, cy, dee, eve)
    h66_contacts(c, t, olive)
    c.set_now(H66_ALERT)

    def nobody(mark, when):
        c.quiet()
        need(not c.since(mark, kind="dropout_alert"), f"{when}: a dropout_alert was sent, though it is the caller's own address")
    h66_only(c, h66_dropped(c, t, ann, olive), "dropout_alert", CHAIR, True, "no club_contact set, the only contact did it")
    h66_contacts(c, t, c.chair)
    nobody(h66_dropped(c, t, bo, c.chair), "the first organiser did it and there is no club_contact")
    h66_contacts(c, t, olive)
    h66_config(c, dropout_alert_days=7, club_contact=olive.email)
    nobody(h66_dropped(c, t, cy, olive), "club_contact is the caller's address")
    h66_set_second(c, olive, H66_DESK)      # ticket 67: a member may have two addresses
    h66_config(c, dropout_alert_days=7, club_contact=H66_DESK)
    nobody(h66_dropped(c, t, dee, olive), "club_contact is the caller's second address")
    h66_set_second(c, olive, None)
    h66_only(c, h66_dropped(c, t, eve, olive), "dropout_alert", H66_DESK, True, "the address is no longer the caller's")


@check(68, "c", tags=("wording",), config={"club_contact": H66_DESK})
def t68c_the_other_kinds_and_once(c):
    ann = c.member("Ann Lee")
    olive = c.member("Olive Oak", organiser=True)
    later = START + days(10)
    names = ("deposit_late_contacts", "too_few", "over_budget")
    owed, short, dear = (h66_trip(c, title, later + days(n)) for n, title in enumerate(("Hut", "Coach", "Boat")))
    stars = h66_trip(c, "Starry walk")
    for t in (owed, short, dear):
        h66_contacts(c, t, c.chair)
        h66_book(c, t, ann)
    h66_contacts(c, stars, c.chair)
    h66_book(c, stars, c.chair)

    mark = c.mark()
    h66_patch(c, owed, deposit="20.00", deposit_by="2027-01-09")
    h66_only(c, mark, names[0], H66_DESK, True, "the only contact set a deposit_by already over")
    h66_patch(c, short, needs_at_least=5, decide_by="2027-01-09")
    h66_only(c, mark, names[1], H66_DESK, True, "the only contact set a decide_by already over")
    h66_patch(c, dear, budget="10.00")
    h66_done(c.call("POST", f"/trips/{dear}/costs", {"description": "Boat", "amount": "20.00", "paid_by": ann.id}, c.chair),
             "recording a cost", 201)
    h66_only(c, mark, names[2], H66_DESK, True, "the only contact put in a cost over the budget")

    # it counts as sent
    for t in (owed, short, dear):
        h66_contacts(c, t, c.chair, olive)
    c.set_now(START + hours(2))
    c.quiet()
    for kind in names:
        need(len(c.since(mark, kind=kind)) == 1, f"{kind} was told again when the trip got another contact")

    h66_done(c.call("PUT", f"/trips/{stars}/feedback", {"stars": 1, "comment": "Fog all day"}, c.chair), "giving stars")
    h66_only(c, mark, "low_stars", H66_DESK, False, "the only contact gave a low mark")


@check(68, "r", until=87, config={"club_contact": H66_DESK})
def t68r_mail_for_members(c):
    """Ticket 38: nobody is mailed about their own doing, and mail meant for members is not sent on."""
    ann = c.member("Ann Lee")
    t = h66_trip(c, duties=[{"name": "washing up", "people": 2}])
    h66_contacts(c, t, c.chair)
    c.fill(t, ann, c.chair)
    mark = c.mark()
    h66_done(c.call("POST", f"/trips/{t}/messages", {"text": "Bring gaiters.", "to": "going"}, c.chair),
             "POST /trips/{id}/messages", 201)
    h66_do(c, t, "duties", {"name": "washing up"})
    h66_do(c, t, "duties", {"name": "washing up", "member_id": ann.id})
    for kind in ("message", "duty"):
        need(c.wait(lambda: c.since(mark, ann, kind)), f"the other member got no mail of kind {kind}")
    c.quiet(2)
    for kind in ("message", "duty"):
        to = [str(m.get("to")).lower() for m in c.since(mark, kind=kind)]
        need(to == [ann.email], f"mails of kind {kind} went to {to}, not only to the other member")


@check(68, "s", config={"club_contact": H66_DESK})
def t68s_kinds_from_before(c):
    """Kinds from before ticket 38 still go to the contact who caused them, and to nobody in their place."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h66_trip(c)
    h66_contacts(c, t, c.chair)
    c.fill(t, ann, bo)
    meal = h66_done(c.call("POST", f"/trips/{t}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), "adding a meal", 201)["id"]
    h66_done(c.call("POST", f"/trips/{t}/meals/{meal}/volunteer", {"role": "cook"}, ann), "volunteering to cook")
    h66_lead(c, t, ann)
    mark = h66_dropped(c, t, ann, c.chair)
    for kind in ("meal_cook_gone", "leader_gone"):
        need(c.wait(lambda: c.since(mark, c.chair, kind)), f"the only contact, who did it, got no {kind}")
    c.quiet(2)
    for kind in ("meal_cook_gone", "leader_gone"):
        to = [str(m.get("to")).lower() for m in c.since(mark, kind=kind)]
        need(to == [CHAIR], f"{kind} went to {to}, not only to the trip's contact")


# --------------------------------------------------------------------- 69 stop sign-ups by hand
H66_REASON = "The hut wants the names today"


def h66_close(c, t, who=None, **body):
    return c.call("POST", f"/trips/{t}/signups/close", body, who or c.chair)


def h66_open(c, t, who=None):
    return c.call("POST", f"/trips/{t}/signups/open", {}, who or c.chair)


def h66_shut(c, t, reason=H66_REASON):
    h66_done(h66_close(c, t, reason=reason), "POST /trips/{id}/signups/close")


def h66_closed(c, t, closed, reason, when, who=None):
    for where, row in h66_seen(c, t, who):
        need("signups_closed" in row and "closed_reason" in row, f"{where} has no signups_closed and closed_reason")
        got = row["signups_closed"], row["closed_reason"]
        need(got == (closed, reason), f"{when}: {where} has signups_closed and closed_reason {got}, not {(closed, reason)}")


@check(69, "a")
def t69a_closing_and_opening(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h66_trip(c)
    c.fill(t, ann, bo)
    h66_lead(c, t, ann)
    h66_closed(c, t, False, None, "at first", bo)
    before, mark = h66_log(c), c.mark()
    h66_done(h66_close(c, t, reason="  " + H66_REASON + " "), "closing")
    h66_closed(c, t, True, H66_REASON, "closed with a reason", bo)
    h66_done(h66_close(c, t), "closing a closed trip")
    h66_closed(c, t, True, H66_REASON, "closed again without a reason")
    # tickets 31 and 65: one entry about the trip for a call that changes something, none for one that does not
    new = h66_new_log(c, before)
    need(len(new) == 1 and str(new[0].get("by")).lower() == CHAIR and new[0].get("member", 0) is None
         and new[0].get("trip_id") == t, f"closing, and closing again, added {new} to GET /log, not one entry about the trip")
    h66_done(h66_close(c, t, ann, reason="x" * 200), "the leader giving another reason")
    h66_closed(c, t, True, "x" * 200, "with another reason")
    for bad in ("x" * 201, "   ", "two\nlines", 5):
        h66_no(h66_close(c, t, reason=bad), 400, f"a reason of {str(bad)[:12]!r}")
    h66_closed(c, t, True, "x" * 200, "after refused reasons")
    h66_no(h66_close(c, t, bo), 403, "closing by another member")
    h66_no(h66_open(c, t, bo), 403, "opening by another member")

    h66_done(h66_open(c, t, ann), "the leader opening")
    h66_closed(c, t, False, None, "opened")
    before = h66_log(c)
    h66_done(h66_open(c, t), "opening an open trip")
    need(not h66_new_log(c, before), "opening an open trip added an entry to GET /log")
    h66_done(h66_close(c, t, reason=None), "closing with reason null")
    h66_closed(c, t, True, None, "closed without a reason")
    h66_done(h66_open(c, t), "opening")

    off, early = h66_trip(c, "Rained off", START + days(3)), h66_trip(c, "Early walk", T0 + hours(30))
    h66_do(c, off, "cancel")
    c.quiet(2)
    need(not c.since(mark, trip=True), "closing or opening sent a mail")
    c.set_now(T0 + hours(31))
    for call, what in ((h66_close, "closing"), (h66_open, "opening")):
        h66_no(call(c, off), 409, f"{what} a cancelled trip")
        h66_no(call(c, early), 409, f"{what} a trip that has started")
        h66_no(call(c, 99999), 404, f"{what} a trip that does not exist")


@check(69, "b", tags=("wording",))
def t69b_nobody_new(c):
    ann, bo, cy, dee, eve, fay = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North", "Fay Orr")
    t = h66_trip(c, places=5, places_kept=1)
    full = h66_trip(c, "Stroll", START + days(3), places=1)
    other = h66_trip(c, "Hut weekend", START + days(6))
    c.fill(t, ann)
    c.fill(full, ann)
    h66_book(c, full, bo, "waiting")
    h66_book(c, full, cy, "waiting")
    h66_book(c, other, cy, guest_name="Tom Gale")
    c.fill(other, dee)
    h66_shut(c, t)
    h66_shut(c, full)
    before = [h66_booked(c, x) for x in (t, full, other)]

    for trip, reply, what in (
            (t, c.signup(t, eve), "a member's sign-up with places free"),
            (full, c.signup(full, eve), "a member's sign-up that would wait"),
            (t, c.signup(t, c.chair), "an organiser's own sign-up"),
            (t, c.signup(t, c.chair, member_id=eve.id), "a sign-up an organiser makes for somebody else"),
            (t, c.call("POST", f"/trips/{other}/transfer", {"to": t}, cy), "changing over from another trip"),
            (t, c.call("POST", f"/trips/{other}/transfer", {"to": t, "member_id": cy.id}, c.chair),
             "an organiser's transfer from another trip")):
        need(H66_REASON in h66_no(reply, 409, f"while closed, {what}"), f"{what}: the message does not have the reason in it")
    rows = h66_results(h66_group(c, t, [ann, eve]), (ann, "going"), (eve, "refused"))      # ticket 66
    need(H66_REASON in rows[1]["message"], "the message for one of a group does not have the reason in it")
    h66_no(c.signup(t, ann, guest_name="Sue Gale"), 409, "adding a guest while closed")
    h66_no(c.signup(full, bo, guest_name="Sue Gale"), 409, "adding a guest to a booking that waits, while closed")
    need([h66_booked(c, x) for x in (t, full, other)] == before, "a call refused while closed changed a booking")
    # ticket 61: free=1 leaves out a trip that would refuse the caller for any reason
    need([x.get("id") for x in h66_rows(c, eve, "?free=1")] == [other], "GET /trips?free=1 lists a trip that is closed")

    # the one way in; and those waiting are still passed a place
    h66_book(c, t, fay, by=c.chair, use_kept=True)
    h66_done(c.dropout(full, ann), "a drop-out while closed")
    need(c.wait(lambda: c.going(full) == [bo.id]) and c.waiting(full) == [cy.id],
         "a place that came free while closed was not passed to the first waiting")
    h66_done(h66_open(c, t), "opening")
    h66_book(c, t, eve)


@check(69, "c", tags=("wording", "export"), config={"signup_closes_hours": 48})
def t69c_apart_from_the_other_ways(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h66_trip(c, opens_on="2027-01-12")
    h66_book(c, t, cy, by=c.chair)

    def moments():
        return [(v.get("signup_opens_at"), v.get("signup_closes_at")) for _, v in h66_seen(c, t, ann)]
    times = moments()
    need(all(a and b for a, b in times), "the trip has no signup_opens_at and signup_closes_at")
    h66_shut(c, t)
    need(moments() == times, "closing by hand changed signup_opens_at or signup_closes_at")
    h66_done(h66_open(c, t), "opening")
    need(moments() == times, "opening by hand changed signup_opens_at or signup_closes_at")
    h66_no(c.signup(t, ann), 409, "a sign-up before the day booking opens, after opening by hand")
    c.set_now(at(2027, 1, 13, 12))
    h66_shut(c, t)
    h66_no(c.signup(t, ann), 409, "a sign-up while closed by hand, after the day booking opened")

    # cancelled and restored, copied, exported
    h66_do(c, t, "cancel")
    h66_do(c, t, "restore")
    h66_closed(c, t, True, H66_REASON, "after cancel and restore")
    copy = h66_copy(c, t, START + days(28))["id"]
    h66_closed(c, copy, False, None, "a copy of a closed trip")

    def again(d):
        h66_closed(d, t, True, H66_REASON, "after export and import")
        need(H66_REASON in h66_no(d.signup(t, h66_same(ann)), 409, "after export and import, a sign-up while closed"),
             "after export and import the refusal does not have the reason in it")
    h66_again(c, export(c), again)

    def old(d):
        rows = h66_rows(d, query="?past=1")
        need(rows and all((r.get("signups_closed"), r.get("closed_reason", 0)) == (False, None) for r in rows),
             "a trip from an export made before the change is closed by hand")
    h66_again(c, old_export(), old)

    h66_done(h66_open(c, t), "opening")
    h66_book(c, t, ann)
    c.set_now(START - hours(47))
    h66_done(h66_open(c, t), "opening a trip that is not closed by hand")
    h66_no(c.signup(t, bo), 409, "a sign-up 47 hours before the start with signup_closes_hours 48")


@check(69, "r")
def t69r_changing_a_booking(c):
    """Tickets 37 and 18: `bed`, and what a guest eats, can be changed by signing up again, also after
    sign-ups have closed."""
    ann, bo, dee = c.members("Ann Lee", "Bo King", "Dee Moor")
    t = h66_trip(c)
    h66_rooms(c, t, ("Attic", 1))
    c.fill(t, ann, bo)
    h66_book(c, t, dee, guest_name="Tom Gale")
    need(h66_room_of(c, t, ann) == "Attic", "the first to sign up does not have the only bed")
    h66_shut(c, t)
    h66_book(c, t, ann, bed=False)
    need(h66_entry(c, t, ann).get("bed") is False, "while closed, a member who is going could not say they need no bed")
    need(c.wait(lambda: h66_room_of(c, t, bo) == "Attic"), "the bed given up did not go to somebody without one")
    h66_book(c, t, dee, guest_name="Tom Gale", guest_diet="vegan")
    e = h66_entry(c, t, dee)
    need((e.get("guest_name"), e.get("guest_diet")) == ("Tom Gale", "vegan"), "while closed, the guest's diet was not changed")


@check(69, "s")
def t69s_accepting_and_dropping_out(c):
    """Tickets 04 and 16: dropping out, and accepting an offered place, still work when sign-ups have closed."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h66_trip(c, places=2)
    c.fill(t, ann, bo)
    h66_book(c, t, cy, "waiting")
    h66_shut(c, t)
    c.set_now(START - hours(20))
    mark = c.mark()
    h66_done(c.dropout(t, ann), "a drop-out while closed")
    need(c.wait(lambda: c.since(mark, cy, "offer")), "in the last hours the free place was not offered to the one waiting")
    j = h66_done(c.accept(t, cy), "accepting an offered place while closed")
    need(j.get("status") == "going" and c.going(t) == [bo.id, cy.id], "the one who accepted is not going")
    h66_done(c.dropout(t, bo), "another drop-out while closed")
    need(c.going(t) == [cy.id], "somebody who dropped out while closed is still going")


# ----------------------------------------------------------------- 70 the dates come along
def h66_copy(c, t, starts, also=(), **more):
    """A copy with everything that can come along: from ticket 83 on that has to be asked for with the word
    "arrangements", which is refused with 400 before. Returns the reply."""
    body = {"starts_at": iso(starts), **more}
    reply = c.call("POST", f"/trips/{t}/copy", {**body, "with": [*also, "arrangements"]}, c.chair)
    if reply[0] == 400:
        reply = c.call("POST", f"/trips/{t}/copy", {**body, "with": [*also]} if also else body, c.chair)
    j = h66_done(reply, "copying a trip", 201)
    need("id" in j, "a copy has no id")
    return j


def h66_copied(c, t, starts, want, when, **more):
    """A copy whose reply and whose own details have these dates. Returns its id."""
    j = h66_copy(c, t, starts, **more)
    need(isinstance(j.get("dates"), dict), f"{when}: the reply of a copy has no `dates`")
    need(j["dates"] == want, f"{when}: the reply has the dates {j['dates']}, not {want}")
    h66_dates(c, j["id"], when, **want)
    return j["id"]


def h66_dates(c, t, when, **want):
    v = c.view(t)
    got = {k: v.get(k, "missing") for k in H66_DATES}
    full = {k: want.get(k) for k in H66_DATES}
    need(got == full, f"{when}: the trip has {got}, not {full}")


@check(70, "a")
def t70a_moved_by_as_many_days(c):
    may = at(2027, 5, 1, 9)
    t = h66_trip(c, "Hut weekend", may, deposit_by="2027-04-10")
    h66_copied(c, t, at(2028, 4, 29, 9), {"deposit_by": "2028-04-08"}, "the example of the ticket")
    given = {"opens_on": "2027-02-27", "answers_by": "2027-04-20", "deposit_by": "2027-04-10", "decide_by": "2027-04-24"}
    h66_patch(c, t, **given)

    def moved(n):
        return {k: (date.fromisoformat(d) + timedelta(days=n)).isoformat() for k, d in given.items()}
    h66_copied(c, t, may + days(364), moved(364), "all four dates, 364 days later")
    h66_copied(c, t, may - days(14), moved(-14), "all four dates, 14 days earlier")
    h66_copied(c, t, may + hours(5), moved(0), "all four dates, later on the same day", dates=True)
    h66_dates(c, t, "the trip that was copied", **given)
    # the days are those of the club's zone: 00:30 on 2 May in London to 23:30 on 8 May is six days
    late = h66_trip(c, "Night walk", at(2027, 5, 1, 23, 30), decide_by="2027-04-20")
    h66_copied(c, late, at(2027, 5, 8, 22, 30), {"decide_by": "2027-04-26"}, "from 2 May to 8 May in the club's zone")
    h66_copied(c, h66_trip(c, "Plain walk"), START + days(7), {}, "a trip with none of the dates")


@check(70, "b", now=at(2027, 6, 1, 23, 30))
def t70b_a_date_already_over(c):
    """In London it is 2 June, half past midnight: 1 June is over, 2 June is today."""
    ann = c.member("Ann Lee")
    t = h66_trip(c, "Coach trip", at(2027, 9, 1, 9), deposit="20.00", needs_at_least=5, cancel_if_short=True,
                 decide_by="2027-08-10", deposit_by="2027-08-11", answers_by="2027-08-20", opens_on="2027-08-05")
    mark = c.mark()
    copy = h66_copied(c, t, at(2027, 6, 23, 9), {"decide_by": None, "deposit_by": "2027-06-02", "answers_by": "2027-06-11",
                                                 "opens_on": None}, "70 days earlier, with two of the dates over")
    h66_book(c, copy, ann)      # no day on which booking opens
    c.quiet()
    need(c.view(copy).get("cancelled") is False, "the copy was cancelled the moment it was made")
    need(not c.since(mark, trip=True), f"mails of kind {[m.get('kind') for m in c.since(mark, trip=True)]} went out about a new copy")
    # the date that was taken over counts: today is the last day
    c.set_now(at(2027, 6, 2, 23, 1))
    need(c.wait(lambda: c.since(mark, ann, "deposit_late")), "the deposit_by of the copy is over and nobody was mailed")
    # with both dates over
    h66_copied(c, t, at(2027, 6, 23, 9), {"decide_by": None, "deposit_by": None, "answers_by": "2027-06-11",
                                          "opens_on": None}, "the same copy a day later")


@check(70, "c")
def t70c_without_the_dates(c):
    ann = c.member("Ann Lee")
    t = h66_trip(c, "Hut weekend", START, opens_on="2027-01-05", deposit_by="2027-01-15", grade="hard")
    def count():
        return len(h66_rows(c, query="?past=1"))
    before = count()
    for bad in ("no", 1, []):
        h66_no(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(28)), "dates": bad}, c.chair), 400,
               f"a copy with dates {bad!r}")
    need(count() == before, "a refused copy made a trip")
    j = h66_copy(c, t, START + days(28), dates=False)
    h66_dates(c, j["id"], "a copy with dates false")
    need(isinstance(j.get("dates"), dict) and not any(j["dates"].values()),
         f"the reply of a copy with dates false has the dates {j.get('dates')!r}")
    need(c.view(j["id"]).get("grade") == "hard", "a copy with dates false lost the grade as well")

    # ticket 62: on the copy booking opens on the day that came along
    copy = h66_copied(c, t, START + days(28), {"opens_on": "2027-02-02", "deposit_by": "2027-02-12"}, "without `dates`")
    h66_no(c.signup(copy, ann), 409, "a sign-up on the copy before its opens_on")
    c.set_now(at(2027, 2, 2, 0, 1))
    h66_book(c, copy, ann)


@check(70, "r")
def t70r_meals_have_no_date(c):
    """Ticket 23: with "meals", the new trip has the same meals with no date, cook or shopper."""
    ann = c.member("Ann Lee")
    t = h66_trip(c, "Hut weekend", deposit_by="2027-01-15")
    c.fill(t, ann)
    for name, day in (("Stew", "2027-01-20"), ("Porridge", "2027-01-21")):
        meal = h66_done(c.call("POST", f"/trips/{t}/meals", {"name": name, "kind": "dinner", "date": day, "ingredients": [
            {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), "adding a meal", 201)["id"]
        h66_done(c.call("POST", f"/trips/{t}/meals/{meal}/volunteer", {"role": "cook"}, ann), "volunteering to cook")
    j = h66_copy(c, t, START + days(28), also=("meals",))
    need(isinstance(j.get("dates"), dict), "the reply of a copy has no `dates`")
    rows = h66_done(c.call("GET", f"/trips/{j['id']}/meals", None, c.chair), "GET /trips/{id}/meals").get("meals") or []
    need(sorted(m.get("name") for m in rows) == ["Porridge", "Stew"], "the copy does not have the same meals")
    for m in rows:
        need((m.get("date", 0), m.get("cook", 0), m.get("shopper", 0)) == (None, None, None),
             f"a meal of the copy has date, cook and shopper {(m.get('date'), m.get('cook'), m.get('shopper'))}")


@check(70, "s")
def t70s_no_leader_and_a_fresh_start(c):
    """Ticket 33: a detail that names a member, and what people did, never come along. Ticket 43: who has
    been written about for one trip has not been for its copy."""
    ann = c.member("Ann Lee")
    t = h66_trip(c, "Hut weekend", deposit="20.00", deposit_by="2027-01-11")
    c.fill(t, ann)
    h66_lead(c, t, ann)
    c.set_now(at(2027, 1, 12, 9))
    need(c.wait(lambda: c.since((), ann, "deposit_late")), "nobody was mailed when the first trip's deposit_by was over")
    copy = h66_copied(c, t, START + days(28), {"deposit_by": "2027-02-08"}, "28 days later")
    v = c.view(copy)
    need(v.get("leader_id", 0) is None and v.get("leader_name", 0) is None, "the copy has a leader")
    need(c.going(copy) == [] and v.get("deposit_pence") == 2000, "the copy has somebody booked, or no deposit")
    c.fill(copy, ann)
    mark = c.mark()
    c.set_now(at(2027, 2, 8, 23, 59))
    c.quiet(2)
    need(not c.since(mark, ann, "deposit_late"), "a deposit_late mail went out before the copy's day was over")
    c.set_now(at(2027, 2, 9, 0, 1))
    need(c.wait(lambda: c.since(mark, ann, "deposit_late")), "on the copy, somebody short was not mailed when its day was over")
    need(c.wait(lambda: c.since(mark, c.chair, "deposit_late_contacts")), "the copy's contact did not hear")
    c.quiet(2)
    need(len(c.since(mark, ann, "deposit_late")) == 1, "somebody short was mailed more than once about the copy")
