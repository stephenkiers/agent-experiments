"""Checks for tickets 31 to 35: a trip's leader, known_as, grade and distance, emergency contacts, and a
cost shared equally by some. Only ticket 32 is a long-range ticket here; its retention checks are T32r, T32s."""
import json
import re

from lib import *  # noqa: F401,F403


# ----------------------------------------------------------------------------------- helpers
def h31_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h31_id(c, who):
    if who.id is None:
        c.login(who)
    return who.id


def h31_name_leader(c, trip, who, by=None):
    """PUT /trips/{id}/leader; `who` is a Person or None."""
    return c.call("PUT", f"/trips/{trip}/leader", {"member_id": who.id if who else None}, by or c.chair)


def h31_leader(c, trip, who=None):
    v = c.view(trip, who)
    need("leader_id" in v and "leader_name" in v, "GET /trips/{id} has no leader_id and leader_name")
    return v["leader_id"], v["leader_name"]


def h31_listed(c, trip, who=None, query=""):
    j = ok(c.call("GET", "/trips" + query, None, who or c.chair), 200)
    rows = [t for t in j.get("trips") or [] if isinstance(t, dict) and t.get("id") == trip]
    need(len(rows) == 1, f"GET /trips{query} does not list trip {trip} once")
    return rows[0]


def h31_log(c):
    """The entries of GET /log, whatever the list is called."""
    j = ok(c.call("GET", "/log", None, c.chair), 200)
    for v in j.values():
        if isinstance(v, list) and all(isinstance(e, dict) for e in v):
            return v
    raise Fail("GET /log has no list of entries")


def h31_new_entries(before, after):
    """What is in `after` and not in `before`, wherever in the list it stands."""
    left = [json.dumps(e, sort_keys=True) for e in before]
    new = []
    for e in after:
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            new.append(e)
    return new


def h31_one_entry(c, before, member, trip, what):
    new = h31_new_entries(before, h31_log(c))
    need(len(new) == 1, f"{what} added {len(new)} entries to GET /log, not one")
    e = new[0]
    need(str(e.get("by")).lower() == CHAIR and e.get("member") == member and e.get("trip_id") == trip,
         f"the log entry for {what} has by {e.get('by')!r}, member {e.get('member')!r} and trip_id "
         f"{e.get('trip_id')!r}, not the organiser, {member!r} and {trip!r}")
    need(e.get("at") and isinstance(e.get("action"), str) and e["action"].strip(),
         f"the log entry for {what} has no at or no action")


def h31_contacts(c, trip, *people):
    ok(c.call("PATCH", f"/trips/{trip}", {"contacts": [h31_id(c, p) for p in people]}, c.chair), 200)


def h31_rooms(c, trip, *pairs):
    ok(c.call("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": n, "beds": b} for n, b in pairs]}, c.chair), 200)


def h31_wait_list(c, trip, who):
    s, j = c.signup(trip, who)
    need(s == 200 and isinstance(j, dict) and j.get("status") == "waiting",
         f"a sign-up on a full trip was not put on the waiting list ({s})")


def h31_with_guest(c, trip, who, guest):
    s, j = c.signup(trip, who, guest_name=guest)
    need(s == 200 and isinstance(j, dict) and j.get("status") == "going",
         f"a sign-up with a guest did not get a place ({s})")


def h31_sheet(c, trip, who):
    s, j = c.call("GET", f"/trips/{trip}/sheet", None, who)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("text"), str),
         f"GET /trips/{{id}}/sheet for {who} answered {s}, not 200 with a text")
    return j["text"]


def h31_line(text, name):
    found = [x.rstrip() for x in text.splitlines() if name in x]
    need(found, f"the trip sheet has no line with {name!r}")
    return found[0]


def h31_again(c, doc, fn):
    """fn(club) on a club started from the export `doc`."""
    d = reloaded(c, doc)
    try:
        return fn(d)
    finally:
        d.close()


def h31_same(p):
    """The same person, not logged in yet, for a club started from an export."""
    return Person(p.name, p.email, p.phone, p.id)


def h31_me(c, who):
    return ok(c.call("GET", "/me", None, who), 200)


def h31_meal(c, trip, name="Stew"):
    j = ok(c.call("POST", f"/trips/{trip}/meals", {"name": name, "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), 201)
    need("id" in j, "adding a meal gave no id")
    return j["id"]


def h31_cook_name(c, trip, meal, who):
    j = ok(c.call("GET", f"/trips/{trip}/meals", None, who), 200)
    rows = [m for m in j.get("meals") or [] if isinstance(m, dict) and m.get("id") == meal]
    need(rows, "the meal is not in GET /trips/{id}/meals")
    return rows[0].get("cook_name")


def h31_going_name(c, trip, who):
    rows = [e for e in c.view(trip).get("going") or [] if e.get("member_id") == who.id]
    need(rows, f"{who} is not in `going`")
    return rows[0].get("name")


def h31_known(c, who, value):
    """The member sets their own known_as; ticket 32's first step."""
    s, j = c.call("PATCH", "/me", {"known_as": value}, who)
    need(s == 200, f"PATCH /me with only known_as answered {s}, not 200")
    return j if isinstance(j, dict) else {}


def h31_new_trip(c, title, starts=START, places=6, **details):
    j = ok(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **details),
                  c.chair), 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def h31_walk(row, where):
    need("grade" in row and "distance_km" in row, f"{where} has no grade and distance_km")
    return row["grade"], row["distance_km"]


def h31_contact(value):
    return (value.get("name"), value.get("phone")) if isinstance(value, dict) else value


def h31_costs(c, trip, who=None):
    j = ok(c.call("GET", f"/trips/{trip}/costs", None, who or c.chair), 200)
    need(isinstance(j.get("costs"), list), "GET /trips/{id}/costs has no list of costs")
    return j["costs"]


def h31_cost(c, trip, cost_id):
    rows = [x for x in h31_costs(c, trip) if x.get("id") == cost_id]
    need(len(rows) == 1, f"cost {cost_id} is not in GET /trips/{{id}}/costs")
    need("shared_by" in rows[0], "a cost in GET /trips/{id}/costs has no shared_by")
    return rows[0]


def h31_ids(*people):
    return [p.id for p in people]


def h31_add_cost(c, trip, amount, paid_by, **extra):
    return c.call("POST", f"/trips/{trip}/costs",
                  dict({"description": "Cable car", "amount": amount, "paid_by": paid_by.id}, **extra), c.chair)


def h31_shared_cost(c, trip, amount, paid_by, *people):
    j = ok(h31_add_cost(c, trip, amount, paid_by, shared_by=h31_ids(*people)), 201)
    got = h31_cost(c, trip, j.get("id")).get("shared_by")
    need(got == h31_ids(*people), f"the cost's shared_by is {got!r}, not {h31_ids(*people)} as given")
    return j["id"]


def h31_owes(c, trip, who=None):
    j = ok(c.call("GET", f"/trips/{trip}/settlement", None, who or c.chair), 200)
    return {s.get("member_id"): s.get("owes_pence") for s in j.get("shares") or [] if isinstance(s, dict)}


def h31_need_owes(c, trip, want, when):
    """want: [(person, pence)]; nobody else may owe anything."""
    got = {k: v for k, v in h31_owes(c, trip).items() if v}
    need(got == {p.id: n for p, n in want if n},
         f"{when}: the settlement has {got} (member: owes_pence), not {({p.id: n for p, n in want if n})}")


# ---------------------------------------------------------------------- 31 a leader for each trip
@check(31, "a", tags=("wording",))
def t31a_named_shown_told_and_logged(c):
    mary, bo = c.members("Mary Oakes", "Bo King")
    olive = c.member("Olive Oak", organiser=True)
    t = c.trip(places=5, title="Ridge walk")
    c.fill(t, mary, bo, olive)
    need(h31_leader(c, t) == (None, None), "a trip nobody leads does not have null leader_id and leader_name")

    before, mark = h31_log(c), c.mark()
    ok(h31_name_leader(c, t, mary), 200)
    h31_one_entry(c, before, mary.email, t, "naming a leader")
    # ticket 06: short for members, full for organisers; ticket 31: and for the leader's own name
    for who, name in ((c.chair, "Mary Oakes"), (bo, "Mary O."), (mary, "Mary Oakes")):
        need(h31_leader(c, t, who) == (mary.id, name),
             f"GET /trips/{{id}} shows {who} the leader {h31_leader(c, t, who)}, not {(mary.id, name)}")
        row = h31_listed(c, t, who)
        need((row.get("leader_id"), row.get("leader_name")) == (mary.id, name),
             f"GET /trips shows {who} the leader {row.get('leader_name')!r}, not {name!r}")
    need(c.wait(lambda: c.since(mark, mary, "leader_named")), "the new leader got no leader_named mail")
    need("Ridge walk" in h31_text(c.since(mark, mary, "leader_named")[0]), "leader_named does not name the trip")

    # the same leader again: nothing happens
    before = h31_log(c)
    ok(h31_name_leader(c, t, mary), 200)
    need(not h31_new_entries(before, h31_log(c)), "naming the present leader again added a log entry")

    # another leader: only the new one is told
    ok(h31_name_leader(c, t, bo), 200)
    need(c.wait(lambda: c.since(mark, bo, "leader_named")), "a second leader got no leader_named mail")
    c.quiet(2)
    need(len(c.since(mark, mary)) == 1, "the first leader was mailed again, or told that somebody else leads now")
    need(len(c.since(mark, kind="leader_named")) == 2, "leader_named was not sent once to each new leader only")

    # cleared: the entry is about the one who led
    before = h31_log(c)
    ok(h31_name_leader(c, t, None), 200)
    h31_one_entry(c, before, bo.email, t, "clearing the leader")
    need(h31_leader(c, t) == (None, None), "after member_id null the trip still has a leader")

    # an organiser who names themselves gets no mail
    ok(h31_name_leader(c, t, olive, by=olive), 200)
    need(h31_leader(c, t)[0] == olive.id, "an organiser who is going could not name themselves")
    c.quiet()
    need(not c.since(mark, olive, "leader_named"), "an organiser who named themselves got a leader_named mail")


@check(31, "b", tags=("wording", "export"), config={"club_contact": "desk@club.example"})
def t31b_who_may_lead_and_when_it_ends(c):
    mary, bo, cy, wim = c.members("Mary Oakes", "Bo King", "Cy Lund", "Wim Post")
    olive = c.member("Olive Oak", organiser=True)
    pete = c.member("Pete Pine", organiser=True)
    t = c.trip(places=3, title="Ridge walk")
    h31_contacts(c, t, c.chair, olive, pete)
    t2 = c.trip(places=3, starts=START + days(3), title="Valley stroll")
    h31_contacts(c, t2, pete)
    ok(c.call("DELETE", f"/members/{pete.id}", None, c.chair), 200)
    h31_with_guest(c, t, mary, "Tom Gale")
    c.fill(t, bo)
    h31_wait_list(c, t, wim)
    c.fill(t2, cy)
    ok(h31_name_leader(c, t, mary), 200)
    ok(h31_name_leader(c, t2, cy), 200)

    # refusals leave the leader as it was
    refused(h31_name_leader(c, t, wim), 409)          # only waiting
    refused(h31_name_leader(c, t, cy), 409)           # not booked here
    for bad in ({}, {"member_id": str(bo.id)}, {"member_id": [bo.id]}):
        refused(c.call("PUT", f"/trips/{t}/leader", bad, c.chair), 400)
    refused(h31_name_leader(c, t, bo, by=bo), 403)
    refused(h31_name_leader(c, t, None, by=mary), 403)
    need(h31_name_leader(c, 99999, bo)[0] == 404, "naming a leader on a trip that does not exist is not 404")
    need(h31_leader(c, t) == (mary.id, "Mary Oakes"), "a refused call changed the leader")

    # the leader stops going: nobody leads, and the contacts who are still organisers hear
    mark = c.mark()
    ok(c.dropout(t, mary), 200)
    need(h31_leader(c, t) == (None, None), "a leader who dropped out still leads the trip")

    def gone(to=None):
        return c.since(mark, to, "leader_gone")
    need(c.wait(lambda: gone(c.chair) and gone(olive)), "the trip's contacts did not each get a leader_gone mail")
    c.quiet(2)
    need(sorted(str(m.get("to")).lower() for m in gone()) == sorted([CHAIR, olive.email]),
         f"leader_gone went to {[m.get('to') for m in gone()]}, not once to each contact still an organiser")
    for m in gone():
        need("Mary Oakes" in h31_text(m) and "Ridge walk" in h31_text(m),
             "leader_gone does not name the person and the trip")

    # ticket 08: no contact left, so the club contact hears; leaving the club is a way to stop going
    mark = c.mark()
    ok(c.call("DELETE", f"/members/{cy.id}", None, c.chair), 200)
    need(h31_leader(c, t2) == (None, None), "somebody who left the club still leads a trip")
    need(c.wait(lambda: gone("desk@club.example")), "with no contact left, leader_gone did not go to club_contact")
    c.quiet(2)
    need(len(gone()) == 1, "with no contact left, leader_gone went to more than the club contact")

    # cancelled: the leader stays, cannot be changed, and is there when the trip is restored
    ok(h31_name_leader(c, t, bo), 200)
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/cancel", {}, c.chair), 200)
    need(h31_leader(c, t)[0] == bo.id, "a cancelled trip lost its leader")
    refused(h31_name_leader(c, t, None), 409)
    ok(c.call("POST", f"/trips/{t}/restore", {}, c.chair), 200)
    need(h31_leader(c, t) == (bo.id, "Bo King"), "a restored trip does not have the leader it had")
    c.quiet(2)
    need(not gone(), "cancelling and restoring a trip sent leader_gone")

    # the export carries the leader; an older one has none
    def again(d):
        need(h31_leader(d, t) == (bo.id, "Bo King"), "the leader was lost in export and import")
        need(h31_leader(d, t2) == (None, None), "a trip without a leader came back with one")
    h31_again(c, export(c), again)
    h31_again(c, old_export(), lambda d: need(h31_leader(d, 1) == (None, None),
                                              "a trip in an export made before the change has a leader"))

    c.set_now(START + minutes(1))
    refused(h31_name_leader(c, t, None), 409)
    need(h31_leader(c, t)[0] == bo.id, "the leader changed after the trip had started")


@check(31, "c", tags=("wording",))
def t31c_the_leaders_sheet(c):
    mary, bo, cy = c.members("Mary Oakes", "Bo King", "Cy Lund")
    t = c.trip(places=6, title="Hut weekend")
    h31_rooms(c, t, ("Loft", 6))
    h31_with_guest(c, t, mary, "Tom Gale")
    c.fill(t, bo, cy)
    refused(c.call("GET", f"/trips/{t}/sheet", None, mary), 403)
    ok(h31_name_leader(c, t, mary), 200)

    text = h31_sheet(c, t, mary)
    line = h31_line(text, "Mary Oakes")               # their own name in full
    need(re.search(r"\+\s*Tom Gale", line) and "Loft" in line,
         f"the leader's own line lacks their guest or room: {line!r}")
    for p, short in ((bo, "Bo K."), (cy, "Cy L.")):   # ticket 06: the others in short form
        need("Loft" in h31_line(text, short), f"the leader's sheet does not show the room of {short}")
        need(p.name not in text and p.email not in text and p.phone not in text,
             f"the leader's sheet has the full name, email or phone of {p.name}")
    refused(c.call("GET", f"/trips/{t}/sheet", None, bo), 403)

    # ticket 03: while the rooms are held a member sees none, and organisers see the plan as usual
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair), 200)
    text = h31_sheet(c, t, mary)
    for name in ("Mary Oakes", "Bo K.", "Cy L."):
        line = h31_line(text, name)
        need(line.endswith("no room"), f"while the rooms are held the leader's sheet has the line {line!r}")
    need("Loft" not in text, "while the rooms are held the leader's sheet names a room")
    text = h31_sheet(c, t, c.chair)
    need("Loft" in h31_line(text, "Bo King"), "while the rooms are held an organiser's sheet lost the plan")

    # it is for the one who leads now
    ok(h31_name_leader(c, t, bo), 200)
    refused(c.call("GET", f"/trips/{t}/sheet", None, mary), 403)
    h31_line(h31_sheet(c, t, bo), "Mary O.")


# ------------------------------------------------------------------- 32 the name people actually use
@check(32, "a", tags=("export",))
def t32a_setting_it(c):
    peg, bo = c.members("Margaret Hughes", "Bo King")
    ok(c.call("PATCH", "/me", {"timezone": "Asia/Bishkek"}, peg), 200)
    me = h31_me(c, peg)
    need("known_as" in me and me["known_as"] is None, "GET /me of a member with no known_as does not show null")

    mark = c.mark()
    for reply in (h31_known(c, peg, "  Peggy "), h31_me(c, peg)):
        need(reply.get("known_as") == "Peggy" and reply.get("name") == "Margaret Hughes",
             f"a member's own details show name {reply.get('name')!r} and known_as {reply.get('known_as')!r}, "
             "not the name as entered and Peggy")
        need(reply.get("timezone") == "Asia/Bishkek", "setting known_as alone changed the time zone")
    for bad in ("Peg gy", "P" * 31, 7, ["Peggy"]):
        refused(c.call("PATCH", "/me", {"known_as": bad}, peg), 400)
    refused(c.call("PATCH", "/me", {}, peg), 400)
    ok(c.call("PATCH", "/me", {"timezone": None}, peg), 200)
    need(h31_me(c, peg).get("known_as") == "Peggy", "a refused call, or one with timezone alone, changed known_as")
    for given, kept in (("P" * 30, "P" * 30), ("   ", None), ("Peg", "Peg"), (None, None)):
        h31_known(c, peg, given)
        need(h31_me(c, peg).get("known_as") == kept, f"known_as {given!r} was kept as {h31_me(c, peg).get('known_as')!r}")

    # organisers, on both calls
    ok(c.call("PATCH", f"/members/{peg.id}", {"known_as": "Peggy"}, c.chair), 200)
    need(h31_me(c, peg).get("known_as") == "Peggy", "an organiser could not set a member's known_as")
    refused(c.call("PATCH", f"/members/{peg.id}", {"known_as": "Peg gy"}, c.chair), 400)
    new = Person("Robert Stone", "rob@members.example", "07700 955555")
    body = {"email": new.email, "name": new.name, "phone": new.phone, "organiser": False}
    refused(c.call("POST", "/members", dict(body, known_as="Bob Stone"), c.chair), 400)
    new.id = ok(c.call("POST", "/members", dict(body, known_as="Bob"), c.chair), 201).get("id")
    c.quiet(2)
    need(not c.since(mark, trip=True), "setting or clearing known_as sent a mail")
    me = h31_me(c, new)
    need((me.get("name"), me.get("known_as")) == ("Robert Stone", "Bob"), "POST /members did not keep known_as")

    # the export's list of members has the name as entered with known_as beside it
    doc = export(c)
    need(any(isinstance(m, dict) and m.get("name") == "Margaret Hughes" and m.get("known_as") == "Peggy"
             for m in doc.get("members") or doc.get("people") or []),
         "the export's list of members does not have the name as entered with known_as beside it")

    def again(d):
        me = h31_me(d, h31_same(peg))
        need((me.get("name"), me.get("known_as")) == ("Margaret Hughes", "Peggy"),
             "known_as was lost in export and import")
        need(h31_me(d, h31_same(bo)).get("known_as", "missing") is None, "a member without known_as came back with one")
    h31_again(c, doc, again)

    def old(d):
        me = h31_me(d, d.chair)
        need("known_as" in me and me["known_as"] is None, "a member from an older export does not show known_as null")
    h31_again(c, old_export(), old)


@check(32, "b")
def t32b_shown_everywhere(c):
    peg, bo, cher = c.members("Margaret Hughes", "Bo King", "Cherilyn")
    t = c.trip(places=5, title="Hut weekend")
    h31_rooms(c, t, ("Loft", 6))
    c.fill(t, peg, bo, cher)
    meals = {}
    for p in (peg, cher):
        meals[p] = h31_meal(c, t, "Stew" if p is peg else "Soup")
        ok(c.call("POST", f"/trips/{t}/meals/{meals[p]}/volunteer", {"role": "cook"}, p), 200)

    def shown(who, short, full, when):
        got = h31_cook_name(c, t, meals[who], bo)
        need(got == short, f"{when}: another member sees cook_name {got!r}, not {short!r}")
        got = h31_cook_name(c, t, meals[who], c.chair)
        need(got == full, f"{when}: an organiser sees cook_name {got!r}, not {full!r}")
        got = h31_going_name(c, t, who)
        need(got == full, f"{when}: `going` on an organiser's GET /trips/{{id}} has {got!r}, not {full!r}")
        mates = ok(c.call("GET", f"/trips/{t}/cabins", None, bo), 200).get("mates") or []
        need(short in [m.get("name") for m in mates if isinstance(m, dict)],
             f"{when}: a member's room mates are {mates}, without {short!r}")

    shown(peg, "Margaret H.", "Margaret Hughes", "before any known_as")
    h31_known(c, peg, "Peggy")
    shown(peg, "Peggy H.", "Peggy Hughes", "Margaret Hughes known as Peggy")
    ok(h31_name_leader(c, t, peg), 200)               # ticket 31: a leader reads their own name in full
    for who, name in ((bo, "Peggy H."), (c.chair, "Peggy Hughes"), (peg, "Peggy Hughes")):
        need(h31_leader(c, t, who) == (peg.id, name),
             f"{who} sees leader_name {h31_leader(c, t, who)[1]!r}, not {name!r}")

    # a name of one word is replaced altogether
    h31_known(c, cher, "Sherry")
    shown(cher, "Sherry", "Sherry", "Cherilyn known as Sherry")

    # another surname leaves known_as alone; clearing it brings the entered name back
    ok(c.call("PATCH", f"/members/{peg.id}", {"name": "Margaret Hill"}, c.chair), 200)
    shown(peg, "Peggy H.", "Peggy Hill", "after a change of name")
    h31_known(c, peg, None)
    shown(peg, "Margaret H.", "Margaret Hill", "after known_as was cleared")


@check(32, "c", tags=("wording",), config={"club_contact": "desk@club.example"})
def t32c_in_mails(c):
    peg, bo = c.members("Margaret Hughes", "Bo King")
    t = c.trip(places=4, title="Hut weekend")
    h31_rooms(c, t, ("Loft", 4))
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair), 200)
    c.fill(t, peg, bo)
    h31_known(c, peg, "Peggy")

    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/cabins/release", {}, c.chair), 200)
    ok(h31_name_leader(c, t, peg), 200)
    need(c.wait(lambda: c.since(mark, bo, "room") and c.since(mark, peg, "room") and c.since(mark, peg, "leader_named")),
         "releasing the rooms and naming a leader did not send their mails")
    ok(c.dropout(t, peg), 200)
    need(c.wait(lambda: c.since(mark, c.chair, "leader_gone")), "a leader's drop-out sent no leader_gone")
    c.quiet(2)
    # ticket 31: leader_gone names the person, to organisers in full
    need("Peggy Hughes" in h31_text(c.since(mark, c.chair, "leader_gone")[0]),
         "leader_gone does not name Margaret Hughes, known as Peggy, as Peggy Hughes")
    for m in c.since(mark):
        need("Margaret" not in h31_text(m),
             f"a mail of kind {m.get('kind')} written after known_as was set still says Margaret")
    # ticket 06: a member's mail has another member's name in short form only
    for m in c.since(mark, bo):
        need("Peggy Hughes" not in h31_text(m), f"a mail of kind {m.get('kind')} to a member has a full name")

    # cleared: the old name is back in mails too
    c.fill(t, peg)
    ok(h31_name_leader(c, t, peg), 200)
    h31_known(c, peg, "")
    mark = c.mark()
    ok(c.dropout(t, peg), 200)
    need(c.wait(lambda: c.since(mark, c.chair, "leader_gone")), "a leader's second drop-out sent no leader_gone")
    text = h31_text(c.since(mark, c.chair, "leader_gone")[0])
    need("Margaret Hughes" in text and "Peggy" not in text, "after known_as was cleared a mail does not say Margaret Hughes")


@check(32, "r")
def t32r_accounts_settled_before(c):
    """Tickets 24 and 26: the names in settled accounts and in the pack, for a member who took a known_as
    after the accounts were settled."""
    peg, bo = c.members("Margaret Hughes", "Bo King")
    t = c.trip(places=3, title="Hut weekend")
    c.fill(t, peg, bo)
    ok(h31_add_cost(c, t, "10.00", peg), 201)
    c.set_now(START + hours(2))
    ok(c.call("POST", f"/trips/{t}/settle", {}, c.chair), 200)
    h31_known(c, peg, "Peggy")

    pays = ok(c.call("GET", f"/trips/{t}/pack", None, bo), 200).get("pays") or []
    need([(p.get("to_name"), p.get("amount_pence")) for p in pays] == [("Peggy H.", 500)],
         f"the pack of the one who owes has pays {pays}, not 500 to Peggy H.")
    st = ok(c.call("GET", f"/trips/{t}/settlement", None, c.chair), 200)
    names = [p.get("to_name") for p in st.get("payments") or [] if p.get("to") == peg.id]
    need(names == ["Peggy Hughes"], f"an organiser's settlement has to_name {names}, not Peggy Hughes")
    names = [s.get("name") for s in st.get("shares") or [] if s.get("member_id") == peg.id]
    need(names == ["Peggy Hughes"], f"the share in an organiser's settlement has the name {names}, not Peggy Hughes")


@check(32, "s", tags=("wording",))
def t32s_the_trip_sheet(c):
    """Ticket 28: the sheet's line for someone with a guest and no room."""
    peg, bo = c.members("Margaret Hughes", "Bo King")
    t = c.trip(places=4, title="Hut weekend")
    h31_with_guest(c, t, peg, "Tom")
    c.fill(t, bo)
    h31_known(c, peg, "Peggy")
    text = h31_sheet(c, t, c.chair)
    line = h31_line(text, "Peggy Hughes")
    need(re.search(r"Peggy Hughes \+ Tom\b.*\bno room$", line),
         f"the sheet's line is {line!r}, not 'Peggy Hughes + Tom, no room'")
    need("Margaret" not in text, "the sheet still says Margaret")
    h31_line(text, "Bo King")


# ------------------------------------------------------------------ 33 how hard and how long a walk is
@check(33, "a", tags=("export",))
def t33a_the_two_details(c):
    ann = c.member("Ann Lee")
    t = h31_new_trip(c, "Ridge walk", grade="hard", distance_km=14.5)
    plain = h31_new_trip(c, "Stroll", START + days(1))
    c.fill(t, ann)

    def walk(want, when):
        need(h31_walk(c.view(t, ann), "GET /trips/{id}") == want,
             f"{when}: GET /trips/{{id}} has {h31_walk(c.view(t, ann), '')}, not {want}")
        need(h31_walk(h31_listed(c, t, ann), "a trip in GET /trips") == want, f"{when}: GET /trips differs from {want}")
        mine = [e for e in ok(c.call("GET", "/me/trips", None, ann), 200).get("trips") or [] if e.get("id") == t]
        need(mine and h31_walk(mine[0], "an entry in GET /me/trips") == want, f"{when}: GET /me/trips differs from {want}")

    def patch(**body):
        return c.call("PATCH", f"/trips/{t}", body, c.chair)

    walk(("hard", 14.5), "as created")
    need(h31_walk(c.view(plain), "GET /trips/{id}") == (None, None), "a trip with neither does not show null for both")

    mark = c.mark()
    for bad in ({"grade": "steep"}, {"grade": 3}, {"distance_km": 0}, {"distance_km": -2}, {"distance_km": 100.1},
                {"distance_km": 14.55}, {"distance_km": "12"}):
        refused(patch(title="Changed", **bad), 400)
        refused(c.call("POST", "/trips", dict({"title": "Bad", "starts_at": iso(START), "places": 3}, **bad), c.chair), 400)
    need(c.view(t).get("title") == "Ridge walk", "a refused PATCH changed the title all the same")
    need("Bad" not in [x.get("title") for x in ok(c.call("GET", "/trips", None, c.chair)).get("trips") or []],
         "a refused POST /trips made a trip")
    walk(("hard", 14.5), "after refused changes")
    for edge in (100, 0.1):
        ok(patch(distance_km=edge), 200)
        walk(("hard", edge), "at the edge of what is allowed")
    ok(patch(grade="easy"), 200)
    walk(("easy", 0.1), "after a new grade alone")
    ok(patch(grade=None), 200)
    walk((None, 0.1), "after grade null")
    ok(patch(distance_km=None, grade="moderate"), 200)
    walk(("moderate", None), "after distance_km null")
    c.quiet(2)
    need(not c.since(mark, ann, trip=True), "changing the grade or the distance sent a mail")

    ok(patch(distance_km=7.5), 200)
    h31_again(c, export(c), lambda d: need(h31_walk(d.view(t), "GET /trips/{id}") == ("moderate", 7.5),
                                           "grade and distance were lost in export and import"))
    h31_again(c, old_export(), lambda d: need(h31_walk(d.view(1), "GET /trips/{id}") == (None, None),
                                              "a trip in an older export has a grade or a distance"))


@check(33, "b")
def t33b_only_that_grade(c):
    ann = c.member("Ann Lee")
    late = h31_new_trip(c, "Late ridge", START + days(9), grade="hard")
    easy = h31_new_trip(c, "Stroll", START, grade="easy")
    gone = h31_new_trip(c, "First ridge", T0 + days(1), grade="hard")
    none = h31_new_trip(c, "No word on it", START, distance_km=20)
    soon = h31_new_trip(c, "Soon ridge", START + days(2), grade="hard")
    c.set_now(T0 + days(2))

    def ids(query):
        j = ok(c.call("GET", "/trips" + query, None, ann), 200)
        return [t.get("id") for t in j.get("trips") or []]

    need(ids("?grade=hard") == [soon, late],
         f"?grade=hard lists {ids('?grade=hard')}, not the hard trips to come in the usual order {[soon, late]}")
    both = ids("?grade=hard&past=1")
    need(both == [i for i in ids("?past=1") if i in (gone, soon, late)] and len(both) == 3,
         f"?grade=hard&past=1 lists {both}, not the three hard trips in the usual order")
    need(ids("?grade=easy") == [easy], "?grade=easy does not list only the easy trip")
    need(ids("?grade=moderate") == [], "?grade=moderate lists a trip though none is moderate")
    need({easy, none, soon, late} <= set(ids("")), "GET /trips without a grade leaves trips out")
    refused(c.call("GET", "/trips?grade=steep", None, ann), 400)


@check(33, "c", tags=("wording",))
def t33c_reminder_line_and_copy(c):
    ann = c.member("Ann Lee")
    want = {"Ridge walk": "Walk: hard, 14.5 km", "Stroll": "Walk: easy", "Canal path": "Walk: 12 km",
            "Mystery tour": None}
    ridge = h31_new_trip(c, "Ridge walk", grade="hard", distance_km=14.5)
    stroll = h31_new_trip(c, "Stroll", grade="easy")
    canal = h31_new_trip(c, "Canal path")
    ok(c.call("PATCH", f"/trips/{canal}", {"distance_km": 12.0}, c.chair), 200)
    mystery = h31_new_trip(c, "Mystery tour")
    need(h31_walk(c.view(ridge), "GET /trips/{id}") == ("hard", 14.5), "a trip did not keep its grade and distance")
    for t in (ridge, stroll, canal, mystery):
        c.fill(t, ann)

    # a new detail comes along with a copy, asked for or not; the leader, a member, does not
    ok(h31_name_leader(c, ridge, ann), 200)
    for number, extra in enumerate(({}, {"with": ["rooms"]})):
        j = ok(c.call("POST", f"/trips/{ridge}/copy", dict({"starts_at": iso(START + days(30 + number))}, **extra),
                      c.chair), 201)
        v = c.view(j.get("id"))
        need(h31_walk(v, "a copied trip") == ("hard", 14.5),
             f"a copy (body {extra}) has {h31_walk(v, '')}, not the grade and distance of the trip copied")
        need(v.get("leader_id") is None and not v.get("going"), "a copy starts with a leader or with bookings")

    mark = c.mark()

    def reminder(title):
        return [m for m in c.reminders(ann, mark) if title in h31_text(m)]
    need(c.step_until(reminder_times(START), lambda: all(reminder(x) for x in want)),
         "the reminders for the trips did not all come")
    for title, line in want.items():
        lines = [x.strip() for x in str(reminder(title)[0].get("body", "")).splitlines()]
        walks = [x for x in lines if x.startswith("Walk:")]
        need(walks == ([line] if line else []), f"the reminder for {title} has the lines {walks}, not {line!r}")


# ------------------------------------------------------------- 34 who to ring if something goes wrong
@check(34, "a", tags=("export",))
def t34a_setting_and_who_sees_it(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lund")
    t = c.trip(places=4)
    c.fill(t, ann, bo)

    def contact(who, d=None):
        me = h31_me(d or c, who)
        need("emergency" in me, "GET /me has no emergency")
        return h31_contact(me["emergency"])

    need(contact(ann) is None, "GET /me of a member with no emergency contact does not show null")
    mark = c.mark()
    ok(c.call("PUT", "/me/emergency", {"name": "First Choice", "phone": "0111"}, ann), 200)
    ok(c.call("PUT", "/me/emergency", {"name": "  Jorun Roe ", "phone": " 01632 960777 "}, ann), 200)
    want = ("Jorun Roe", "01632 960777")
    need(contact(ann) == want, f"GET /me shows the contact {contact(ann)}, not {want} (replaced, spaces dropped)")
    for bad in ({"name": "Jo"}, {"phone": "0123"}, {"name": "   ", "phone": "0123"}, {"name": "Jo", "phone": ""},
                {"name": "J" * 101, "phone": "0123"}, {"name": "Jo", "phone": 123}):
        refused(c.call("PUT", "/me/emergency", bad, ann), 400)
    need(contact(ann) == want, "a refused call changed the emergency contact")

    # an organiser does it for someone; ticket 31: one entry in the log, about them and about no trip
    refused(c.call("PUT", f"/members/{ann.id}/emergency", {"name": "Jo", "phone": "0123"}, bo), 403)
    refused(c.call("DELETE", f"/members/{ann.id}/emergency", None, bo), 403)
    before = h31_log(c)
    ok(c.call("PUT", f"/members/{bo.id}/emergency", {"name": "K" * 100, "phone": "0777"}, c.chair), 200)
    h31_one_entry(c, before, bo.email, None, "an organiser setting a member's emergency contact")
    need(contact(bo) == ("K" * 100, "0777"), "an organiser could not set a member's emergency contact")
    before = h31_log(c)
    ok(c.call("DELETE", f"/members/{bo.id}/emergency", None, c.chair), 200)
    h31_one_entry(c, before, bo.email, None, "an organiser taking a member's emergency contact away")
    need(contact(bo) is None, "an organiser could not take a member's emergency contact away")
    before = h31_log(c)
    ok(c.call("DELETE", f"/members/{bo.id}/emergency", None, c.chair), 200)
    need(not h31_new_entries(before, h31_log(c)), "taking away a contact that was not there added a log entry")
    ok(c.call("DELETE", f"/members/{cy.id}", None, c.chair), 200)
    for number in (cy.id, 99999):
        for method, body in (("PUT", {"name": "Jo", "phone": "0123"}), ("DELETE", None)):
            s, _ = c.call(method, f"/members/{number}/emergency", body, c.chair)
            need(s == 404, f"{method} for a member removed or never there answered {s}, not 404")

    # shown nowhere else and in no mail
    for who in (bo, c.chair):
        for path in (f"/trips/{t}", "/trips"):
            text = json.dumps(c.call("GET", path, None, who)[1])
            need("Jorun" not in text and "960777" not in text, f"GET {path} shows {who} an emergency contact")
    c.quiet(2)
    need(not any("Jorun" in h31_text(m) or "960777" in h31_text(m) for m in c.since(mark)),
         "a mail holds an emergency contact")

    h31_again(c, export(c), lambda d: need(contact(h31_same(ann), d) == want and contact(h31_same(bo), d) is None,
                                           "the emergency contacts were not the same after export and import"))
    h31_again(c, old_export(), lambda d: need(contact(d.chair, d) is None,
                                              "a member in an older export has an emergency contact"))
    for _ in range(2):   # also when there is none
        ok(c.call("DELETE", "/me/emergency", None, ann), 200)
    need(contact(ann) is None, "DELETE /me/emergency did not take the contact away")


@check(34, "b")
def t34b_the_list_for_a_trip(c):
    ann, bo, wim = c.members("Ann Lee", "Bo King", "Wim Post")
    t = c.trip(places=3, title="Ridge walk")
    c.fill(t, bo)
    h31_with_guest(c, t, ann, "Tom Gale")
    h31_wait_list(c, t, wim)
    for p, name in ((ann, "Jo Roe"), (wim, "Una Post")):
        ok(c.call("PUT", "/me/emergency", {"name": name, "phone": "01632 960777"}, p), 200)

    def people(when):
        s, j = c.call("GET", f"/trips/{t}/emergency", None, c.chair)
        need(s == 200 and isinstance(j, dict) and isinstance(j.get("people"), list),
             f"GET /trips/{{id}}/emergency {when} answered {s}, not 200 with a list of people")
        return j["people"]

    def rows(when):
        out = []
        for p in people(when):
            need(all(k in p for k in ("member_id", "name", "guest_name", "emergency")),
                 "an entry in GET /trips/{id}/emergency lacks member_id, name, guest_name or emergency")
            out.append((p["member_id"], p["name"], p["guest_name"], h31_contact(p["emergency"])))
        return out

    want = [(bo.id, "Bo King", None, None), (ann.id, "Ann Lee", "Tom Gale", ("Jo Roe", "01632 960777"))]
    need(rows("before the trip") == want,
         f"the list is {rows('before the trip')}, not everyone going in sign-up order: {want}")
    ok(h31_name_leader(c, t, ann), 200)
    for who in (bo, ann, wim):   # the leader (ticket 31) included
        refused(c.call("GET", f"/trips/{t}/emergency", None, who), 403)
    need(c.call("GET", "/trips/99999/emergency", None, c.chair)[0] == 404, "a trip that does not exist is not 404")

    off = c.trip(places=3, title="Called off")
    c.fill(off, ann)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair), 200)
    s, j = c.call("GET", f"/trips/{off}/emergency", None, c.chair)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("people"), list),
         f"for a cancelled trip the list answered {s}, not 200")
    c.set_now(START + hours(3))
    need(rows("once the trip has started") == want, "once the trip has started the list is not the same")


@check(34, "c", start=False)
def t34c_when_the_club_requires_one(c):
    for bad in ("yes", 1):
        (c.data / "config.json").write_text(json.dumps({"emergency_required": bad}))
        need(not c.start(wait=8), f"the server started with emergency_required {bad!r}")
        out = c.output().strip()
        need(out and "Traceback" not in out and len(out.splitlines()) == 1,
             f"emergency_required {bad!r} did not stop the server with one plain line")
    (c.data / "config.json").write_text(json.dumps({"emergency_required": True}))
    need(c.start(), "the server did not start with emergency_required true")

    ann, bo, cy, wim = c.members("Ann Lee", "Bo King", "Cy Lund", "Wim Post")
    for p in (ann, wim):
        ok(c.call("PUT", "/me/emergency", {"name": "Jo Roe", "phone": "01632 960777"}, p), 200)
    roomy, full = c.trip(places=5, title="Roomy"), c.trip(places=1, title="Full")
    c.fill(roomy, ann)
    c.fill(full, ann)
    h31_wait_list(c, full, wim)
    refused(c.signup(roomy, bo), 409)     # there is a place
    refused(c.signup(full, bo), 409)      # they would wait
    need(bo.id not in c.going(roomy) and bo.id not in c.waiting(full), "a refused sign-up was booked")

    # an organiser signs up someone without a contact; that person may then add a guest
    need(c.signup(roomy, c.chair, member_id=bo.id)[0] == 200, "an organiser's sign-up for someone else was refused")
    need(c.signup(roomy, bo, guest_name="Tom Gale")[0] == 200, "adding a guest to a booking was refused")
    need(c.view(roomy).get("places_taken") == 3, "the guest did not get a place")
    refused(c.signup(roomy, cy), 409)

    # nobody loses a booking by taking their contact away, and an offered place can be accepted
    for p in (ann, wim):
        ok(c.call("DELETE", "/me/emergency", None, p), 200)
    need(ann.id in c.going(roomy) and wim.id in c.waiting(full), "taking a contact away cost somebody their booking")
    c.set_now(START - hours(12))
    ok(c.dropout(full, ann), 200)
    need(c.wait(lambda: wim.id in c.going(full) or c.accept(full, wim)[0] == 200) and wim.id in c.going(full),
         "someone waiting whose contact is gone could not accept the free place")
    refused(c.signup(full, ann), 409)     # signing up afresh is a new sign-up


# ---------------------------------------------------------- 35 a cost shared equally by some of us
@check(35, "a", tags=("wording",))
def t35a_by_head_with_guests(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lund")
    trips = []
    for title, order in (("Cable car day", (ann, bo)), ("Boat day", (bo, ann))):
        t = c.trip(places=6, title=title)
        h31_with_guest(c, t, ann, "Tom Gale")
        c.fill(t, bo, cy)
        h31_shared_cost(c, t, "10.00", ann, *order)
        # the odd penny goes by sign-up order, whatever the order of the list
        h31_need_owes(c, t, [(ann, 667), (bo, 333)], f"1000 pence shared by {order}, Ann first to sign up with a guest")
        trips.append(t)

    t = trips[0]
    p = ok(c.call("GET", f"/trips/{t}/pack", None, bo), 200)
    need(p.get("owes_pence") == 333, f"the pack says Bo owes {p.get('owes_pence')!r}, not 333")
    c.set_now(START + hours(2))
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/settle", {}, c.chair), 200)
    need(c.wait(lambda: c.since(mark, bo, "owe")), "settling sent no owe mail to someone who shares the cost")
    c.quiet(2)
    need("3.33" in h31_text(c.since(mark, bo, "owe")[0]), "the owe mail does not have Bo's part, 3.33")
    need(not c.since(mark, cy, "owe"), "someone who does not share the cost got an owe mail")
    h31_need_owes(c, t, [(ann, 667), (bo, 333)], "once the accounts are settled")


@check(35, "b")
def t35b_refusals_and_split(c):
    ann, bo, cy, wim, out = c.members("Ann Lee", "Bo King", "Cy Lund", "Wim Post", "Otto Rand")
    t = c.trip(places=4, title="Cable car day")
    h31_with_guest(c, t, ann, "Tom Gale")
    c.fill(t, bo, cy)
    h31_wait_list(c, t, wim)
    k = h31_shared_cost(c, t, "10.00", ann, ann, bo)
    split = [{"member_id": bo.id, "percent": 40}, {"member_id": cy.id, "percent": 60}]

    def patch(**body):
        return c.call("PATCH", f"/trips/{t}/costs/{k}", body, c.chair)

    for bad in ([], [bo.id, bo.id], [bo.id, wim.id], [out.id], bo.id, [str(bo.id)]):
        refused(h31_add_cost(c, t, "5.00", ann, shared_by=bad), 400)
        refused(patch(shared_by=bad), 400)
    refused(h31_add_cost(c, t, "5.00", ann, shared_by=[bo.id], split=split), 400)
    refused(patch(shared_by=[bo.id], split=split), 400)
    need(len(h31_costs(c, t)) == 1, "a refused call recorded a cost")
    need(h31_cost(c, t, k).get("shared_by") == h31_ids(ann, bo), "a refused PATCH changed shared_by")

    ok(patch(description="Gondola"), 200)
    need(h31_cost(c, t, k).get("shared_by") == h31_ids(ann, bo), "a PATCH that says nothing about sharing changed it")
    ok(patch(split=split), 200)
    row = h31_cost(c, t, k)
    need(row["shared_by"] is None and row.get("split"), "a PATCH with split did not take shared_by away")
    h31_need_owes(c, t, [(bo, 400), (cy, 600)], "split 40 and 60 percent after a shared_by")
    ok(patch(shared_by=[cy.id, bo.id]), 200)
    row = h31_cost(c, t, k)
    need(row["shared_by"] == [cy.id, bo.id] and row.get("split") is None, "a PATCH with shared_by did not take split away")
    h31_need_owes(c, t, [(bo, 500), (cy, 500)], "shared by Cy and Bo after a split")
    ok(patch(shared_by=None), 200)
    need(h31_cost(c, t, k)["shared_by"] is None, "shared_by null did not clear the list")
    h31_need_owes(c, t, [(ann, 500), (bo, 250), (cy, 250)], "shared the usual way again by four people")


@check(35, "c", tags=("export",))
def t35c_leaving_and_guests_who_join(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lund")
    t = c.trip(places=6, title="Cable car day")
    h31_with_guest(c, t, ann, "Tom Gale")
    c.fill(t, bo, cy)
    k = h31_shared_cost(c, t, "10.01", bo, ann, bo)
    refused(c.call("GET", f"/trips/{t}/settlement", None, c.member("Dee Marsh")), 403)

    # ten days before the start Ann leaves: one head, without the guest, after those who are going
    ok(c.dropout(t, ann), 200)
    h31_need_owes(c, t, [(bo, 501), (ann, 500)], "1001 pence, after Ann (with a guest) stopped going")
    need(any(x.get("id") == k for x in h31_costs(c, t, ann)), "someone who still shares a cost cannot see the costs")
    need(h31_owes(c, t, ann) == {ann.id: 500},
         f"someone who still shares a cost sees the shares {h31_owes(c, t, ann)}, not their own part, 500")

    # a guest who joins later counts from then on
    t2 = c.trip(places=6, starts=START + days(2), title="Boat day")
    c.fill(t2, bo, cy)
    k2 = h31_shared_cost(c, t2, "10.00", bo, cy, bo)
    h31_need_owes(c, t2, [(bo, 500), (cy, 500)], "shared by two without guests")
    need(c.signup(t2, cy, guest_name="Una Post")[0] == 200, "adding a guest to a booking was refused")
    h31_need_owes(c, t2, [(bo, 334), (cy, 666)], "after Cy, second to sign up, added a guest")

    def again(d):
        need(h31_cost(d, t2, k2)["shared_by"] == h31_ids(cy, bo), "shared_by was lost in export and import")
        h31_need_owes(d, t, [(bo, 501), (ann, 500)], "after export and import")
        h31_need_owes(d, t2, [(bo, 334), (cy, 666)], "after export and import")
    h31_again(c, export(c), again)

    def old(d):
        rows = h31_costs(d, 1)
        need(rows and all("shared_by" in x and x["shared_by"] is None for x in rows),
             "the costs of an older export do not show shared_by null")
    h31_again(c, old_export(), old)
