"""Checks for tickets 56 to 60: duties, the year's accounts, the drop-out alert, two entries for one
person, and forgetting a former member. Long-range tickets: 56 (T56r, T56s), 58 (T58r, T58s) and
59 (T59r, T59s)."""
import json
import tempfile
from pathlib import Path

from lib import *  # noqa: F401,F403

H56_LATE = START - hours(22)      # the last 24 hours: after 85 too, a drop-out then keeps nothing
H56_MAY = at(2027, 5, 10, 8)      # the notes' trip for 58: its week begins 2027-05-02T23:00:00Z


# ----------------------------------------------------------------------------------- helpers
def h56_done(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h56_refused(reply, status, what):
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    if status in (400, 409):
        need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(),
             f"{what}: the refusal has no message")


def h56_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h56_flat(text):
    return " ".join(str(text).split())


def h56_lines(text):
    return [line.strip() for line in str(text).splitlines() if line.strip()]


def h56_trip(c, places=6, starts=START, title="Ridge walk", **extra):
    j = h56_done(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **extra),
                        c.chair), f"POST /trips with {sorted(extra)}", 201)
    return j["id"]


def h56_patch(c, t, **body):
    h56_done(c.call("PATCH", f"/trips/{t}", body, c.chair), f"PATCH /trips/{{id}} with {sorted(body)}")


def h56_book(c, t, who, status="going", **body):
    j = h56_done(c.signup(t, who, **body), f"signing up {who}")
    need(j.get("status") == status, f"{who} signed up and is {j.get('status')!r}, not {status!r}")


def h56_leave(c, who, by=None):
    h56_done(c.call("DELETE", f"/members/{who.id}", None, by or c.chair), f"removing {who}")


def h56_log(c, who=None):
    j = ok(c.call("GET", "/log", None, who or c.chair), 200)
    rows = next((v for v in j.values() if isinstance(v, list)), None)
    need(rows is not None, "GET /log has no list of entries")
    return [e for e in rows if isinstance(e, dict)]


def h56_new_entry(before, after, member, trip, what):
    """Ticket 31: exactly one new entry, by the organiser, about this address and this trip."""
    left = [json.dumps(e, sort_keys=True) for e in before]
    fresh = []
    for e in after:
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            fresh.append(e)
    need(len(fresh) == 1, f"{what} added {len(fresh)} entries to GET /log, not one")
    e = fresh[0]
    need(str(e.get("by")).lower() == CHAIR and e.get("member") == member and e.get("trip_id") == trip,
         f"the log entry for {what} is {e}, not one by the organiser with member {member!r} and trip_id {trip}")


def h56_fresh(p):
    """The same person for another club, without the session of this one."""
    return Person(p.name, p.email, p.phone, p.id)


def h56_imported(c, doc, fn, config=None):
    """fn(club) on a new server started on an empty folder with doc as IMPORT_FILE."""
    path = Path(tempfile.mkdtemp(prefix="club-import-")) / "import.json"
    path.write_text(json.dumps(doc))
    d = Club(c.build, env=dict(c.env, IMPORT_FILE=str(path)), config=config, now=c.now)
    try:
        d.up()
        return fn(d)
    finally:
        d.close()


def h56_lead(c, t, who):
    h56_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": who.id}, c.chair), "naming a leader")


def h56_meal(c, t, name, date=None, **jobs):
    body = {"name": name, "kind": "dinner", "ingredients": [{"item": "rice", "per_person": 100, "unit": "g"}]}
    if date:
        body["date"] = date
    m = h56_done(c.call("POST", f"/trips/{t}/meals", body, c.chair), "adding a meal", 201)["id"]
    if jobs:
        h56_done(c.call("PATCH", f"/trips/{t}/meals/{m}", {k: p.id for k, p in jobs.items()}, c.chair), "naming a cook or shopper")
    return m


def h56_meal_job(c, t, meal, role):
    rows = ok(c.call("GET", f"/trips/{t}/meals", None, c.chair), 200).get("meals") or []
    return next((m.get(role) for m in rows if m.get("id") == meal), None)


def h56_take_kit(c, t, who, count, name="helmet"):
    h56_done(c.call("POST", f"/trips/{t}/kit/take", {"name": name, "count": count}, who), f"{who} taking kit")


def h56_kit_free(c, t, name="helmet"):
    return next((k.get("free") for k in c.view(t).get("kit") or [] if k.get("name") == name), None)


def h56_kit_takers(c, t, name="helmet"):
    rows = h56_done(c.call("GET", f"/trips/{t}/kit", None, c.chair), "GET /trips/{id}/kit").get("kit") or []
    row = next((k for k in rows if k.get("name") == name), {})
    return [(e.get("member_id"), e.get("count")) for e in row.get("taken_by") or []]


def h56_car(c, t, who, seats=3):
    return h56_done(c.call("POST", f"/trips/{t}/cars", {"seats": seats, "from": "the station",
                                                       "leaves_at": iso(START - hours(2))}, who), "offering a lift", 201)["id"]


def h56_ride(c, t, car, who):
    h56_done(c.call("POST", f"/trips/{t}/cars/{car}/ride", {}, who), f"{who} taking a seat")


def h56_cars(c, t):
    """[(driver, free, [(rider, seats)])]"""
    rows = h56_done(c.call("GET", f"/trips/{t}/cars", None, c.chair), "GET /trips/{id}/cars").get("cars") or []
    return [(r.get("driver_id"), r.get("free"), [(x.get("member_id"), x.get("seats")) for x in r.get("riders") or []])
            for r in rows]


def h56_cost(c, t, amount, paid_by, **more):
    return h56_done(c.call("POST", f"/trips/{t}/costs", dict({"description": "Hut", "amount": amount, "paid_by": paid_by.id},
                                                          **more), c.chair), "recording a cost", 201)["id"]


def h56_settle(c, t, **body):
    h56_done(c.call("POST", f"/trips/{t}/settle", body, c.chair), "settling the costs")


def h56_mark_paid(c, t, payer, payee):
    h56_done(c.call("POST", f"/trips/{t}/settlement/paid", {"from": payer.id, "to": payee.id}, c.chair),
             "marking a payment as paid")


def h56_settlement(c, t, who=None):
    return ok(c.call("GET", f"/trips/{t}/settlement", None, who or c.chair), 200)


def h56_history(c, who):
    return ok(c.call("GET", "/me/history", None, who), 200)


# --------------------------------------------------------------------------------- 56 duties
H56_DUTIES = [{"name": "Washing up", "people": 2}, {"name": "sweeping", "people": 1}, {"name": "bins", "people": 3}]


def h56_duty(c, t, who, name, **more):
    return c.call("POST", f"/trips/{t}/duties", dict({"name": name}, **more), who)


def h56_put(c, t, who, name, **more):
    h56_done(h56_duty(c, t, who, name, **more), f"POST /trips/{{id}}/duties by {who} with {dict(more, name=name)}")


def h56_rows(c, t, who=None):
    rows = h56_done(c.call("GET", f"/trips/{t}/duties", None, who or c.chair), "GET /trips/{id}/duties").get("duties")
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "GET /trips/{id}/duties has no list `duties`")
    return rows


def h56_duties(c, t, who=None):
    """[(name, people, free, [member ids])], the names in small letters."""
    return [(str(r.get("name")).strip().lower(), r.get("people"), r.get("free"),
             [p.get("member_id") for p in r.get("done_by") or []]) for r in h56_rows(c, t, who)]


def h56_doing(c, t, name):
    row = next((r for r in h56_duties(c, t) if r[0] == name.lower()), None)
    need(row is not None, f"the trip has no duty {name!r}")
    return row[2], row[3]


def h56_duty_mail(c, mark, who, name, title="Ridge walk"):
    return [m for m in c.since(mark, who, "duty")
            if name.lower() in h56_text(m).lower() and title in h56_text(m)]


@check(56, "a", tags=("wording", "export"), config={"joining_note_days": 3})
def t56a_the_list_and_where_it_shows(c):
    """The list of duties and its rules; the reply, the sheet, the joining note, a copy and the export."""
    a, b, w = c.members("Ann Lee", "Bo King", "Wanda Wren")
    t = h56_trip(c, places=2, duties=H56_DUTIES, kit=[{"name": "helmet", "count": 2}])
    none = h56_trip(c, title="Plain walk")
    need(h56_duties(c, none) == [], "a trip on which no duties were set has some")
    want = [("washing up", 2, 2, []), ("sweeping", 1, 1, []), ("bins", 3, 3, [])]
    need(h56_duties(c, t) == want, f"three new duties are shown as {h56_duties(c, t)}, not {want}")
    h56_book(c, t, a)
    h56_book(c, t, b)
    h56_book(c, t, w, "waiting")
    good = {"name": "x", "people": 1}
    for bad, why in (([{"name": "", "people": 1}], "an empty name"), ([{"name": "x" * 61, "people": 1}], "a name of 61 characters"),
                     ([{"name": "two\nlines", "people": 1}], "a name of two lines"), ([{"name": "x", "people": 0}], "nobody wanted"),
                     ([{"name": "x", "people": "2"}], "people as text"), ([{"name": "x", "people": 1.5}], "one and a half people"),
                     ([{"name": "x"}], "no number of people"), ([good, {"name": " X ", "people": 2}], "the same name twice"),
                     ("washing up", "a text for the list")):
        h56_refused(c.call("PATCH", f"/trips/{t}", {"duties": bad}, c.chair), 400, f"PATCH with duties that have {why}")
        h56_refused(c.call("POST", "/trips", {"title": "Bad", "starts_at": iso(START), "places": 2, "duties": bad}, c.chair),
                    400, f"POST /trips with duties that have {why}")
    need(h56_duties(c, t) == want, "a refused list of duties changed the trip's duties")
    h56_patch(c, none, duties=[{"name": "y" * 60, "people": 1}])
    need(h56_duties(c, none) == [("y" * 60, 1, 1, [])], "a name of 60 characters was not taken as it is")
    h56_patch(c, none, duties=[])
    need(h56_duties(c, none) == [], "an empty list did not take the duties away")

    h56_put(c, t, b, "sweeping")
    h56_put(c, t, b, "Washing up")
    h56_put(c, t, a, "Washing up")
    want = [("washing up", 2, 0, [b.id, a.id]), ("sweeping", 1, 0, [b.id]), ("bins", 3, 3, [])]
    for who in (c.chair, a):
        need(h56_duties(c, t, who) == want, f"{who} sees the duties as {h56_duties(c, t, who)}, not {want}")
    h56_patch(c, t, title="Ridge walk")
    need(h56_duties(c, t) == want, "a PATCH that does not mention duties changed them")
    # ticket 06: full names for organisers, the short form of others for members
    need([p.get("name") for p in h56_rows(c, t)[0]["done_by"]] == ["Bo King", "Ann Lee"], "an organiser does not read full names")
    need(h56_rows(c, t, a)[0]["done_by"][0].get("name") == "Bo K.", "a member does not read another's name as Bo K.")
    x = c.member("Xavier Xu")
    for who in (w, x):
        h56_refused(c.call("GET", f"/trips/{t}/duties", None, who), 403, f"GET /trips/{{id}}/duties by {who}, who is not going,")
    h56_refused(c.call("GET", "/trips/99999/duties", None, c.chair), 404, "the duties of a trip that does not exist")

    # the sheet, for an organiser and for a leader who is none (ticket 31)
    h56_lead(c, t, a)
    for who, names in ((c.chair, "Bo King, Ann Lee"), (a, "Bo K., Ann Lee")):
        got = h56_lines(h56_done(c.call("GET", f"/trips/{t}/sheet", None, who), f"the sheet for {who}").get("text"))
        lines = [f"Washing up: {names}", "sweeping: " + names.split(", ")[0], "bins: nobody"]
        need(all(line in got for line in lines), f"the sheet for {who} has not the lines {lines}: {got[-6:]}")
        where = [got.index(line) for line in lines]
        kit = [i for i, line in enumerate(got) if line.startswith("Kit:")]
        need(kit and where == [kit[0] + 1, kit[0] + 2, kit[0] + 3], "the duties are not in order straight after the kit on the sheet")

    # the joining note
    h56_put(c, t, a, "Washing up", take=False)
    note = {p.id: h56_lines(h56_done(c.call("GET", f"/trips/{t}/note", None, p), "the note").get("text")) for p in (a, b)}
    need(any(line.lower() == "duties: washing up, sweeping" for line in note[b.id]),
         f"the note of someone with two duties has no line with them in the trip's order: {note[b.id]}")
    need([i for i, line in enumerate(note[b.id]) if line.startswith("Duties:")][0] >
         max(i for i, line in enumerate(note[b.id]) if line.startswith("Meals:")), "the line of the duties is not after the meals")
    need(not any(line.startswith("Duties:") for line in note[a.id]), "the note of someone with no duty has a line for duties")

    # a copy (ticket 33; from 83 on it has to be asked for) and the export
    body = {"starts_at": iso(START + days(14))}
    reply = c.call("POST", f"/trips/{t}/copy", dict(body, **{"with": ["arrangements"]}), c.chair)
    if reply[0] == 400:
        reply = c.call("POST", f"/trips/{t}/copy", body, c.chair)
    copy = h56_done(reply, "copying the trip", 201)["id"]
    need(h56_duties(c, copy) == [("washing up", 2, 2, []), ("sweeping", 1, 1, []), ("bins", 3, 3, [])],
         f"a copy has the duties {h56_duties(c, copy)}, not the same ones with nobody down")
    now = h56_duties(c, t)

    def same(d):
        need(h56_duties(d, t) == now, f"after export and import the duties are {h56_duties(d, t)}, not {now}")
    h56_imported(c, export(c), same)
    h56_imported(c, old_export(), lambda d: need(h56_duties(d, 1) == [], "a trip from an older export has duties"))


@check(56, "b", tags=("wording",))
def t56b_putting_down_and_refusals(c):
    """Who may be put down for what, an organiser doing it for someone (its mail and its log entry)."""
    a, b, d, w, x = c.members("Ann Lee", "Bo King", "Cy Dale", "Wanda Wren", "Xavier Xu")
    t = h56_trip(c, places=3, duties=H56_DUTIES)
    for p in (a, b, d):
        h56_book(c, t, p)
    h56_book(c, t, w, "waiting")
    h56_put(c, t, a, "WASHING UP")
    h56_put(c, t, a, "sweeping", take=True)
    need(h56_doing(c, t, "washing up") == (1, [a.id]) and h56_doing(c, t, "sweeping") == (0, [a.id]),
         "a member did not get the two duties they asked for")
    h56_put(c, t, a, "Sweeping")                 # full, by the caller themselves
    h56_put(c, t, b, "sweeping", take=False)     # not theirs
    need(h56_doing(c, t, "sweeping") == (0, [a.id]), "being put down twice, or taken off a duty of someone else, changed something")
    h56_refused(h56_duty(c, t, b, "sweeping"), 409, "asking for a duty that has all its people")
    for who in (w, x):
        h56_refused(h56_duty(c, t, who, "bins"), 409, f"a duty for {who}, who is not going,")
        h56_refused(h56_duty(c, t, c.chair, "bins", member_id=who.id), 409, f"an organiser putting down {who}, who is not going,")
    h56_refused(h56_duty(c, t, a, "bins", member_id=b.id), 403, "a member putting someone else down")
    h56_refused(h56_duty(c, t, a, "bins", take="no"), 400, "a take that is text")
    h56_refused(h56_duty(c, t, a, "ironing"), 404, "a duty the trip does not have")
    h56_refused(h56_duty(c, 99999, a, "bins"), 404, "a duty on a trip that does not exist")
    need(h56_doing(c, t, "bins") == (3, []), "a refused call put somebody down")

    # an organiser does it for a member: one mail each time, one log entry each time (ticket 31)
    mails = {}
    for take in (True, False):
        mark, log = c.mark(), h56_log(c)
        h56_put(c, t, c.chair, "Bins", member_id=b.id, take=take)
        need(h56_doing(c, t, "bins") == ((2, [b.id]) if take else (3, [])), "an organiser could not put a member down or take them off")
        need(c.wait(lambda: h56_duty_mail(c, mark, b, "bins")),
             "the member an organiser put down or took off got no mail of kind duty with the duty and the trip")
        c.quiet(1)
        need(len(c.since(mark, kind="duty")) == 1, "more than one duty mail went out about one member")
        mails[take] = h56_flat(h56_text(c.since(mark, b, "duty")[0]))
        h56_new_entry(log, h56_log(c), b.email, t, "an organiser's duty for a member")
        mark, log = c.mark(), h56_log(c)
        h56_put(c, t, c.chair, "bins", member_id=b.id, take=take)
        c.quiet(1.5)
        need(not c.since(mark, kind="duty") and len(h56_log(c)) == len(log), "doing it a second time sent a mail or added a log entry")
    need(mails[True] != mails[False], "the duty mail does not say whether the member was put down or taken off")

    h56_put(c, t, a, "sweeping", take=False)
    need(h56_doing(c, t, "sweeping") == (1, []), "a member could not take themselves off a duty")
    off = h56_trip(c, title="Called off", duties=H56_DUTIES)
    h56_book(c, off, a)
    h56_done(c.call("POST", f"/trips/{off}/cancel", {}, c.chair), "cancelling")
    h56_refused(h56_duty(c, off, a, "bins"), 409, "a duty on a cancelled trip")
    c.set_now(START)
    h56_refused(h56_duty(c, t, a, "bins"), 409, "a duty on a trip that has started")


@check(56, "c", tags=("wording",))
def t56c_when_a_duty_ends(c):
    """A smaller list takes people off, with a mail for each duty; whoever stops going is off it (ticket 36)."""
    a, b, d, e, f = c.members("Ann Lee", "Bo King", "Cy Dale", "Edda Eck", "Finn Frost")
    t = h56_trip(c, duties=[{"name": "washing up", "people": 4}, {"name": "sweeping", "people": 2}, {"name": "bins", "people": 2}])
    for p in (a, b, d, e, f):
        h56_book(c, t, p)
    for p in (b, a, d):
        h56_put(c, t, p, "washing up")
    h56_put(c, t, a, "sweeping")
    h56_put(c, t, e, "bins")
    mark = c.mark()
    h56_patch(c, t, duties=[{"name": "bins", "people": 3}, {"name": "washing up", "people": 1}])
    want = [("bins", 3, 2, [e.id]), ("washing up", 1, 0, [b.id])]
    need(h56_duties(c, t) == want, f"after a smaller list the duties are {h56_duties(c, t)}, not {want}")
    need(c.wait(lambda: h56_duty_mail(c, mark, a, "washing up") and h56_duty_mail(c, mark, a, "sweeping")
                and h56_duty_mail(c, mark, d, "washing up")),
         "somebody taken off a duty by a PATCH got no duty mail naming it")
    c.quiet(1.5)
    counts = {p.name: len(c.since(mark, p, "duty")) for p in (a, b, d, e)}
    need(counts == {"Ann Lee": 2, "Bo King": 0, "Cy Dale": 1, "Edda Eck": 0},
         f"after the PATCH the duty mails are {counts}: one for each duty somebody was taken off, none for the others")

    # everyone who stops going, however it comes about, is off their duties at once
    h56_patch(c, t, duties=[{"name": "bins", "people": 5}])
    for p in (a, b, d, f):
        h56_put(c, t, p, "bins")
    need(h56_doing(c, t, "bins") == (0, [e.id, a.id, b.id, d.id, f.id]), "five people could not be put down for a duty for five")
    other = h56_trip(c, starts=START + days(30), title="Later walk")
    h56_done(c.call("POST", f"/trips/{t}/transfer", {"to": other}, a), "changing to another trip")
    need(h56_doing(c, t, "bins") == (1, [e.id, b.id, d.id, f.id]), "somebody who changed to another trip still has their duty")
    h56_leave(c, b)
    need(h56_doing(c, t, "bins") == (2, [e.id, d.id, f.id]), "somebody who left the club still has their duty")
    c.set_now(H56_LATE)
    h56_done(c.dropout(t, d), "dropping out")
    h56_done(c.dropout(t, c.chair, member_id=f.id), "an organiser's drop-out")
    need(h56_doing(c, t, "bins") == (4, [e.id]), "somebody who dropped out in the last hours still has their duty")
    h56_book(c, t, d)
    need(h56_doing(c, t, "bins") == (4, [e.id]), "somebody who signed up again has the duty they lost")


@check(56, "r")
def t56r_kit_and_seats_are_free_again(c):
    """Ticket 36: whoever stops going frees their kit and their seats at once. Dropped out in the last 24
    hours, so that it holds after ticket 85 too. The trip has a duty, only to show that 56 is built."""
    a, b = c.members("Ann Lee", "Bo King")
    t = h56_trip(c, duties=H56_DUTIES, kit=[{"name": "helmet", "count": 3}])
    need(len(h56_duties(c, t)) == 3, "the trip has not its three duties")
    h56_book(c, t, a, guest_name="Tom Thorn")
    h56_book(c, t, b)
    car = h56_car(c, t, b)
    h56_ride(c, t, car, a)
    h56_take_kit(c, t, a, 2)
    need(h56_kit_free(c, t) == 1 and h56_cars(c, t) == [(b.id, 1, [(a.id, 2)])], "a member with a guest has not two helmets and two seats")
    c.set_now(H56_LATE)
    h56_done(c.dropout(t, c.chair, member_id=a.id), "an organiser's drop-out")
    need(h56_kit_free(c, t) == 3, f"after the drop-out {h56_kit_free(c, t)} helmets are free, not 3")
    need(h56_cars(c, t) == [(b.id, 3, [])], f"after the drop-out the cars are {h56_cars(c, t)}: the two seats are not free")


@check(56, "s", until=74)
def t56s_cancel_and_restore_keeps_everything(c):
    """Ticket 36: cancelling is not leaving; a restored trip has its leader, kit and riders back, and by the
    same rule its duties. Reversed by ticket 74."""
    a, b = c.members("Ann Lee", "Bo King")
    t = h56_trip(c, duties=H56_DUTIES, kit=[{"name": "helmet", "count": 3}])
    h56_book(c, t, a)
    h56_book(c, t, b)
    h56_put(c, t, a, "bins")
    h56_lead(c, t, a)
    h56_ride(c, t, h56_car(c, t, b), a)
    h56_take_kit(c, t, a, 1)
    for call in ("cancel", "restore"):
        h56_done(c.call("POST", f"/trips/{t}/{call}", {}, c.chair), call)
    need(c.view(t).get("leader_id") == a.id, "a restored trip has not the leader it had")
    need(h56_kit_takers(c, t) == [(a.id, 1)] and h56_kit_free(c, t) == 2, "on a restored trip the kit people had is gone")
    need(h56_cars(c, t) == [(b.id, 2, [(a.id, 1)])], f"on a restored trip the cars are {h56_cars(c, t)}")
    need(h56_doing(c, t, "bins") == (2, [a.id]), "on a restored trip the duty somebody had is gone")


# --------------------------------------------------------------------------- 57 the year's accounts
def h57_accounts(c, year=None, who=None):
    q = "" if year is None else f"?year={year}"
    j = h56_done(c.call("GET", "/accounts" + q, None, who or c.chair), f"GET /accounts{q}")
    need(isinstance(j.get("trips"), list) and all(isinstance(r, dict) for r in j["trips"]), "GET /accounts has no list `trips`")
    return j


def h57_people(j):
    rows = j.get("members")
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "GET /accounts has no list `members`")
    return [(r.get("member_id"), r.get("name"), r.get("to_pay_pence"), r.get("to_get_pence")) for r in rows]


def h57_unpaid(j):
    """The trips' settled and unpaid_pence by id, and the total."""
    return {r.get("id"): (r.get("settled"), r.get("unpaid_pence", "missing")) for r in j["trips"]}, j.get("unpaid_pence")


def h57_mine(c, who):
    j = h56_done(c.call("GET", "/me/accounts", None, who), "GET /me/accounts")
    out = []
    for key, name in (("pays", "to_name"), ("gets", "from_name")):
        need(isinstance(j.get(key), list), f"GET /me/accounts has no list `{key}`")
        out.append([(r.get("trip_id"), r.get("title"), r.get("amount_pence"), r.get("pay_by", "missing"), r.get(name))
                    for r in j[key]])
    return tuple(out)


@check(57, "a", config={"timezone": "Asia/Bishkek"}, now=at(2026, 12, 31, 19))
def t57a_the_trips_of_a_year(c):
    """Which trips are in a year, by the club's own calendar whoever asks, and what is said of each."""
    a, b, w = c.members("Ann Lee", "Bo King", "Wanda Wren")
    ok(c.call("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, c.chair))    # still 2026 there, and always later
    last = h56_trip(c, places=2, starts=at(2027, 12, 31, 17), title="Last walk")
    after = h56_trip(c, starts=at(2027, 12, 31, 18, 30), title="Night walk")   # 1 January 2028 in Bishkek
    off = h56_trip(c, starts=at(2027, 6, 5, 8), title="Called off")
    first = h56_trip(c, places=3, starts=at(2026, 12, 31, 20), title="First walk")   # 1 January 2027 in Bishkek
    h56_trip(c, starts=at(2027, 7, 1, 8), title="Cost nothing")
    h56_book(c, first, a, guest_name="Tom Thorn")
    h56_book(c, first, b)
    h56_book(c, first, w, "waiting")
    for p in (a, b):
        h56_book(c, last, p)
    h56_book(c, after, a)
    h56_cost(c, first, "7.00", a, category="travel")
    h56_cost(c, first, "3.00", b)
    h56_cost(c, last, "10.01", a, category="travel")
    h56_cost(c, off, "5.00", c.chair, category="food")
    h56_cost(c, after, "80.00", a, category="beds")
    h56_done(c.call("POST", f"/trips/{off}/cancel", {}, c.chair), "cancelling")

    j = h57_accounts(c, 2027)
    keys = ("id", "title", "date", "cancelled", "total_pence", "category_totals_pence", "people", "per_person_pence", "settled",
            "unpaid_pence")
    got = [tuple(r.get(k, "missing") for k in keys) for r in j["trips"]]
    # 1000 for three people is 333.33 each; 1001 for two is 500.5, an exact half going down (ticket 05)
    want = [(first, "First walk", "2027-01-01", False, 1000, {"travel": 700, "uncategorised": 300}, 3, 333, False, None),
            (off, "Called off", "2027-06-05", True, 500, {"food": 500}, 0, None, False, None),
            (last, "Last walk", "2027-12-31", False, 1001, {"travel": 1001}, 2, 500, False, None)]
    need([g[0] for g in got] == [x[0] for x in want], f"the trips of 2027 are {[g[1] for g in got]}, not {[x[1] for x in want]}")
    for g, x in zip(got, want):
        for k, gv, xv in zip(keys, g, x):
            need(gv == xv, f"{x[1]} has {k} {gv!r} in the accounts, not {xv!r}")
    need(str(j.get("year")) == "2027" and j.get("total_pence") == 2501 and j.get("unpaid_pence") == 0,
         f"the year is {j.get('year')!r}, its total {j.get('total_pence')!r} and what is unpaid {j.get('unpaid_pence')!r}")
    need(j.get("category_totals_pence") == {"travel": 1701, "uncategorised": 300, "food": 500},
         f"the categories of the year add up to {j.get('category_totals_pence')}")
    need([r.get("id") for r in h57_accounts(c)["trips"]] == [first, off, last], "without a year it is not the present year where the club is")
    need([r.get("id") for r in h57_accounts(c, 2028)["trips"]] == [after], "a trip on 1 January by the club's clock is not in that year")
    empty = h57_accounts(c, 2026)
    need((empty["trips"], empty.get("total_pence"), empty.get("category_totals_pence"), empty.get("members")) == ([], 0, {}, []),
         f"a year with nothing in it is shown as {empty}")
    for bad in ("27", "20271", "next", "2.27", "-202"):
        h56_refused(c.call("GET", f"/accounts?year={bad}", None, c.chair), 400, f"GET /accounts?year={bad}")
    h56_refused(c.call("GET", "/accounts?year=2027", None, a), 403, "GET /accounts by a member")


@check(57, "b")
def t57b_who_still_has_to_pay(c):
    """unpaid_pence and members: not set off, a former member too, paid at once gone, reopened out."""
    a, b, d = c.members("Ann Lee", "Bo King", "Cy Dale")
    t1, t2 = h56_trip(c, title="Hut weekend"), h56_trip(c, starts=START + days(1), title="Day walk")
    t3 = h56_trip(c, starts=START + days(2), title="Not settled")
    for p in (a, b, d):
        h56_book(c, t1, p)
    for t in (t2, t3):
        h56_book(c, t, a)
        h56_book(c, t, b)
    h56_cost(c, t1, "15.00", a)
    h56_cost(c, t2, "6.00", b)
    h56_cost(c, t3, "9.00", b)
    need(h57_unpaid(h57_accounts(c, 2027)) == ({t1: (False, None), t2: (False, None), t3: (False, None)}, 0),
         "before anything is settled there is something unpaid, or unpaid_pence is not null on a trip")
    c.set_now(START + days(3))
    h56_settle(c, t1)
    h56_settle(c, t2)
    h56_leave(c, d)

    def expect(trips, total, people, when):
        j = h57_accounts(c, 2027)
        need(h57_unpaid(j) == (dict(trips, **{}), total), f"{when} settled and unpaid are {h57_unpaid(j)}, not {(trips, total)}")
        need(h57_people(j) == people, f"{when} members is {h57_people(j)}, not {people}")
    A, B, D = (a.id, a.name), (b.id, b.name), (d.id, d.name)
    expect({t1: (True, 1000), t2: (True, 300), t3: (False, None)}, 1300,
           [(*A, 300, 1000), (*B, 500, 300), (*D, 500, 0)], "with two trips settled")
    h56_mark_paid(c, t1, d, a)
    expect({t1: (True, 500), t2: (True, 300), t3: (False, None)}, 800,
           [(*A, 300, 500), (*B, 500, 300)], "after a payment was marked paid")
    h56_done(c.call("POST", f"/trips/{t2}/reopen", {}, c.chair), "reopening the costs")
    expect({t1: (True, 500), t2: (False, None), t3: (False, None)}, 500,
           [(*A, 0, 500), (*B, 500, 0)], "after one trip's costs were reopened")
    h56_settle(c, t2)
    expect({t1: (True, 500), t2: (True, 300), t3: (False, None)}, 800,
           [(*A, 300, 500), (*B, 500, 300)], "after they were settled again")
    h56_mark_paid(c, t1, b, a)
    h56_mark_paid(c, t2, a, b)
    expect({t1: (True, 0), t2: (True, 0), t3: (False, None)}, 0, [], "with everything paid")
    need(h57_accounts(c, 2027).get("total_pence") == 3000, "paying changed the total of the year")


@check(57, "c", now=at(2026, 12, 1, 12))
def t57c_my_own_accounts(c):
    """GET /me/accounts: my payments of every year, by trip start, names as I may see them (ticket 06)."""
    a, b, d, x = c.members("Ann Lee", "Bo King", "Cy Dale", "Xavier Xu")
    olive = c.member("Olive Oak", organiser=True)
    t1 = h56_trip(c, starts=at(2026, 12, 20, 10), title="Old walk")
    t2 = h56_trip(c, starts=at(2027, 1, 5, 10), title="New walk")
    t3 = h56_trip(c, starts=at(2027, 1, 6, 10), title="Hut weekend")
    t4 = h56_trip(c, starts=at(2027, 1, 7, 10), title="Not settled")
    for t, payer, other, amount in ((t2, d, a, "6.00"), (t1, b, a, "10.00"), (t3, a, olive, "8.00"), (t4, b, a, "4.00")):
        h56_book(c, t, a)
        h56_book(c, t, payer if other is a else other)
        h56_cost(c, t, amount, payer)
    need(h57_mine(c, a) == ([], []), "somebody has payments on trips that are not settled")
    c.set_now(at(2027, 1, 8, 12))
    h56_settle(c, t3)
    h56_settle(c, t2, pay_by="2027-06-01")
    h56_settle(c, t1)
    old = (t1, "Old walk", 500, None, "Bo K.")
    want = ([old, (t2, "New walk", 300, "2027-06-01", "Cy D.")], [(t3, "Hut weekend", 400, None, "Olive O.")])
    need(h57_mine(c, a) == want, f"a member's own accounts are {h57_mine(c, a)}, not {want}")
    need(h57_mine(c, b) == ([], [(t1, "Old walk", 500, None, "Ann L.")]), f"the one to be paid sees {h57_mine(c, b)}")
    need(h57_mine(c, olive) == ([(t3, "Hut weekend", 400, None, "Ann Lee")], []),
         f"an organiser who has to pay sees {h57_mine(c, olive)}, not their own payment with the full name")
    need(h57_mine(c, x) == ([], []), "somebody with no payments has some")
    h56_done(c.call("POST", f"/trips/{t1}/settlement/paid", {"to": b.id}, a), "marking one's own payment")
    need(h57_mine(c, a) == (want[0][1:], want[1]) and h57_mine(c, b) == ([], []), "a payment marked paid is still in somebody's accounts")
    h56_done(c.call("POST", f"/trips/{t2}/reopen", {}, c.chair), "reopening the costs")
    need(h57_mine(c, a) == ([], want[1]) and h57_mine(c, d) == ([], []), "a payment is still there after the costs were reopened")
    h56_settle(c, t2)
    need(h57_mine(c, a)[0] == [(t2, "New walk", 300, None, "Cy D.")], f"settled again without a date, it is {h57_mine(c, a)[0]}")


# ------------------------------------------------------------------------------ 58 drop-out alert
H58_WEEK = {"dropout_alert_days": 7}


def h58_alerts(c, to, name=None, mark=()):
    return [m for m in c.since(mark, to, "dropout_alert") if name is None or name in h56_text(m)]


def h58_one(c, to, name, when, mark=()):
    need(c.wait(lambda: h58_alerts(c, to, name, mark)), f"{to} got no dropout_alert naming {name} {when}")
    need(len(h58_alerts(c, to, name, mark)) == 1, f"{to} got more than one dropout_alert naming {name} {when}")
    return h58_alerts(c, to, name, mark)[0]


@check(58, "a", config=H58_WEEK, now=at(2027, 4, 20, 12))
def t58a_from_when_and_to_whom(c):
    """From midnight in the club's zone until the start; to each contact but the one who did it (ticket 38)."""
    olive = c.member("Olive Oak", organiser=True)
    b, d, e, f, g, h = c.members("Rosa Ruiz", "Bakyt Bek", "Edda Eck", "Finn Frost", "Gil Gray", "Hal Hood")
    # by their own calendars the one who is too early would be in time, and the one in time too early
    for who, zone in ((d, "Asia/Bishkek"), (b, "America/Tegucigalpa"), (olive, "America/Tegucigalpa")):
        ok(c.call("PATCH", "/me", {"timezone": zone}, who))
    both = [c.chair.id, olive.id]
    t = h56_trip(c, starts=H56_MAY)
    full = h56_trip(c, places=1, starts=H56_MAY, title="Small walk")
    for trip in (t, full):
        h56_patch(c, trip, contacts=both)
    for p in (b, d, e, f):
        h56_book(c, t, p)
    h56_book(c, full, g)
    h56_book(c, full, h, "waiting")

    c.set_now(at(2027, 5, 2, 22, 59))            # still 2 May in London, long 3 May in Bishkek
    h56_done(c.dropout(t, d), "dropping out")
    h56_done(c.dropout(full, h), "leaving the waiting list")
    h56_book(c, full, h, "waiting")
    c.quiet(1.5)
    need(not c.since((), kind="dropout_alert"), "a dropout_alert went out before midnight seven days before the trip")
    c.set_now(at(2027, 5, 2, 23))
    h56_done(c.dropout(t, b), "dropping out")
    for contact in (c.chair, olive):
        h58_one(c, contact, b.name, "at midnight, seven days before the trip")
    h56_done(c.dropout(full, h), "leaving the waiting list")
    h56_done(c.call("POST", f"/trips/{full}/cancel", {}, c.chair), "cancelling")
    c.quiet()
    need(len(c.since((), kind="dropout_alert")) == 2,
         "there is a dropout_alert about an earlier drop-out, somebody only waiting, or a cancelled trip")

    # the contact who does it is left out, the other is told
    h56_done(c.dropout(t, c.chair, member_id=e.id), "an organiser's drop-out")
    h58_one(c, olive, e.name, "after the other contact dropped them out")
    c.quiet(1.5)
    need(not h58_alerts(c, c.chair, e.name), "the contact who dropped somebody out was told of it")
    # up again and out again, the last time a minute before the start
    c.set_now(H56_MAY - minutes(1))
    mark = c.mark()
    h56_book(c, t, e)
    h56_done(c.dropout(t, e), "dropping out again")
    for contact in (c.chair, olive):
        h58_one(c, contact, e.name, "after they signed up again and dropped out again", mark)


@check(58, "b", tags=("wording",), config=H58_WEEK, now=at(2027, 4, 20, 12))
def t58b_what_it_says(c):
    """The subject, the name with a guest, and the lines Going, Waiting and Was."""
    a, b, w, d, e, f, g = c.members("Lea Long", "Bo King", "Wanda Wren", "Cy Dale", "Edda Eck", "Finn Frost", "Gil Gray")
    t = h56_trip(c, places=3, starts=H56_MAY, title="Hut weekend",
                 duties=[{"name": "washing up", "people": 1}, {"name": "sweeping", "people": 1}, {"name": "bins", "people": 1}])
    h56_book(c, t, a, guest_name="Tom Thorn")
    h56_book(c, t, b)
    h56_book(c, t, w, "waiting")
    h56_lead(c, t, a)
    h56_meal(c, t, "Soup", cook=a)
    h56_meal(c, t, "Chilli", "2027-05-10", cook=a, shopper=a)
    h56_done(c.call("POST", f"/trips/{t}/cars", {"seats": 2, "from": "the station", "leaves_at": iso(H56_MAY - hours(2))}, a),
             "offering a lift", 201)
    h56_done(h56_duty(c, t, a, "bins"), "taking a duty")
    h56_done(h56_duty(c, t, a, "washing up"), "taking a duty")
    small = h56_trip(c, places=2, starts=H56_MAY, title="Day walk")
    for p in (d, e):
        h56_book(c, small, p)
    for p in (f, g):
        h56_book(c, small, p, "waiting")

    def told(who, title, lines, when):
        m = h58_one(c, c.chair, who.name, when)
        need(who.name in str(m.get("subject")) and title in str(m.get("subject")),
             f"the subject of the dropout_alert is {m.get('subject')!r}, without the member or the trip")
        got = h56_lines(m.get("body"))
        for line in lines:
            need(line in got, f"the dropout_alert {when} has no line '{line}': {got}")
        found = [got.index(line) for line in lines]
        need(found == sorted(found), f"the lines of the dropout_alert {when} are not in order: {got}")
        return h56_flat(m.get("body"))

    c.set_now(at(2027, 5, 5, 12))
    h56_done(c.dropout(t, a), "dropping out")
    body = told(a, "Hut weekend", ["Going: 2 of 3", "Waiting: 0",
                                   "Was: leader, cook (Chilli), shopper (Chilli), cook (Soup), driver, washing up, bins"],
                "about somebody with a guest and every job")
    need("Lea Long + Tom Thorn" in body, "the dropout_alert has not the guest's name after the member's")
    h56_done(c.dropout(small, d), "dropping out")
    body = told(d, "Day walk", ["Going: 2 of 2", "Waiting: 1", "Was: nothing"], "with the place passed on")
    need("Cy Dale +" not in body, "the dropout_alert has a guest for somebody without one")
    c.set_now(H56_MAY - hours(10))                 # places are only offered now
    h56_done(c.dropout(small, e), "dropping out")
    told(e, "Day walk", ["Going: 1 of 2", "Waiting: 1", "Was: nothing"], "in the last hours")


@check(58, "c", start=False, now=at(2027, 4, 20, 12))
def t58c_setting_and_every_way_out(c):
    """The setting and its bad values; by changing trips, by leaving the club; not for a guest alone."""
    path = c.data / "config.json"
    for bad in (0, -1, "7", 2.5, True):
        path.write_text(json.dumps({"dropout_alert_days": bad}))
        need(not c.start(wait=10), f"the server started with dropout_alert_days {bad!r}")
        out = c.output().strip()
        need(out and "Traceback" not in out and len(out.splitlines()) == 1,
             f"dropout_alert_days {bad!r} did not stop the server with one plain line")
    path.write_text(json.dumps({"dropout_alert_days": None}))
    c.up()
    olive = c.member("Olive Oak", organiser=True)
    a, b, d, e, f, g, w = c.members("Ann Lee", "Bo King", "Cy Dale", "Edda Eck", "Finn Frost", "Gina Gale", "Wanda Wren")
    t = h56_trip(c, starts=H56_MAY)
    small = h56_trip(c, places=2, starts=H56_MAY, title="Small walk")
    later = h56_trip(c, starts=H56_MAY + days(60), title="Later walk")
    for trip in (t, small):
        h56_patch(c, trip, contacts=[c.chair.id, olive.id])
    for p in (a, b, d):
        h56_book(c, t, p)
    for p in (e, f):
        h56_book(c, small, p)
    h56_book(c, small, g, "waiting", guest_name="Gus Gale")
    c.set_now(at(2027, 5, 5, 12))
    h56_done(c.dropout(t, a), "dropping out")
    c.quiet(1.5)
    need(not c.since((), kind="dropout_alert"), "a dropout_alert went out with the setting null")
    path.write_text(json.dumps(H58_WEEK))
    c.restart()

    mark = c.mark()
    h56_done(c.call("POST", f"/trips/{t}/transfer", {"to": later}, b), "changing to another trip")
    for contact in (c.chair, olive):
        need("Ridge walk" in h56_text(h58_one(c, contact, b.name, "after they changed to another trip")),
             "the dropout_alert about somebody who changed trips does not name the trip they left")
    h56_leave(c, d)
    h58_one(c, olive, d.name, "after they left the club")
    # one place free and a pair waiting: she comes without her guest, and nobody has dropped out by that
    h56_done(c.dropout(small, e), "dropping out")
    h58_one(c, olive, e.name, "after they dropped out")
    h56_done(c.accept(small, g), "accepting the place that is held")
    need(c.going(small) == [f.id, g.id] and c.view(small).get("places_taken") == 2, "the member did not come without her guest")
    c.quiet()
    need(not h58_alerts(c, olive, a.name), "somebody who dropped out while the setting was null was told about later")
    need(len(c.since(mark, olive, "dropout_alert")) == 3, "a guest who stayed behind, or somebody else, caused a dropout_alert")


@check(58, "r", until=87, config=H58_WEEK, now=at(2027, 4, 20, 12))
def t58r_the_sender_gets_no_copy(c):
    """Ticket 38: nobody is mailed about what they have just done, so the sender of a message has none.
    Reversed by ticket 87. The drop-out at the start only shows that 58 is built."""
    a, b, d = c.members("Ann Lee", "Bo King", "Cy Dale")
    t = h56_trip(c, starts=H56_MAY)
    for p in (c.chair, a, b, d):
        h56_book(c, t, p)
    c.set_now(at(2027, 5, 5, 12))
    h56_done(c.dropout(t, d), "dropping out")
    h58_one(c, c.chair, d.name, "five days before the trip")
    h56_done(c.call("POST", f"/trips/{t}/messages", {"text": "Bring gaiters.", "to": "going"}, c.chair), "sending a message", 201)
    need(c.wait(lambda: all(c.since((), p, "message") for p in (a, b))), "somebody going did not get the message")
    c.quiet(2)
    need(not c.since((), c.chair, "message"), "the sender of a message, who is going, got it too")
    need(len(c.since((), kind="message")) == 2, "the message did not go once to each of the others and to nobody else")


@check(58, "s", config=dict(H58_WEEK, club_contact="desk@club.example"), now=at(2027, 4, 20, 12))
def t58s_older_kinds_and_no_contact_left(c):
    """The rule of 38 is about kinds from 38 on: a contact who drops out a cook still gets meal_cook_gone.
    Ticket 08: with no contact left who is an organiser, a mail to the contacts goes to the club contact."""
    pete = c.member("Pete Pine", organiser=True)
    a, b = c.members("Ann Lee", "Bo King")
    alone = h56_trip(c, starts=H56_MAY, title="Nobody in charge")
    h56_patch(c, alone, contacts=[pete.id])
    h56_leave(c, pete)
    h56_book(c, alone, a)
    t = h56_trip(c, starts=H56_MAY)
    h56_book(c, t, b)
    h56_meal(c, t, "Chilli", cook=b)
    c.set_now(at(2027, 5, 5, 12))
    h56_done(c.dropout(alone, a), "dropping out")
    h58_one(c, "desk@club.example", a.name, "from a trip with no contact left")
    c.quiet(1)
    need(not h58_alerts(c, c.chair, a.name) and not h58_alerts(c, pete, a.name),
         "with no contact left the dropout_alert went to somebody besides the club contact")
    mark = c.mark()
    h56_done(c.dropout(t, c.chair, member_id=b.id), "an organiser's drop-out")
    need(c.wait(lambda: c.since(mark, c.chair, "meal_cook_gone")), "the contact who dropped out a meal's cook got no meal_cook_gone")
    need(not h58_alerts(c, c.chair, b.name), "the contact who dropped somebody out got a dropout_alert")


# ------------------------------------------------------------------------- 59 the same person twice
def h59_merge(c, double, stays, who=None):
    return c.call("POST", f"/members/{double.id}/merge", {"into": stays.id}, who or c.chair)


def h59_merged(c, double, stays):
    h56_done(h59_merge(c, double, stays), "POST /members/{id}/merge")


def h59_me(c, who):
    return ok(c.call("GET", "/me", None, who), 200)


@check(59, "a", config={"dropout_alert_days": 30})
def t59a_bookings(c):
    """Bookings with their place in the order, guest and jobs; one of two let go; and no mail to either."""
    a, b, w = c.members("Ann Lee", "Bo King", "Wes Wood")
    jo, dbl = c.member("Jo Marsh"), c.member("Joanna Marsh", email="jm@work.example")
    kit = [{"name": "helmet", "count": 4}]
    past = h56_trip(c, starts=at(2027, 1, 11, 10), title="Past walk")
    h56_book(c, past, dbl)
    only = h56_trip(c, title="Only the double", kit=kit, duties=[{"name": "bins", "people": 1}])
    h56_book(c, only, a)
    h56_book(c, only, dbl, guest_name="Gus Gale", guest_diet="vegan")
    h56_book(c, only, b)
    h56_lead(c, only, dbl)
    soup = h56_meal(c, only, "Soup", cook=dbl)
    h56_take_kit(c, only, dbl, 2)
    h56_ride(c, only, h56_car(c, only, b), dbl)
    h56_done(h56_duty(c, only, dbl, "bins"), "taking a duty")
    both = h56_trip(c, places=2, title="Both going", kit=kit)
    for p in (dbl, jo):
        h56_book(c, both, p)
    h56_book(c, both, w, "waiting")
    h56_take_kit(c, both, dbl, 1)
    mixed = h56_trip(c, places=2, title="One going one waiting")
    for p, st in ((dbl, "going"), (a, "going"), (b, "waiting"), (jo, "waiting"), (w, "waiting")):
        h56_book(c, mixed, p, st)
    queue = h56_trip(c, places=1, title="Both waiting")
    for p, st in ((a, "going"), (dbl, "waiting"), (b, "waiting"), (jo, "waiting")):
        h56_book(c, queue, p, st)
    c.set_now(at(2027, 1, 12, 12))
    c.quiet(1)
    members = ok(c.call("GET", "/stats", None, c.chair), 200).get("members")
    for p in (jo, dbl):
        c.login(p)
    mark = c.mark()
    h59_merged(c, dbl, jo)

    v = c.view(only)
    need([e.get("member_id") for e in v["going"]] == [a.id, jo.id, b.id], "the double's booking is not in its place in the order")
    need(v.get("places_taken") == 4 and v["going"][1].get("guest_diet") == "vegan", "the double's guest did not stay with the booking")
    need(v["going"][1].get("name") == jo.name, "the booking has not the name of the one who stays")
    need(v.get("leader_id") == jo.id and h56_meal_job(c, only, soup, "cook") == jo.id, "the double's jobs as leader and cook are not theirs")
    need(h56_kit_takers(c, only) == [(jo.id, 2)] and h56_cars(c, only)[0][2] == [(jo.id, 2)], "the double's kit and seats are not theirs")
    need(h56_doing(c, only, "bins") == (0, [jo.id]), "the double's duty is not theirs")
    need(c.going(both) == [jo.id, w.id] and c.waiting(both) == [], f"where both were going, {c.going(both)} are: a place was not passed on")
    need(h56_kit_takers(c, both) == [] and h56_kit_free(c, both) == 4, "what the booking that was let go had is not free")
    need(c.going(mixed) == [jo.id, a.id] and c.waiting(mixed) == [b.id, w.id],
         f"with one going and one waiting, {c.going(mixed)} go and {c.waiting(mixed)} wait: the booking that is going should stay")
    need(c.going(queue) == [a.id] and c.waiting(queue) == [b.id, jo.id],
         f"with both waiting, {c.waiting(queue)} wait: the place of the one who stays should count")
    need([e.get("id") for e in h56_history(c, jo).get("trips") or []] == [past], "a past trip of the double is not in the history of the one who stays")
    need(ok(c.call("GET", "/stats", None, c.chair), 200).get("members") == members - 1, "the club has not one member less")
    need(c.wait(lambda: c.since(mark, w, "moved")), "somebody who moved up from the waiting list was not told")
    c.quiet(2)
    for p in (jo, dbl):
        need(not c.since(mark, p), f"the merge sent {p} a mail of kind {[m.get('kind') for m in c.since(mark, p)]}")
    need(not c.since(mark, kind="dropout_alert"), "the merge sent a dropout_alert")
    need(not c.since(mark, kind="leader_gone") and not c.since(mark, kind="meal_cook_gone"),
         "the contacts were told that a leader or cook is gone who is still there")


@check(59, "b")
def t59b_details_login_and_refusals(c):
    """Whose details stay, the double's address and session, the log, and what is refused."""
    olive = c.member("Olive Oak", organiser=True)
    dbl = c.member("Joanna Marsh", organiser=True, email="jm@work.example")
    ken, ken2, x, gone = c.members("Ken Kerr", "Kenneth Kerr", "Xavier Xu", "Greta Gone")
    jo = Person("Jo Marsh", "jo@members.example", "")
    jo.id = h56_done(c.call("POST", "/members", {"email": jo.email, "name": jo.name, "phone": "", "organiser": False}, c.chair),
                     "adding a member", 201)["id"]
    h56_leave(c, gone)

    def tell(p, known, zone, ring, diet):
        ok(c.call("PATCH", "/me", {"known_as": known, "timezone": zone}, p))
        ok(c.call("PUT", "/me/emergency", ring, p))
        ok(c.call("PUT", "/diet", {"diet": diet}, p))
    ring1, ring2 = {"name": "Rob Marsh", "phone": "01234 555111"}, {"name": "Kay Kerr", "phone": "01234 555222"}
    tell(dbl, "Jojo", "Asia/Bishkek", ring1, "vegan")
    tell(ken, "Kenny", "America/Tegucigalpa", ring2, "vegetarian")
    tell(ken2, "Kent", "Asia/Bishkek", ring1, "vegan")

    for body, why in (({}, "no into"), ({"into": "jo"}, "an into that is text"), ({"into": dbl.id}, "an into that is the same member")):
        h56_refused(c.call("POST", f"/members/{dbl.id}/merge", body, c.chair), 400, f"a merge with {why}")
    h56_refused(h59_merge(c, olive, jo, olive), 409, "a merge by the double themselves")
    h56_refused(h59_merge(c, dbl, jo, x), 403, "a merge by a member")
    for one, other, why in ((dbl, gone, "into somebody removed"), (gone, jo, "of somebody removed"),
                            (Person("", "", "", 99999), jo, "of nobody"), (dbl, Person("", "", "", 99999), "into nobody")):
        h56_refused(h59_merge(c, one, other), 404, f"a merge {why}")
    need(h59_me(c, dbl).get("id") == dbl.id, "a refused merge took the double away")

    link = c.token_for(dbl)
    session, log = dbl.session, h56_log(c)
    h59_merged(c, dbl, jo)
    h56_new_entry(log, h56_log(c), jo.email, None, "a merge")
    me = h59_me(c, jo)
    need((me.get("id"), me.get("name"), str(me.get("email")).lower(), me.get("organiser")) == (jo.id, jo.name, jo.email, False),
         f"the one who stays has not kept their own details: {me}")
    got = tuple(me.get(k) for k in ("phone", "known_as", "timezone")) + ((me.get("emergency") or {}).get("name"),)
    need(got == (dbl.phone, "Jojo", "Asia/Bishkek", "Rob Marsh"), f"what they had not, they did not take from the double: {got}")
    need(ok(c.call("GET", "/diet", None, jo), 200).get("diet") == "vegan", "they did not take over what the double eats")
    h59_merged(c, ken2, ken)
    me = h59_me(c, ken)
    got = tuple(me.get(k) for k in ("phone", "known_as", "timezone")) + ((me.get("emergency") or {}).get("name"),)
    need(got == (ken.phone, "Kenny", "America/Tegucigalpa", "Kay Kerr")
         and ok(c.call("GET", "/diet", None, ken), 200).get("diet") == "vegetarian",
         f"the one who stays lost details of their own to the double's: {got}")

    # the double's session, a link mailed before, a new link, and the address itself
    need(c.call("GET", "/me", None, None, {"Authorization": "Bearer " + session})[0] == 401, "somebody logged in as the double still is")
    need(400 <= c.call("POST", "/login", {"token": link})[0] < 500, "a link sent to the double's address still logs in")
    mark = c.mark()
    c.call("POST", "/login/request", {"email": dbl.email})
    c.quiet(2)
    need(not c.since(mark, dbl, "login"), "the double's address can still ask for a login link")
    h56_refused(h59_merge(c, dbl, jo), 404, "merging the double a second time")
    c.set_now(T0 + hours(2))                       # at most three links an hour go to one address
    fresh = c.member("Judy Moss", email=dbl.email)
    need(fresh.id not in (dbl.id, jo.id) and h59_me(c, fresh).get("name") == "Judy Moss", "the double's address cannot be given to a new member")
    need(h59_me(c, jo).get("email") == jo.email, "giving out the address again changed the one who stays")


@check(59, "c")
def t59c_money(c):
    """Settled accounts, percents, shared_by, who paid, and deposits."""
    a, b = c.members("Ann Lee", "Bo King")
    jo, dbl = c.member("Jo Marsh"), c.member("Joanna Marsh", email="jm@work.example")
    everyone = (a, b, jo, dbl)
    s1, s2 = h56_trip(c, title="First"), h56_trip(c, title="Second")
    t = h56_trip(c, starts=START + days(30), title="To come", deposit="20.00")
    for trip in (s1, s2, t):
        for p in everyone:
            h56_book(c, trip, p)
    owed = lambda p: [{"member_id": p.id, "percent": 100}]  # noqa: E731
    h56_cost(c, s1, "10.00", dbl, split=owed(jo))
    h56_cost(c, s1, "8.00", a, split=owed(b))
    h56_cost(c, s2, "6.00", a, split=owed(dbl))
    h56_cost(c, s2, "5.00", b, split=owed(jo))
    part = h56_cost(c, t, "10.00", dbl, split=[{"member_id": jo.id, "percent": 30}, {"member_id": a.id, "percent": 45},
                                               {"member_id": dbl.id, "percent": 25}])
    some = h56_cost(c, t, "9.00", a, shared_by=[dbl.id, jo.id, a.id])
    for who, holder in ((dbl, a), (b, dbl)):
        h56_done(c.call("POST", f"/trips/{t}/deposits", {"member_id": who.id, "held_by": holder.id}, c.chair), "recording a deposit")
    c.set_now(START + hours(6))
    h56_settle(c, s1)
    h56_settle(c, s2)
    h56_mark_paid(c, s2, dbl, a)

    def pays(trip):
        """Added up by payer, payee and paid, so that one payment or two for the same makes no difference."""
        out = {}
        for p in h56_settlement(c, trip).get("payments") or []:
            k = (p.get("from"), p.get("to"), p.get("paid"))
            out[k] = out.get(k, 0) + p.get("amount_pence")
        return out
    need(pays(s1) == {(jo.id, dbl.id, False): 1000, (b.id, a.id, False): 800}
         and pays(s2) == {(dbl.id, a.id, True): 600, (jo.id, b.id, False): 500}, "the accounts could not be set up")
    h59_merged(c, dbl, jo)

    need(pays(s1) == {(b.id, a.id, False): 800}, f"the payment between the two is not gone, or another one changed: {pays(s1)}")
    need(pays(s2) == {(jo.id, a.id, True): 600, (jo.id, b.id, False): 500}, f"their other payments did not stay as they were: {pays(s2)}")
    for trip, want in ((s1, (1000, 1000, 0)), (s2, (1100, 0, -1100))):
        st = h56_settlement(c, trip)
        shares = [s for s in st.get("shares") or [] if s.get("member_id") in (jo.id, dbl.id)]
        got = [(s.get("member_id"), s.get("owes_pence"), s.get("paid_pence"), s.get("balance_pence")) for s in shares]
        need(got == [(jo.id, *want)], f"the two entries in the settled shares became {got}, not one with {want}")
        need(st.get("settled", True) is True, "the accounts are no longer settled")

    rows = {r.get("id"): r for r in ok(c.call("GET", f"/trips/{t}/costs", None, c.chair), 200).get("costs") or []}
    got = {(x.get("member_id"), x.get("percent")) for x in rows[part].get("split") or []}
    need(got == {(jo.id, 55), (a.id, 45)} and len(rows[part]["split"]) == 2, f"a split that named both is now {rows[part].get('split')}")
    need(sorted(rows[some].get("shared_by") or []) == sorted([jo.id, a.id]), f"a shared_by that named both is now {rows[some].get('shared_by')}")
    need(rows[part].get("paid_by") == jo.id, "a cost the double paid is not paid by the one who stays")
    deps = {r.get("member_id"): (r.get("paid_pence"), r.get("held_by"))
            for r in ok(c.call("GET", f"/trips/{t}/deposits", None, c.chair), 200).get("deposits") or []}
    need(deps == {a.id: (0, None), b.id: (2000, jo.id), jo.id: (2000, a.id)}, f"after the merge the deposits are {deps}")
    # owed: Jo 550 and 450 of the two costs; paid: 1000 and their deposit, less the one they hold
    share = next((s for s in h56_settlement(c, t).get("shares") or [] if s.get("member_id") == jo.id), {})
    need((share.get("owes_pence"), share.get("paid_pence")) == (1000, 1000), f"on the trip to come their share is {share}")


@check(59, "r")
def t59r_restored_as_booked(c):
    """Ticket 20: a restored trip has everyone booked as before, in the same order, with one mail each."""
    a, b = c.members("Ann Lee", "Bo King")
    jo, dbl = c.member("Jo Marsh"), c.member("Joanna Marsh", email="jm@work.example")
    t = h56_trip(c, places=3)
    w = c.member("Wes Wood")
    for p in (a, dbl, b):
        h56_book(c, t, p)
    h56_book(c, t, w, "waiting")
    h56_done(c.call("POST", f"/trips/{t}/cancel", {}, c.chair), "cancelling")
    h59_merged(c, dbl, jo)
    mark = c.mark()
    h56_done(c.call("POST", f"/trips/{t}/restore", {}, c.chair), "restoring")
    need(c.going(t) == [a.id, jo.id, b.id] and c.waiting(t) == [w.id],
         f"after a merge while it was cancelled, the restored trip has {c.going(t)} going and {c.waiting(t)} waiting")
    need(c.wait(lambda: all(c.since(mark, p, "reopened") for p in (a, jo, b, w))), "somebody booked got no reopened mail")
    c.quiet(2)
    need(all(len(c.since(mark, p, "reopened")) == 1 for p in (a, jo, b, w)) and not c.since(mark, dbl),
         "the reopened mail did not go once to each, or went to the double")


@check(59, "s")
def t59s_nobody_told_twice(c):
    """Ticket 12: nobody is reminded twice for one trip. Ticket 24: pay_late once for a settlement."""
    a = c.member("Ann Lee")
    jo, dbl = c.member("Jo Marsh"), c.member("Joanna Marsh", email="jm@work.example")
    jo2, dbl2 = c.member("Ida Iles"), c.member("Idina Iles", email="ii@work.example")
    t = h56_trip(c)
    for p in (a, dbl, dbl2):
        h56_book(c, t, p)
    h56_cost(c, t, "9.00", a)
    c.set_now(REMIND + minutes(1))
    need(c.wait(lambda: c.reminders(dbl) and c.reminders(dbl2)), "the reminder did not come two days before")
    h59_merged(c, dbl, jo)
    need(c.going(t) == [a.id, jo.id, dbl2.id], "the double's booking is not that of the one who stays")
    for moment in (START - hours(24) + minutes(1), START - hours(1)):
        c.set_now(moment)
        c.quiet(2)
    need(not c.reminders(jo), "the one who stays was reminded of a trip the double had been reminded of")

    c.set_now(START + hours(6))
    h56_settle(c, t, pay_by="2027-02-01")
    c.set_now(at(2027, 2, 2, 0, 1))
    need(c.wait(lambda: c.since((), dbl2, "pay_late") and c.since((), jo, "pay_late")), "pay_late did not come when the date was over")
    told = lambda: len(c.since((), kind="pay_late_contacts"))  # noqa: E731
    need(c.wait(lambda: told() == 2), "the contacts were not told of two late payments")
    h59_merged(c, dbl2, jo2)
    c.set_now(at(2027, 2, 4, 12))
    c.quiet()
    need(any(p.get("from") == jo2.id for p in h56_settlement(c, t).get("payments") or []), "the double's payment is not theirs")
    need(not c.since((), jo2, "pay_late") and told() == 2, "a late payment was written about again after the merge")


# ------------------------------------------------------------------------ 60 forget a former member
H60_GONE = "Former member"


def h60_forget(c, who, by=None):
    return c.call("POST", f"/members/{who.id}/forget", {}, by or c.chair)


def h60_forgotten(c, who, by=None):
    h56_done(h60_forget(c, who, by), "POST /members/{id}/forget")


@check(60, "a")
def t60a_when_it_is_refused(c):
    """Only for somebody who has left; not while money is open; never the first organiser."""
    olive = c.member("Olive Oak", organiser=True)
    a, b, d, e, x = c.members("Ann Lee", "Bo King", "Cy Dale", "Edda Eck", "Xavier Xu")
    dbl = c.member("Xaver Xu", email="xx@work.example")
    t = h56_trip(c, title="Hut weekend")
    for p in (a, b):
        h56_book(c, t, p)
    h56_cost(c, t, "10.00", a)
    dep = h56_trip(c, starts=START + days(40), title="Later walk", deposit="20.00")
    for p in (d, e):
        h56_book(c, dep, p)
    h56_done(c.call("POST", f"/trips/{dep}/deposits", {"member_id": d.id, "held_by": e.id}, c.chair), "recording a deposit")

    h56_refused(h60_forget(c, a), 409, "forgetting somebody who is a member")
    h56_leave(c, x)
    h56_refused(h60_forget(c, x, a), 403, "forgetting by a member")
    h56_refused(h60_forget(c, Person("", "", "", 99999)), 404, "forgetting somebody who never existed")
    log = h56_log(c)
    h60_forgotten(c, x)
    need(len(h56_log(c)) == len(log) + 1, f"forgetting somebody added {len(h56_log(c)) - len(log)} entries to GET /log, not one")
    h60_forgotten(c, x)
    need(len(h56_log(c)) == len(log) + 1, "forgetting the same person again added another entry to GET /log")
    h59_merged(c, dbl, olive)
    h60_forgotten(c, dbl)
    need(dbl.email not in json.dumps(h56_log(c)).lower(), "GET /log still has the address of a double who was forgotten")

    c.set_now(START + hours(6))
    for p in (a, b, d, e):
        h56_leave(c, p)
    h56_refused(h60_forget(c, d), 409, "forgetting somebody who paid a deposit on a trip that is not settled")
    h56_refused(h60_forget(c, e), 409, "forgetting somebody who holds a deposit on a trip that is not settled")
    h56_refused(h60_forget(c, a), 409, "forgetting somebody who paid a cost on a trip that is not settled")
    h56_refused(h60_forget(c, b), 409, "forgetting somebody who shares a cost on a trip that is not settled")
    h56_settle(c, t)
    h56_refused(h60_forget(c, a), 409, "forgetting somebody who has still to be paid")
    h56_refused(h60_forget(c, b), 409, "forgetting somebody who has still to pay")
    names = [e.get("name") for e in c.view(t).get("going") or []]
    need(names == [a.name, b.name], f"after refused calls the people who went are {names}: something was forgotten")
    h56_mark_paid(c, t, b, a)
    h60_forgotten(c, a)
    h60_forgotten(c, b)

    # the first organiser, at another address since
    h56_done(c.call("PATCH", f"/members/{c.login(c.chair).id}", {"email": "old.chair@members.example"}, olive), "changing an address")
    h56_leave(c, c.chair, olive)
    h56_refused(h60_forget(c, c.chair, olive), 409, "forgetting somebody who had the address in ORGANISER_EMAIL")


@check(60, "b", tags=("wording",))
def t60b_what_stays_and_the_name(c):
    """Every sum and count as before, and `Former member` in full wherever the name was, to anybody."""
    m, a, b = c.members("Margaret Hughes", "Ann Lee", "Bo King")
    t = h56_trip(c, title="Hut weekend")
    h56_book(c, t, m, guest_name="Tarquin Vole")
    h56_book(c, t, a)
    h56_book(c, t, b)
    h56_lead(c, t, m)
    h56_done(c.call("POST", f"/trips/{t}/messages", {"text": "Bring gaiters."}, m), "a leader's message", 201)
    h56_cost(c, t, "40.00", m)
    c.set_now(START + hours(6))
    h56_done(c.call("PUT", f"/trips/{t}/register", {"present": [m.id, a.id], "guests_absent": [m.id]}, c.chair), "the register")
    for p, stars in ((m, 5), (a, 4), (b, 3)):
        h56_done(c.call("PUT", f"/trips/{t}/feedback", {"stars": stars, "comment": f"Said by {stars}"}, p), "feedback")
    h56_settle(c, t)
    for p in (a, b):
        h56_mark_paid(c, t, p, m)
    h56_leave(c, m)

    def figures():
        st = h56_settlement(c, t)
        reg = ok(c.call("GET", f"/trips/{t}/register", None, c.chair), 200)
        fb = ok(c.call("GET", f"/trips/{t}/feedback", None, c.chair), 200)
        v = c.view(t)
        return {"shares": [tuple(s.get(k) for k in ("member_id", "owes_pence", "paid_pence", "balance_pence")) for s in st["shares"]],
                "payments": sorted((p.get("from"), p.get("to"), p.get("amount_pence"), p.get("paid")) for p in st["payments"]),
                "total": st.get("total_pence"),
                "register": [(p.get("member_id"), p.get("present"), p.get("guest_present")) for p in reg["people"]],
                "counts": [reg.get(k) for k in ("present", "absent", "unmarked")],
                "stars": [(e.get("member_id"), e.get("stars")) for e in fb.get("entries") or []] + [fb.get("count"), fb.get("average")],
                "going": [e.get("member_id") for e in v["going"]], "places": v.get("places_taken"), "leader": v.get("leader_id"),
                "stats": {k: n for k, n in ok(c.call("GET", "/stats", None, c.chair), 200).items() if isinstance(n, int)},
                "year": h57_accounts(c, 2027).get("total_pence")}
    before = figures()
    h60_forgotten(c, m)
    after = figures()
    for k in before:
        need(after[k] == before[k], f"after somebody was forgotten {k} is {after[k]}, not {before[k]}")

    row = next(p for p in ok(c.call("GET", f"/trips/{t}/register", None, c.chair), 200)["people"] if p.get("member_id") == m.id)
    need((row.get("name"), row.get("guest_name")) == (H60_GONE, "Guest"), f"the register has them and their guest as {row}")
    fb = next(e for e in ok(c.call("GET", f"/trips/{t}/feedback", None, c.chair), 200)["entries"] if e.get("member_id") == m.id)
    need(fb.get("name") == H60_GONE and not fb.get("comment"), f"their feedback is shown as {fb}: the stars stay, the comment goes")
    need(next(e for e in c.view(t)["going"] if e.get("member_id") == m.id).get("name") == H60_GONE, "GET /trips/{id} shows another name")
    for who in (c.chair, a):                       # a member reads it in full as well, not in the short form
        need(c.view(t, who).get("leader_name") == H60_GONE, f"{who} reads the leader's name as {c.view(t, who).get('leader_name')!r}")
        msgs = ok(c.call("GET", f"/trips/{t}/messages", None, who), 200).get("messages") or []
        need([(x.get("from_name"), x.get("text")) for x in msgs] == [(H60_GONE, "Bring gaiters.")],
             f"{who} reads the message as {msgs}: the text stays and the name goes")
        names = {p.get("to_name") for p in h56_settlement(c, t, who).get("payments") or []}
        need(names == {H60_GONE}, f"{who} reads in the settlement that {names} was paid")
    for path in (f"/trips/{t}", f"/trips/{t}/register", f"/trips/{t}/settlement", f"/trips/{t}/costs", "/log", "/accounts?year=2027"):
        text = json.dumps(c.call("GET", path, None, c.chair)[1]).lower()
        for word in ("margaret", "hughes", "tarquin", m.phone):
            need(word not in text, f"GET {path} still has {word!r}")


@check(60, "c", tags=("export",))
def t60c_gone_from_log_and_export(c):
    """The addresses in the log and the export, everything else that goes, and the same person joining again."""
    a = c.member("Ann Lee")
    m = c.member("Margaret Fotheringay", email="first.nest@members.example")
    h56_done(c.call("PATCH", f"/members/{m.id}", {"email": "second.nest@members.example"}, c.chair), "changing an address")
    m.email = "second.nest@members.example"
    ok(c.call("PATCH", "/me", {"known_as": "Magpie", "timezone": "Asia/Bishkek"}, m))
    ok(c.call("PUT", "/me/emergency", {"name": "Zebedee Quill", "phone": "01999 123456"}, m))
    ok(c.call("PUT", "/diet", {"diet": "none", "allergies": ["loquat"], "notes": "hates porridge"}, m))
    t = h56_trip(c, title="Hut weekend", questions=[{"text": "Which train?"}])
    h56_book(c, t, m, guest_name="Tarquin Vole", guest_allergies=["tamarind"])
    h56_book(c, t, a)
    h56_done(c.call("PUT", f"/trips/{t}/answers", {"answers": {"1": "The sleeper train"}}, m), "answering")
    h56_cost(c, t, "30.00", a)
    c.set_now(START + hours(6))
    h56_done(c.call("PUT", f"/trips/{t}/feedback", {"stars": 5, "comment": "Rather soggy sandwiches"}, m), "feedback")
    ok(c.call("POST", f"/trips/{t}/costs", {"description": "Buns", "amount": "3.00"}, m), 201)
    h56_settle(c, t)
    h56_mark_paid(c, t, m, a)
    h56_leave(c, m)
    figures = lambda club: [tuple(s.get(k) for k in ("member_id", "name", "owes_pence", "paid_pence"))  # noqa: E731
                            for s in h56_settlement(club, t)["shares"]]
    want = [(i, H60_GONE if i == m.id else n, o, p) for i, n, o, p in figures(c)]
    rows = h56_log(c)
    h60_forgotten(c, m)

    log = h56_log(c)
    need(len(log) == len(rows) + 1, "forgetting did not add exactly one entry to GET /log")
    text = json.dumps(log).lower()
    need("first.nest" not in text and "second.nest" not in text, "GET /log still has an address of theirs")
    about = [i for i, e in enumerate(rows) if "nest@" in str(e.get("member")).lower() or "nest@" in str(e.get("by")).lower()]
    need(sum(e.get("member") == "former member" for e in log) == 1 + sum("nest@" in str(rows[i].get("member")).lower() for i in about),
         "the entries of GET /log about them, the new one included, do not all have `former member`")
    doc = export(c)
    text = json.dumps(doc, ensure_ascii=False).lower()
    for word, what in (("margaret", "name"), ("fotheringay", "name"), ("magpie", "known_as"), ("second.nest", "address"),
                       ("first.nest", "earlier address"), (m.phone, "phone"), ("asia/bishkek", "time zone"),
                       ("zebedee", "emergency contact"), ("01999 123456", "emergency contact's phone"), ("loquat", "allergy"),
                       ("porridge", "note on what they eat"), ("sleeper train", "answer"), ("soggy", "comment"),
                       ("tarquin", "guest's name"), ("tamarind", "guest's allergy")):
        need(word not in text, f"the export still has their {what}")

    def same(d):
        need(figures(d) == want, f"a club started from the export has the shares {figures(d)}, not {want}")
        reg = ok(d.call("GET", f"/trips/{t}/register", None, h56_fresh(d.chair)), 200)["people"]
        need([(p.get("name"), p.get("guest_name")) for p in reg] == [(H60_GONE, "Guest"), ("Ann Lee", None)],
             f"a club started from the export shows {reg}")
    same(c)
    h56_imported(c, doc, same)

    again = c.member("Margaret Fotheringay", email=m.email)
    need(again.id != m.id, "somebody who joins again has the number they had")
    me = h59_me(c, again)
    need(me.get("known_as") is None and me.get("timezone") is None and me.get("emergency") is None, f"who joins again is not somebody new: {me}")
    need(h56_history(c, again).get("trips") == [], "who joins again has the walks from before")
    need(figures(c) == want, "with the same person in the club again the old accounts have their name back")
