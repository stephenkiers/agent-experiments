"""Checks for tickets 81 to 85: the notice board, paying in parts, copying the walk only, kit that did not
come back, and what is kept for a day after a drop-out. Long-range tickets here: 81 (r, s), 82 (r, s),
83 (r, s) and 85 (r, s); 84 is an ordinary one. None of them has a rule that a later ticket reverses.

Each retention check first takes one small step that only its own ticket's code can answer, so that it
fails where the ticket is not built; what it then tests is the older behaviour alone."""
import json
from datetime import date, datetime, timedelta

from lib import *  # noqa: F401,F403


# ----------------------------------------------------------------------------------- helpers
def h81_ok(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h81_no(reply, status, what):
    """A refusal with this status, and with a message unless it is a 404."""
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    if status != 404:
        need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(),
             f"{what}: the refusal has no message")


def h81_when(value):
    try:
        return datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return value


def h81_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h81_lines(text):
    return [x.strip() for x in str(text).splitlines()]


def h81_flat(text):
    return " ".join(str(text).split())


def h81_trip(c, title="Ridge walk", starts=START, places=8, **details):
    j = h81_ok(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **details), c.chair),
               f"POST /trips with {sorted(details)}", 201)
    need("id" in j, "a new trip has no id")
    return j["id"]


def h81_patch(c, t, **body):
    h81_ok(c.call("PATCH", f"/trips/{t}", body, c.chair), f"PATCH /trips/{{id}} with {sorted(body)}")


def h81_book(c, t, who, status="going", **body):
    j = h81_ok(c.signup(t, who, **body), f"signing up {who}")
    need(j.get("status") == status, f"{who} signed up and is {j.get('status')!r}, not {status!r}")


def h81_post(c, t, what, body, who):
    return c.call("POST", f"/trips/{t}/{what}", body, who)


def h81_lead(c, t, who):
    h81_ok(c.call("PUT", f"/trips/{t}/leader", {"member_id": who.id}, c.chair), "naming a leader")


def h81_leaves(c, who):
    h81_ok(c.call("DELETE", f"/members/{who.id}", None, c.chair), f"taking {who} out of the club")


def h81_meal(c, t, name, **jobs):
    m = h81_ok(h81_post(c, t, "meals", {"name": name, "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), "adding a meal", 201)["id"]
    if jobs:
        h81_ok(c.call("PATCH", f"/trips/{t}/meals/{m}", {k: p.id for k, p in jobs.items()}, c.chair), "naming a cook")
    return m


def h81_meals(c, t, who=None):
    return h81_ok(c.call("GET", f"/trips/{t}/meals", None, who or c.chair), "GET /trips/{id}/meals").get("meals") or []


def h81_same(p):
    """The same person, not logged in yet, for a club started from an export."""
    return Person(p.name, p.email, p.phone, p.id)


def h81_again(c, doc, fn):
    d = reloaded(c, doc)
    try:
        return fn(d)
    finally:
        d.close()


def h81_count(c, mark, kind, want, what):
    """Exactly want = {person: number} mails of this kind since mark, and none to anybody else."""
    want = {p.email.lower(): n for p, n in want.items() if n}

    def got():
        tally = {}
        for m in c.since(mark, kind=kind):
            to = str(m.get("to")).strip().lower()
            tally[to] = tally.get(to, 0) + 1
        return tally
    if want:
        c.wait(lambda: all(got().get(k, 0) >= n for k, n in want.items()))
    c.quiet(1.5)
    need(got() == want, f"{what}: mails of kind {kind} are {got()}, not {want}")


def h81_log(c):
    j = h81_ok(c.call("GET", "/log", None, c.chair), "GET /log")
    rows = next((v for v in j.values() if isinstance(v, list)), None)
    need(rows is not None, "GET /log has no list of entries")
    return [e for e in rows if isinstance(e, dict)]


def h81_new(c, act):
    """The entries GET /log gains by act()."""
    left = [json.dumps(e, sort_keys=True) for e in h81_log(c)]
    act()
    new = []
    for e in h81_log(c):
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            new.append(e)
    return new


# -------------------------------------------------------------------------- 81 a notice board
def h81_board(c, t, who):
    j = h81_ok(c.call("GET", f"/trips/{t}/board", None, who), f"GET /trips/{{id}}/board by {who}")
    need(isinstance(j.get("notices"), list), "GET /trips/{id}/board has no list `notices`")
    return j


def h81_notices(c, t, who):
    """[(id, name, text, reply_to)] in the order shown."""
    return [tuple(n.get(k, "missing") for k in ("id", "name", "text", "reply_to")) for n in h81_board(c, t, who)["notices"]]


def h81_notice(c, t, who, text, **more):
    j = h81_ok(h81_post(c, t, "board", dict({"text": text}, **more), who), f"POST /trips/{{id}}/board by {who}", 201)
    need(type(j.get("id")) is int, "a new notice has no id")
    return j["id"]


def h81_down(c, t, notice, who):
    return c.call("DELETE", f"/trips/{t}/board/{notice}", None, who)


def h81_tell(c, t, who, value=True):
    h81_ok(c.call("PUT", f"/trips/{t}/board/tell", {"tell": value}, who), f"PUT /trips/{{id}}/board/tell by {who}")


@check(81, "a")
def t81a_who_writes_and_who_reads(c):
    """Going, waiting and organisers; the text and reply_to; names as each reader may see them (ticket 06)."""
    mary = c.member("Mary O'Brien", email="mary.obrien@members.example")
    bo, w, x = c.members("Bo King", "Wanda Wren", "Xavier Xu")
    olive = c.member("Olive Oak", organiser=True)
    t, other = h81_trip(c, places=2), h81_trip(c, "Stroll", START + days(3))
    for p in (mary, bo):
        h81_book(c, t, p)
    h81_book(c, t, w, "waiting")
    need(h81_notices(c, t, bo) == [], "the board of a new trip is not empty")
    times = [c.now, c.now + hours(1), c.now + hours(2), c.now + hours(3)]
    n1 = h81_notice(c, t, mary, "  Spare crampons, size 39?  ")
    c.set_now(times[1])
    n2 = h81_notice(c, t, bo, "Mine are 41.", reply_to=n1)
    c.set_now(times[2])
    n3 = h81_notice(c, t, w, "x", reply_to=None)
    c.set_now(times[3])
    n4 = h81_notice(c, t, olive, "y" * 1000)                 # an organiser with no booking
    for reader, names in ((bo, ["Mary O.", "Bo King", "Wanda W.", "Olive O."]),
                          (w, ["Mary O.", "Bo K.", "Wanda Wren", "Olive O."]),
                          (mary, ["Mary O'Brien", "Bo K.", "Wanda W.", "Olive O."]),
                          (olive, ["Mary O'Brien", "Bo King", "Wanda Wren", "Olive Oak"])):
        want = [(i, n, text, r) for i, n, text, r in zip((n1, n2, n3, n4), names, (
            "Spare crampons, size 39?", "Mine are 41.", "x", "y" * 1000), (None, n1, None, None))]
        got = h81_notices(c, t, reader)
        need([g[0] for g in got] == [n1, n2, n3, n4], f"the notices are {[g[0] for g in got]}, not {[n1, n2, n3, n4]}, oldest first")
        need([g[1] for g in got] == names, f"{reader} reads the writers' names as {[g[1] for g in got]}, not {names}")
        need(got == want, f"{reader} reads other texts or reply_to than were written: {str(got)[:200]}")
        rows = h81_board(c, t, reader)["notices"]
        need([r.get("mine") for r in rows] == [p is reader for p in (mary, bo, w, olive)],
             f"`mine` for {reader} is {[r.get('mine') for r in rows]}")
        need([h81_when(r.get("at")) for r in rows] == times, f"`at` is {[r.get('at') for r in rows]}")

    h81_no(h81_post(c, t, "board", {"text": "Hello"}, x), 403, "a notice by a member with no booking")
    h81_no(c.call("GET", f"/trips/{t}/board", None, x), 403, "the board for a member with no booking")
    h81_no(h81_post(c, 99999, "board", {"text": "Hello"}, bo), 404, "a notice on a trip that does not exist")
    h81_no(c.call("GET", "/trips/99999/board", None, bo), 404, "the board of a trip that does not exist")
    elsewhere = h81_notice(c, other, olive, "On another trip")
    while elsewhere in (n1, n2, n3, n4):                      # numbers may start afresh on each trip
        elsewhere = h81_notice(c, other, olive, "Another on that trip")
    for bad in ({"text": ""}, {"text": "   "}, {"text": "z" * 1001}, {"text": 5}, {"text": None}, {},
                {"text": "a", "reply_to": elsewhere}, {"text": "a", "reply_to": 99999}, {"text": "a", "reply_to": "first"}):
        h81_no(h81_post(c, t, "board", bad, bo), 400, f"a notice with {str(bad)[:50]}")
    need([g[0] for g in h81_notices(c, t, bo)] == [n1, n2, n3, n4], "a refused notice is on the board")


@check(81, "b", tags=("wording",))
def t81b_mail_for_those_who_asked(c):
    """Only those who asked, and whoever is replied to; short names for members (ticket 06), and nobody's
    address or phone (ticket 07). Nobody here writes while asking for mail: ticket 87 changes that case."""
    mary = c.member("Mary O'Brien", email="mary.obrien@members.example")
    bo, dee, w, x = c.members("Bo King", "Dee Moor", "Wanda Wren", "Xavier Xu")
    olive = c.member("Olive Oak", organiser=True)
    t = h81_trip(c, places=4)
    for p in (mary, bo, olive, dee):
        h81_book(c, t, p)
    h81_book(c, t, w, "waiting")
    need(h81_board(c, t, bo).get("tell") is False, "`tell` is not false for somebody who has not asked")
    for p in (bo, w, olive):
        h81_tell(c, t, p)
    need(h81_board(c, t, bo).get("tell") is True and h81_board(c, t, dee).get("tell") is False,
         "`tell` is not whether the caller has asked")
    for p in (x, c.chair):
        h81_no(c.call("PUT", f"/trips/{t}/board/tell", {"tell": True}, p), 409, f"asking for mail without a booking, by {p}")
    for bad in ({"tell": "yes"}, {"tell": 1}, {"tell": None}, {}):
        h81_no(c.call("PUT", f"/trips/{t}/board/tell", bad, dee), 400, f"PUT /trips/{{id}}/board/tell with {bad}")

    mark = c.mark()
    n1 = h81_notice(c, t, mary, f"Has anyone spare crampons? Write to {dee.email} or ring {dee.phone} please.")
    h81_count(c, mark, "board", {bo: 1, w: 1, olive: 1}, "a new notice")
    for p, name in ((bo, "Mary O."), (w, "Mary O."), (olive, "Mary O'Brien")):
        m = c.since(mark, p, "board")[0]
        body = h81_flat(m.get("body"))
        need("Ridge walk" in str(m.get("subject")), "the subject of the board mail does not name the trip")
        need("Has anyone spare crampons?" in body, "the body of the board mail has not the text of the notice")
        need(name in body, f"the board mail to {p} does not have the writer's name as {name!r}")
        need(p is olive or "O'Brien" not in h81_text(m), f"{p}, a member, reads the writer's full name")
        for q in (dee, mary):
            need(q.email not in body.lower() and q.phone not in body and q.phone.replace(" ", "") not in body,
                 f"the body of the board mail to {p} has the address or phone of {q}")

    h81_tell(c, t, bo, False)
    need(h81_board(c, t, bo).get("tell") is False, "`tell` is still true after it was taken back")
    mark = c.mark()
    n2 = h81_notice(c, t, dee, "What size?", reply_to=n1)
    h81_count(c, mark, "board", {mary: 1, w: 1, olive: 1}, "a reply to somebody who has not asked for mail")
    h81_tell(c, t, mary)
    mark = c.mark()
    h81_notice(c, t, dee, "I have a pair.", reply_to=n1)
    h81_count(c, mark, "board", {mary: 1, w: 1, olive: 1}, "a reply to somebody who has asked for mail too")
    mark = c.mark()
    h81_notice(c, t, bo, "So have I.", reply_to=n2)
    h81_count(c, mark, "board", {mary: 1, dee: 1, w: 1, olive: 1}, "a reply to a reply")
    n5 = h81_notice(c, t, c.chair, "Meet at nine.")
    c.quiet(1.5)
    mark = c.mark()
    h81_notice(c, t, dee, "Where?", reply_to=n5)
    h81_count(c, mark, "board", {c.chair: 1, mary: 1, w: 1, olive: 1}, "a reply to an organiser with no booking")

    # the request ends with the booking, and somebody who gets a place keeps theirs
    h81_ok(c.dropout(t, mary), "dropping out")
    need(w.id in c.going(t), "the first in line did not get the free place")
    mark = c.mark()
    h81_notice(c, t, dee, "Did you find any?", reply_to=n1)
    h81_count(c, mark, "board", {w: 1, olive: 1}, "a reply to somebody who has dropped out")
    h81_book(c, t, mary, "waiting")
    need(h81_board(c, t, mary).get("tell") is False, "somebody who dropped out and signed up again is still down for mail")
    mark = c.mark()
    h81_notice(c, t, bo, "Snow has come.")
    h81_count(c, mark, "board", {w: 1, olive: 1}, "a notice after somebody dropped out and signed up again")


@check(81, "c", tags=("export",))
def t81c_taken_down_kept_and_exported(c):
    mary = c.member("Mary O'Brien", email="mary.obrien@members.example")
    bo, dee = c.members("Bo King", "Dee Moor")
    t = h81_trip(c)
    for p in (mary, bo, dee):
        h81_book(c, t, p)
    n1 = h81_notice(c, t, mary, "Spare crampons?")
    n2 = h81_notice(c, t, bo, "Mine are 41.", reply_to=n1)
    n3 = h81_notice(c, t, dee, "Which train?")
    n4 = h81_notice(c, t, bo, "Wrong trip, sorry.")
    n5 = h81_notice(c, t, dee, "Lovely weather.")

    h81_no(h81_down(c, t, n1, bo), 403, "taking down somebody else's notice")
    h81_ok(h81_down(c, t, n4, bo), "taking down one's own notice")
    h81_no(h81_down(c, t, n4, bo), 404, "taking down a notice that is gone")
    h81_no(h81_down(c, t, 99999, c.chair), 404, "taking down a notice that never was")
    h81_ok(h81_down(c, t, n3, c.chair), "an organiser taking down a notice")
    h81_ok(h81_down(c, t, n1, mary), "taking down a notice with a reply")
    want = [(n1, None, None, None), (n2, "Bo King", "Mine are 41.", n1), (n5, "Dee Moor", "Lovely weather.", None)]
    got = h81_notices(c, t, c.chair)
    need(got == want, f"with two notices gone and one with a reply taken down the board is {got}, not {want}")
    for gone in (n1, n4):
        h81_no(h81_post(c, t, "board", {"text": "Hm", "reply_to": gone}, bo), 400, "a reply to a notice that was taken down")

    # ticket 65: one entry for a member's own call, and never what was in it
    new = h81_new(c, lambda: h81_notice(c, t, bo, "Secret chocolate."))
    need(len(new) == 1 and str(new[0].get("by")).lower() == bo.email and new[0].get("trip_id") == t,
         f"putting up a notice added {new} to GET /log, not one entry by the writer about the trip")
    need("chocolate" not in json.dumps(new), "the log has the text of a notice")

    # what somebody wrote stays; the board works on a cancelled trip, and during and after another
    h81_ok(c.dropout(t, dee), "dropping out")
    need((n5, "Dee M.", "Lovely weather.", None) in h81_notices(c, t, bo), "what somebody wrote went when they dropped out")
    h81_no(c.call("GET", f"/trips/{t}/board", None, dee), 403, "the board for somebody who has dropped out")
    h81_leaves(c, dee)
    need((n5, "Dee Moor", "Lovely weather.", None) in h81_notices(c, t, c.chair), "what somebody wrote went when they left the club")
    h81_ok(h81_post(c, t, "cancel", {}, c.chair), "cancelling")
    late = h81_notice(c, t, bo, "What a pity.")
    need([n[0] for n in h81_notices(c, t, mary)][-1] == late, "a notice on a cancelled trip is not on its board")
    walk = h81_trip(c, "Stroll")
    h81_book(c, walk, bo)
    h81_book(c, walk, mary)
    h81_tell(c, walk, bo)
    for when in (START + minutes(30), START + days(4)):
        c.set_now(when)
        h81_notice(c, walk, mary, "Lost: one glove.")
    need(len(h81_notices(c, walk, bo)) == 2, "notices put up during and after a trip are not on the board")

    doc = export(c)
    boards = {i: h81_notices(c, i, c.chair) for i in (t, walk)}

    def there(d):
        for i, was in boards.items():
            need(h81_notices(d, i, d.chair) == was, "a club started from the export has not the same notices")
        b, m = h81_same(bo), h81_same(mary)
        need(h81_board(d, walk, b).get("tell") is True and h81_board(d, walk, m).get("tell") is False,
             "a club started from the export does not know who has asked for mail")
        mark = d.mark()
        h81_notice(d, walk, m, "Found it.")
        need(d.wait(lambda: d.since(mark, b, "board")), "after the import somebody who had asked got no mail")
    h81_again(c, doc, there)
    h81_again(c, old_export(), lambda d: need(h81_notices(d, 1, d.chair) == [], "a trip in an older export has notices"))


@check(81, "r", tags=("wording",))
def t81r_a_phone_number_in_a_message(c):
    """Tickets 07 and 38: a phone number or address typed in a `message` is in nobody else's mail. The board
    is read once, only to show that 81 is built."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Dale")
    t = h81_trip(c)
    for p in (ann, bo):
        h81_book(c, t, p)
    h81_board(c, t, ann)
    h81_lead(c, t, ann)
    mark = c.mark()
    h81_ok(h81_post(c, t, "messages", {"text": f"Bring gaiters. Ring {cy.phone} or {cy.email.upper()} for a lift."}, ann),
           "POST /trips/{id}/messages", 201)
    need(c.wait(lambda: c.since(mark, bo, "message")), "somebody going got no `message` mail")
    body = h81_flat(c.since(mark, bo, "message")[0].get("body"))
    need("Bring gaiters." in body, "the message has not its text")
    for p in (cy, ann):
        need(p.phone not in body and p.phone.replace(" ", "") not in body and p.email not in body.lower(),
             f"the body of a message has the phone or address of {p}")


@check(81, "s")
def t81s_the_cooks_name(c):
    """Tickets 06 and 26: a member reads "Mary O.", an organiser "Mary O'Brien". The board is read once,
    only to show that 81 is built."""
    mary = c.member("Mary O'Brien", email="mary.obrien@members.example")
    bo = c.member("Bo King")
    olive = c.member("Olive Oak", organiser=True)
    t = h81_trip(c)
    for p in (mary, bo, olive):
        h81_book(c, t, p)
    h81_board(c, t, bo)
    h81_meal(c, t, "Stew", cook=mary)
    for p, name in ((bo, "Mary O."), (olive, "Mary O'Brien")):
        got = [m.get("cook_name") for m in h81_meals(c, t, p)]
        need(got == [name], f"{p} reads cook_name {got} on the meals, not {name!r}")
        pack = h81_ok(c.call("GET", f"/trips/{t}/pack", None, p), "GET /trips/{id}/pack")
        got = [m.get("cook_name") for m in pack.get("meals") or []]
        need(got == [name], f"{p} reads cook_name {got} in the pack, not {name!r}")


# ------------------------------------------------------------------------ 82 paying in parts
def h81_settled(c, payer, others, title="Hut weekend", starts=START, **body):
    """A trip on which each of the others owes the payer 140.00, settled a day after its start (or now,
    if that is later)."""
    t = h81_trip(c, title, starts)
    for p in (payer, *others):
        h81_book(c, t, p)
    h81_ok(h81_post(c, t, "costs", {"description": "Hut", "amount": f"{140 * (1 + len(others))}.00", "paid_by": payer.id},
                    c.chair), "recording a cost", 201)
    c.set_now(max(c.now, starts + days(1)))
    h81_ok(h81_post(c, t, "settle", body, c.chair), "settling the costs")
    return t


def h81_mark(c, t, who, to, **body):
    return h81_post(c, t, "settlement/paid", dict({"to": to.id}, **body), who)


def h81_part(c, t, who, to, amount, **body):
    h81_ok(h81_mark(c, t, who, to, amount=amount, **body), f"marking a part of {amount}")


def h81_payment(c, t, frm, to, who=None):
    j = h81_ok(c.call("GET", f"/trips/{t}/settlement", None, who or c.chair), "GET /trips/{id}/settlement")
    rows = [p for p in j.get("payments") or [] if (p.get("from"), p.get("to")) == (frm.id, to.id)]
    need(len(rows) == 1, f"the settlement has {len(rows)} payments from {frm} to {to}, not one")
    return rows[0]


def h81_stands(c, t, frm, to, so_far, parts, when, paid=None, whole=14000):
    """The payment is whole pence, so_far of it paid; parts are [pence] or [(pence, time)]."""
    p = h81_payment(c, t, frm, to)
    for k in ("paid_so_far_pence", "left_pence", "parts"):
        need(k in p, f"a payment in the settlement has no {k}")
    got = (p.get("amount_pence"), p["paid_so_far_pence"], p["left_pence"], p.get("paid"))
    want = (whole, so_far, whole - so_far, so_far == whole if paid is None else paid)
    need(got == want, f"{when}: amount_pence, paid_so_far_pence, left_pence and paid are {got}, not {want}")
    need(isinstance(p["parts"], list), f"{when}: parts is {p['parts']!r}")
    got = [(x.get("amount_pence"), h81_when(x.get("at"))) for x in p["parts"]]
    if parts and not isinstance(parts[0], tuple):
        got = [x[0] for x in got]
    need(got == parts, f"{when}: the parts are {got}, not {parts}")


@check(82, "a")
def t82a_parts_add_up(c):
    ann, bo, mary = c.members("Ann Lee", "Bo King", "Mary Moss")
    t = h81_settled(c, ann, [bo, mary])
    h81_stands(c, t, bo, ann, 0, [], "before anything is paid")
    first = c.now
    h81_part(c, t, bo, ann, "40.00")
    c.set_now(first + days(1))
    h81_part(c, t, bo, ann, 50)
    parts = [(4000, first), (5000, first + days(1))]
    h81_stands(c, t, bo, ann, 9000, parts, "the example of the ticket")
    h81_stands(c, t, mary, ann, 0, [], "somebody else's payment")
    for bad in ("0", 0, "-5.00", "abc", "50.01", "140.00"):
        h81_no(h81_mark(c, t, bo, ann, amount=bad), 400, f"a part of {bad!r} with 50.00 left")
    h81_stands(c, t, bo, ann, 9000, parts, "after refused parts")
    pack = h81_ok(c.call("GET", f"/trips/{t}/pack", None, bo), "GET /trips/{id}/pack")
    need([(p.get("to_name"), p.get("amount_pence")) for p in pack.get("pays") or []] == [("Ann L.", 14000)],
         f"with a part paid the pack has {pack.get('pays')}, not the whole payment")

    h81_part(c, t, bo, ann, "50.00")
    h81_stands(c, t, bo, ann, 14000, parts + [(5000, c.now)], "with the last part paid")
    h81_no(h81_mark(c, t, bo, ann, amount="0.01"), 409, "a part of a payment that is paid")

    # without an amount: whatever was left, and no part for it
    h81_part(c, t, c.chair, ann, "1.00", **{"from": mary.id})
    h81_stands(c, t, mary, ann, 100, [100], "a part marked by an organiser")
    for again in ("a call without amount", "the same call again"):
        h81_ok(h81_mark(c, t, mary, ann), again)
        h81_stands(c, t, mary, ann, 14000, [100], again)
    h81_no(h81_mark(c, t, mary, ann, amount="5.00"), 409, "a part of a payment marked as paid")


@check(82, "b", tags=("wording",))
def t82b_the_one_paid_hears(c):
    """part_paid to the member it was paid to, who reads the payer's name as they may (ticket 06)."""
    ann, bo, mary = c.members("Ann Lee", "Bo King", "Mary Moss")
    olive = c.member("Olive Oak", organiser=True)
    t = h81_settled(c, ann, [bo, mary])
    t2 = h81_settled(c, olive, [bo], "Day walk", START + days(2))

    def told(mark, payee, name, title, paid, left, what):
        h81_count(c, mark, "part_paid", {payee: 1}, what)
        m = c.since(mark, payee, "part_paid")[0]
        need(name in h81_text(m) and title in h81_text(m), f"{what}: the part_paid mail does not have {name!r} and the trip")
        lines = h81_lines(m.get("body"))
        for line in (f"Paid: {paid}", f"Still to come: {left}"):
            need(line in lines, f"{what}: the part_paid mail has no line {line!r}: {lines}")
        return h81_text(m)
    mark = c.mark()
    h81_part(c, t, bo, ann, "40.00")
    text = told(mark, ann, "Bo K.", "Hut weekend", "£40.00", "£100.00", "the first part")
    need("Bo King" not in text and bo.email not in text.lower() and bo.phone not in text,
         "a member reads the payer's full name, address or phone")
    mark = c.mark()
    h81_part(c, t, c.chair, ann, "50.50", **{"from": bo.id})
    told(mark, ann, "Bo K.", "Hut weekend", "£50.50", "£49.50", "a part marked by an organiser")
    mark = c.mark()
    h81_part(c, t, bo, ann, "49.50")
    told(mark, ann, "Bo K.", "Hut weekend", "£49.50", "£0.00", "the last part")
    mark = c.mark()
    h81_part(c, t2, bo, olive, "0.01")
    told(mark, olive, "Bo King", "Day walk", "£0.01", "£139.99", "a part paid to an organiser")

    mark = c.mark()
    h81_ok(h81_mark(c, t2, bo, olive, undo=True), "taking back a part")
    h81_ok(h81_mark(c, t, mary, ann), "a call without amount")
    h81_no(h81_mark(c, t2, bo, olive, amount="999.00"), 400, "a part that is too much")
    h81_count(c, mark, "part_paid", {}, "taking back a part, a call without amount and a refused part")


@check(82, "c", tags=("export",))
def t82c_taken_back_and_carried_along(c):
    """undo and its refusals; the parts in the export, in a merge (ticket 59) and after reopening (ticket 24)."""
    ann, bo, mary, stay = c.members("Ann Lee", "Bo King", "Mary Moss", "Jo Hill")
    double = c.member("Jo Hill", email="jo.work@members.example")
    t = h81_settled(c, ann, [bo, mary, double])
    # the call is older than ticket 31, so a member's own part is not in the log
    need(h81_new(c, lambda: h81_part(c, t, bo, ann, "40.00")) == [], "a member's part of their own payment is in GET /log")
    h81_part(c, t, bo, ann, "100.00")
    h81_stands(c, t, bo, ann, 14000, [4000, 10000], "with two parts for the whole")
    h81_no(h81_mark(c, t, bo, ann, undo=True, amount="5.00"), 400, "undo together with amount")
    h81_ok(h81_mark(c, t, bo, ann, undo=True), "taking back the last part")
    h81_stands(c, t, bo, ann, 4000, [4000], "with the last part taken back")
    h81_ok(h81_mark(c, t, c.chair, ann, undo=True, **{"from": bo.id}), "an organiser taking back a part")
    h81_stands(c, t, bo, ann, 0, [], "with every part taken back")
    h81_no(h81_mark(c, t, bo, ann, undo=True), 409, "undo with no part")
    h81_part(c, t, mary, ann, "20.00")
    h81_ok(h81_mark(c, t, mary, ann), "a call without amount")
    h81_no(h81_mark(c, t, mary, ann, undo=True), 409, "undo on a payment marked as paid without amount")
    h81_stands(c, t, mary, ann, 14000, [2000], "after a refused undo")

    h81_part(c, t, bo, ann, "30.00")
    h81_part(c, t, double, ann, "25.00")
    h81_ok(c.call("POST", f"/members/{double.id}/merge", {"into": stay.id}, c.chair), "POST /members/{id}/merge")
    h81_stands(c, t, stay, ann, 2500, [2500], "after the payer was merged into another entry")

    def there(d):
        h81_stands(d, t, bo, ann, 3000, [(3000, c.now)], "in a club started from the export")
        h81_stands(d, t, mary, ann, 14000, [2000], "in a club started from the export")
        h81_no(h81_mark(d, t, d.chair, ann, undo=True, **{"from": mary.id}), 409, "after the import, undo on a payment marked as paid")
        h81_part(d, t, d.chair, ann, "110.00", **{"from": bo.id})
        h81_stands(d, t, bo, ann, 14000, [3000, 11000], "after the import, with the rest paid")
    h81_again(c, export(c), there)
    h81_again(c, old_export(), lambda d: need(d.view(1).get("id") == 1, "the trips of an older export did not come back"))

    h81_ok(h81_post(c, t, "reopen", {}, c.chair), "reopening the costs")
    h81_ok(h81_post(c, t, "settle", {}, c.chair), "settling again")
    for p in (bo, mary, stay):
        h81_stands(c, t, p, ann, 0, [], "after reopening and settling again")


@check(82, "r", tags=("wording",))
def t82r_late_for_what_is_left(c):
    """Ticket 24: pay_late and pay_late_contacts, once, with the amount: that is what is left now."""
    ann, bo, mary = c.members("Ann Lee", "Bo King", "Mary Moss")
    t = h81_settled(c, ann, [bo, mary], pay_by="2027-02-01")
    h81_part(c, t, bo, ann, "40.00")
    h81_part(c, t, mary, ann, "100.00")
    h81_part(c, t, mary, ann, "40.00")
    mark = c.mark()
    c.set_now(at(2027, 2, 1, 23, 59))
    c.quiet(1.5)
    need(not c.since(mark, kind="pay_late"), "a pay_late mail went out before the day was over")
    c.set_now(at(2027, 2, 2, 0, 1))
    h81_count(c, mark, "pay_late", {bo: 1}, "with a part paid by one and all parts by the other")
    h81_count(c, mark, "pay_late_contacts", {c.chair: 1}, "with a part paid by one and all parts by the other")
    c.set_now(at(2027, 2, 4, 12))
    c.quiet(1.5)
    for kind in ("pay_late", "pay_late_contacts"):
        got = c.since(mark, kind=kind)
        need(len(got) == 1, f"{len(got)} mails of kind {kind} went out, not one")
        text = h81_text(got[0])
        need("£100.00" in text, f"the {kind} mail does not have the £100.00 that is left")
        need("140.00" not in text, f"the {kind} mail has the whole payment and not only what is left")


@check(82, "s")
def t82s_accounts_and_forgetting(c):
    """Tickets 57 and 60: what is unpaid, and who cannot be forgotten yet."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h81_settled(c, ann, [bo])
    h81_part(c, t, bo, ann, "40.00")
    for who, key in ((bo, "pays"), (ann, "gets")):
        rows = h81_ok(c.call("GET", "/me/accounts", None, who), "GET /me/accounts").get(key) or []
        need([(r.get("trip_id"), r.get("amount_pence")) for r in rows] == [(t, 10000)],
             f"with 40.00 of 140.00 paid, `{key}` of {who} is {rows}, not 10000")

    def year():
        j = h81_ok(c.call("GET", "/accounts?year=2027", None, c.chair), "GET /accounts")
        return (j.get("unpaid_pence"), [r.get("unpaid_pence") for r in j.get("trips") or []],
                [(m.get("member_id"), m.get("to_pay_pence"), m.get("to_get_pence")) for m in j.get("members") or []])
    want = (10000, [10000], [(ann.id, 0, 10000), (bo.id, 10000, 0)])
    need(year() == want, f"with 40.00 of 140.00 paid the year has {year()}, not {want}")
    h81_leaves(c, bo)
    need(year() == want, f"after the payer left the club the year has {year()}, not {want}")
    h81_no(c.call("POST", f"/members/{bo.id}/forget", {}, c.chair), 409, "forgetting somebody with a payment partly made")
    h81_part(c, t, c.chair, ann, "100.00", **{"from": bo.id})
    need(year() == (0, [0], []), f"with every part paid the year has {year()}")
    h81_ok(c.call("POST", f"/members/{bo.id}/forget", {}, c.chair), "forgetting somebody who has paid in parts")


# --------------------------------------------------------------- 83 copy the walk, not the arrangements
H81_WALK = {"grade": "hard", "distance_km": 14.5, "days": 2, "timezone": "Asia/Bishkek", "needs_trips": 2,
            "needs_trips_grade": "moderate"}
H81_DATES = {"opens_on": "2027-01-05", "answers_by": "2027-01-15", "deposit_by": "2027-01-16", "decide_by": "2027-01-17"}
H81_ARRANGED = dict({"kit": [{"name": "helmet", "count": 2}, {"name": "ice axe", "count": 12}],
                     "questions": [{"text": "Which train?", "choices": None, "required": False}], "deposit": "20.00",
                     "places_kept": 1, "needs_at_least": 2, "cancel_if_short": True,
                     "duties": [{"name": "washing up", "people": 2}], "budget": "60.00", "leader_extra": True}, **H81_DATES)
H81_SHOWN = dict({"kit": [("helmet", 2, 2), ("ice axe", 12, 12)], "questions": ["Which train?"], "deposit_pence": 2000,
                  "places_kept": 1, "needs_at_least": 2, "cancel_if_short": True, "duties": [("washing up", 2, 2)],
                  "budget_pence": 6000, "leader_extra": True}, **H81_DATES)
H81_NONE = dict({"kit": [], "questions": [], "deposit_pence": None, "places_kept": 0, "needs_at_least": None,
                 "cancel_if_short": False, "duties": [], "budget_pence": None, "leader_extra": False},
                **{k: None for k in H81_DATES})
H81_NAMES = ["kit", "questions", "deposit", "places_kept", "needs_at_least", "cancel_if_short", "duties", "budget",
             "leader_extra", "opens_on", "answers_by", "deposit_by", "decide_by"]
H81_LATER = START + days(28)


def h81_moved(n):
    return {k: (date.fromisoformat(d) + timedelta(days=n)).isoformat() for k, d in H81_DATES.items()}


def h81_copy(c, t, starts=H81_LATER, **body):
    j = h81_ok(h81_post(c, t, "copy", dict({"starts_at": iso(starts)}, **body), c.chair), f"a copy with {body}", 201)
    need("id" in j, "a copy has no id")
    return j


def h81_shows(c, t, want, what):
    v = c.view(t)
    v = dict(v, kit=[(k.get("name"), k.get("count"), k.get("free")) for k in v.get("kit") or []],
             questions=[q.get("text") for q in v.get("questions") or []],
             duties=[(x.get("name"), x.get("people"), x.get("free")) for x in h81_ok(
                 c.call("GET", f"/trips/{t}/duties", None, c.chair), "GET /trips/{id}/duties").get("duties") or []])
    for k, x in want.items():
        need(k in v and v[k] == x, f"{what} has {k} {v.get(k, 'missing')!r}, not {x!r}")


def h81_left(j, want, what):
    need("left_out" in j, "the reply of a copy has no `left_out`")
    need(j["left_out"] == want, f"{what}: left_out is {j['left_out']}, not {want}")


@check(83, "a")
def t83a_a_plain_copy_is_the_walk(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h81_trip(c, "Ice climbing", **H81_WALK, **H81_ARRANGED)
    h81_shows(c, t, dict(H81_WALK, **H81_SHOWN), "the trip to be copied")
    copy = h81_copy(c, t)["id"]
    h81_shows(c, copy, H81_WALK, "a plain copy")
    h81_shows(c, copy, H81_NONE, "a plain copy")
    h81_shows(c, t, dict(H81_WALK, **H81_SHOWN), "the trip that was copied")

    # and it behaves as a trip on which none of it was ever set
    first = h81_trip(c, "Hut weekend", places=2, kit=H81_ARRANGED["kit"], deposit="20.00", places_kept=1, opens_on="2027-01-18",
                     needs_at_least=2, cancel_if_short=True, decide_by="2027-01-12", deposit_by="2027-01-12")
    h81_no(c.signup(first, ann), 409, "a sign-up before booking opens")
    copy = h81_copy(c, first, START + days(1))["id"]
    h81_book(c, copy, ann)
    h81_book(c, copy, bo)                       # both places, as none is kept back
    h81_no(h81_post(c, copy, "kit/take", {"name": "helmet", "count": 1}, ann), 404, "taking kit that did not come along")
    due = h81_ok(c.call("GET", f"/trips/{copy}/deposits", None, ann), "GET /trips/{id}/deposits")
    need(due.get("due_pence") == 0, f"on a plain copy a deposit of {due.get('due_pence')} is due")
    h81_ok(c.dropout(copy, bo), "dropping out")
    mark = c.mark()
    c.set_now(at(2027, 1, 14, 1))               # past any day that would have come along
    c.quiet(2)
    need(c.view(copy).get("cancelled") is False, "a plain copy was cancelled for want of people")
    need(not c.since(mark, ann, "deposit_late"), "somebody on a plain copy was asked for a deposit")


@check(83, "b")
def t83b_with_the_arrangements(c):
    """The word brings them as before: kit all free, nobody booked, dates moved as by ticket 70."""
    ann = c.member("Ann Lee")
    t = h81_trip(c, "Hut weekend", grade="hard", **H81_ARRANGED)
    h81_book(c, t, ann)
    h81_ok(h81_post(c, t, "kit/take", {"name": "helmet", "count": 1}, ann), "taking kit")
    h81_ok(h81_post(c, t, "duties", {"name": "washing up"}, ann), "taking a duty")
    h81_ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]}, c.chair), "setting rooms")
    h81_meal(c, t, "Stew")

    def rooms_meals(i):
        j = h81_ok(c.call("GET", f"/trips/{i}/cabins", None, c.chair), "GET /trips/{id}/cabins")
        return [r.get("name") for r in j.get("rooms") or []], [m.get("name") for m in h81_meals(c, i)]
    j = h81_copy(c, t, **{"with": ["arrangements"]})
    h81_shows(c, j["id"], dict(H81_SHOWN, grade="hard", **h81_moved(28)), "a copy with arrangements")
    need(j.get("dates") == h81_moved(28), f"the reply has the dates {j.get('dates')}, not {h81_moved(28)}")
    h81_left(j, [], "a copy with arrangements")
    need(c.going(j["id"]) == [] and rooms_meals(j["id"]) == ([], []), "a copy with only arrangements has people, rooms or meals")
    j = h81_copy(c, t, **{"with": ["meals", "arrangements", "rooms"]})
    h81_shows(c, j["id"], dict(H81_SHOWN, **h81_moved(28)), "a copy with everything")
    need(rooms_meals(j["id"]) == (["Oak"], ["Stew"]), "a copy with rooms, meals and arrangements lacks the rooms or the meals")

    j = h81_copy(c, t, dates=False, **{"with": ["arrangements"]})
    h81_shows(c, j["id"], dict(H81_SHOWN, **{k: None for k in H81_DATES}), "a copy with arrangements and dates false")
    h81_left(j, list(H81_DATES), "a copy with arrangements and dates false")
    # five days earlier: opens_on would be over, and answers_by is today
    j = h81_copy(c, t, START - days(5), **{"with": ["arrangements"]})
    want = dict(h81_moved(-5), opens_on=None)
    h81_shows(c, j["id"], want, "a copy that starts five days earlier")
    need(j.get("dates") == want, f"the reply has the dates {j.get('dates')}, not {want}")
    h81_left(j, ["opens_on"], "a copy with one date already over")


@check(83, "c")
def t83c_what_was_left_out(c):
    ann = c.member("Ann Lee")
    t = h81_trip(c, "Ice climbing", grade="hard", kit=H81_ARRANGED["kit"], deposit="20.00")
    j = h81_copy(c, t)
    h81_left(j, ["kit", "deposit"], "the example of the ticket")
    need(j.get("dates") == {}, f"without the word `dates` is {j.get('dates')!r}, not {{}}")
    full = h81_trip(c, "Full of plans", **H81_WALK, **H81_ARRANGED)
    for body in ({}, {"dates": True}, {"dates": False}, {"with": ["rooms", "meals"]}):
        j = h81_copy(c, full, **body)
        h81_left(j, H81_NAMES, f"every arrangement set, a copy with {body}")
        need(j.get("dates") == {}, f"a copy with {body}: `dates` is {j.get('dates')!r}, not {{}}")
        h81_shows(c, j["id"], H81_NONE, f"a copy with {body}")

    # what is no arrangement is not in it, nor what has been cleared
    plain = h81_trip(c, "Plain walk", meeting_point="Church", reserve_limit=2, **H81_WALK)
    h81_ok(c.signup(plain, c.chair, member_id=ann.id), "an organiser signing up somebody with too few walks")   # ticket 53
    h81_lead(c, plain, ann)
    h81_left(h81_copy(c, plain), [], "a trip with no arrangements")
    h81_left(h81_copy(c, plain, **{"with": ["arrangements"]}), [], "a trip with no arrangements, asked for them")
    h81_patch(c, t, deposit=None, duties=H81_ARRANGED["duties"])
    h81_left(h81_copy(c, t), ["kit", "duties"], "with the deposit cleared and duties set")
    h81_ok(h81_post(c, t, "cancel", {}, c.chair), "cancelling")
    h81_left(h81_copy(c, t), ["kit", "duties"], "a cancelled trip")

    def count():
        return len(h81_ok(c.call("GET", "/trips?past=1", None, c.chair), "GET /trips").get("trips") or [])
    before = count()
    for bad in (["arrangement"], ["arrangements", "boats"], ["kit"], "arrangements", [1]):
        h81_no(h81_post(c, full, "copy", {"starts_at": iso(H81_LATER), "with": bad}, c.chair), 400, f"a copy with {bad!r}")
    need(count() == before, "a refused copy made a trip")


@check(83, "r")
def t83r_a_series_has_it_all(c):
    """Ticket 50: every trip of a series has all the details of the call, a date moved as far as the trip.
    The first is copied once, only to show that 83 is built."""
    ids = h81_ok(c.call("POST", "/trips", {"title": "Tuesday walk", "starts_at": iso(START), "places": 8, "repeat": {
        "every_days": 7, "times": 3}, "grade": "easy", "kit": H81_ARRANGED["kit"], "deposit": "20.00",
        "questions": H81_ARRANGED["questions"], "duties": H81_ARRANGED["duties"], "deposit_by": "2027-01-16"}, c.chair),
        "POST /trips with repeat", 201).get("ids")
    need(isinstance(ids, list) and len(ids) == 3, f"a trip repeated three times gave the ids {ids}")
    need("left_out" in h81_copy(c, ids[0]), "the reply of a copy has no `left_out`")
    for n, t in enumerate(ids):
        h81_shows(c, t, {"grade": "easy", "deposit_by": h81_moved(7 * n)["deposit_by"], "series": ids[0], **{
            k: H81_SHOWN[k] for k in ("kit", "deposit_pence", "questions", "duties")}}, f"trip {n + 1} of the series")


@check(83, "s")
def t83s_what_always_came(c):
    """Tickets 09, 02, 17 and 22: title, places, meeting point, contacts and reserve_limit; rooms with their
    price. The first look at the reply is only to show that 83 is built."""
    olive = c.member("Olive Oak", organiser=True)
    t = h81_trip(c, "Hut weekend", places=5, meeting_point="Car park by the church", reserve_limit=2)
    h81_patch(c, t, contacts=[olive.id])
    h81_ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Oak", "beds": 3, "price": "12.50"},
                                                        {"name": "Elm", "beds": 2}]}, c.chair), "setting rooms")

    def look(i):
        v = c.view(i)
        rooms = h81_ok(c.call("GET", f"/trips/{i}/cabins", None, c.chair), "GET /trips/{id}/cabins").get("rooms") or []
        return ({k: v.get(k) for k in ("title", "places", "meeting_point", "contacts", "reserve_limit")},
                sorted((r.get("name"), r.get("beds"), r.get("price_pence")) for r in rooms))
    details = {"title": "Hut weekend", "places": 5, "meeting_point": "Car park by the church", "contacts": [olive.id],
               "reserve_limit": 2}
    for body, rooms in (({}, []), ({"with": ["rooms"]}, [("Elm", 2, None), ("Oak", 3, 1250)])):
        j = h81_copy(c, t, **body)
        need("left_out" in j, "the reply of a copy has no `left_out`")
        need(look(j["id"]) == (details, rooms), f"a copy with {body} has {look(j['id'])}, not {(details, rooms)}")


# ------------------------------------------------------------------- 84 did the kit come back?
H81_KIT = [{"name": "helmet", "count": 4}, {"name": "ice axe", "count": 3}]


def h81_take(c, t, who, name, count=1):
    h81_ok(h81_post(c, t, "kit/take", {"name": name, "count": count}, who), f"{who} taking {count} of {name}")


def h81_returned(c, t, who, member, name, count):
    return h81_post(c, t, "kit/returned", {"member_id": getattr(member, "id", member), "name": name, "count": count}, who)


def h81_lost(c, t, member, name, count, price, paid_by, who=None, **more):
    return h81_post(c, t, "kit/lost", dict({"member_id": getattr(member, "id", member), "name": name, "count": count,
                                            "price": price, "paid_by": getattr(paid_by, "id", paid_by)}, **more), who or c.chair)


def h81_kit(c, t, name):
    """(count, free, taken_by) of an item, as an organiser sees it."""
    rows = h81_ok(c.call("GET", f"/trips/{t}/kit", None, c.chair), "GET /trips/{id}/kit").get("kit") or []
    row = next((k for k in rows if k.get("name") == name), None)
    need(row is not None, f"the trip has no {name}")
    return row.get("count"), row.get("free"), row.get("taken_by") or []


def h81_has(c, t, name, who, want, what):
    """(count, returned, lost, out) for one person."""
    row = next((e for e in h81_kit(c, t, name)[2] if e.get("member_id") == who.id), None)
    need(row is not None, f"{what}: {who} is not in taken_by of {name}")
    for k in ("returned", "lost", "out"):
        need(k in row, f"an entry in taken_by has no `{k}`")
    got = tuple(row.get(k) for k in ("count", "returned", "lost", "out"))
    need(got == want, f"{what}: {who} has taken, returned, lost and out {got}, not {want}")


def h81_out(c):
    j = h81_ok(c.call("GET", "/kit/out", None, c.chair), "GET /kit/out")
    need(isinstance(j.get("out"), list), "GET /kit/out has no list `out`")
    return [tuple(e.get(k, "missing") for k in ("trip_id", "title", "member_id", "name", "item", "count")) for e in j["out"]]


@check(84, "a")
def t84a_brought_back_and_still_out(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Dale")
    t = h81_trip(c, kit=H81_KIT)
    h81_book(c, t, ann, guest_name="Tom Thorn")
    h81_book(c, t, bo)
    h81_book(c, t, cy)
    h81_take(c, t, bo, "helmet")
    h81_take(c, t, ann, "ice axe")
    h81_take(c, t, ann, "helmet", 2)
    h81_lead(c, t, bo)
    early = h81_trip(c, "Early walk", START - days(1), kit=H81_KIT)
    h81_book(c, early, cy)
    h81_take(c, early, cy, "ice axe")
    off = h81_trip(c, "Called off", kit=H81_KIT)
    h81_book(c, off, cy)
    h81_take(c, off, cy, "helmet")
    h81_has(c, t, "helmet", ann, (2, 0, 0, 0), "before the trip starts")
    h81_no(h81_returned(c, t, c.chair, ann, "helmet", 1), 409, "kit brought back before the start")
    need(h81_out(c) == [], "before any trip has started something is out")
    h81_ok(h81_post(c, off, "cancel", {}, c.chair), "cancelling")

    c.set_now(START + hours(6))
    h81_has(c, t, "helmet", ann, (2, 0, 0, 2), "once the trip has started")
    h81_no(h81_returned(c, off, c.chair, cy, "helmet", 1), 409, "kit brought back on a cancelled trip")
    h81_no(h81_returned(c, t, ann, ann, "helmet", 1), 403, "a member who does not lead putting in what came back")
    h81_ok(h81_returned(c, t, bo, ann, "HELMET", 2), "the leader putting in what came back")
    h81_has(c, t, "helmet", ann, (2, 2, 0, 0), "with both brought back")
    h81_ok(h81_returned(c, t, c.chair, ann, "helmet", 1), "putting it right")
    h81_has(c, t, "helmet", ann, (2, 1, 0, 1), "after it was put right")
    need(h81_kit(c, t, "helmet")[:2] == (4, 1), "count or free changed because kit was brought back")
    h81_no(h81_returned(c, t, c.chair, ann, "helmet", 3), 409, "more brought back than was taken")
    for bad in (-1, 1.5, "1", None):
        h81_no(h81_returned(c, t, c.chair, ann, "helmet", bad), 400, f"a count of {bad!r}")
    h81_no(h81_returned(c, 99999, c.chair, ann, "helmet", 1), 404, "a trip that does not exist")
    h81_no(h81_returned(c, t, c.chair, 99999, "helmet", 1), 404, "a member who does not exist")
    h81_no(h81_returned(c, t, c.chair, ann, "rope", 1), 404, "an item the trip does not have")
    h81_has(c, t, "helmet", ann, (2, 1, 0, 1), "after refused calls")

    def out(when, *rows):
        need(h81_out(c) == list(rows), f"{when} what is out is {h81_out(c)}, not {list(rows)}")
    A = [(t, "Ridge walk", ann.id, "Ann Lee", item, 1) for item in ("helmet", "ice axe")]
    B = (t, "Ridge walk", bo.id, "Bo King", "helmet", 1)
    C = (early, "Early walk", cy.id, "Cy Dale", "ice axe", 1)
    out("by trip start, sign-up and the trip's list,", C, *A, B)
    h81_no(c.call("GET", "/kit/out", None, bo), 403, "GET /kit/out by a member who leads")
    h81_leaves(c, cy)
    out("after somebody left the club", C, *A, B)
    h81_ok(h81_returned(c, t, c.chair, ann, "helmet", 2), "bringing back the rest")
    h81_ok(h81_returned(c, t, c.chair, ann, "helmet", 0), "putting it back to none")
    out("with nothing brought back after all,", C, (*A[0][:5], 2), A[1], B)
    h81_ok(h81_returned(c, t, c.chair, bo, "helmet", 1), "bringing one back")
    out("after one came back", C, (*A[0][:5], 2), A[1])


@check(84, "b")
def t84b_lost_and_paid_for(c):
    ann, bo, dee = c.members("Ann Lee", "Bo King", "Dee Moor")
    t = h81_trip(c, kit=H81_KIT)
    h81_book(c, t, ann, guest_name="Tom Thorn")
    h81_book(c, t, bo)
    h81_book(c, t, dee, guest_name="Sue Thorn")
    h81_take(c, t, ann, "helmet", 2)
    h81_take(c, t, bo, "helmet")
    h81_take(c, t, dee, "ice axe", 2)
    h81_lead(c, t, bo)
    h81_no(h81_lost(c, t, ann, "helmet", 1, "30.00", c.chair), 409, "kit lost before the start")
    c.set_now(START + hours(6))
    h81_no(h81_lost(c, t, ann, "helmet", 1, "30.00", c.chair, who=bo), 403, "the leader putting in what is lost")
    ids = []
    new = h81_new(c, lambda: ids.append(h81_ok(h81_lost(c, t, ann, "Helmet", 2, "30.00", c.chair), "POST /trips/{id}/kit/lost")
                                        .get("cost_id")))
    # ticket 31: an organiser's call about one member adds one entry
    need(len(new) == 1 and str(new[0].get("member")).lower() == ann.email and new[0].get("trip_id") == t,
         f"kit lost added {new} to GET /log, not one entry about the member and the trip")
    for _ in range(2):
        ids.append(h81_ok(h81_lost(c, t, dee, "ice axe", 1, "12.50", bo), "kit lost one by one").get("cost_id"))
    need(None not in ids and len(set(ids)) == 3, f"three calls gave the cost_ids {ids}, not one cost for each")

    def costs():
        j = h81_ok(c.call("GET", f"/trips/{t}/costs", None, c.chair), "GET /trips/{id}/costs")
        return {x.get("id"): (str(x.get("description")).lower(), x.get("category"), x.get("amount_pence"), x.get("paid_by"))
                for x in j.get("costs") or []}
    want = {ids[0]: ("lost: helmet", "other", 6000, c.chair.id), ids[1]: ("lost: ice axe", "other", 1250, bo.id),
            ids[2]: ("lost: ice axe", "other", 1250, bo.id)}
    need(costs() == want, f"the costs of lost kit are {costs()}, not {want}")
    j = h81_ok(c.call("GET", f"/trips/{t}/settlement", None, c.chair), "GET /trips/{id}/settlement")
    owes = {s.get("member_id"): s.get("owes_pence") for s in j.get("shares") or [] if s.get("owes_pence")}
    need(owes == {ann.id: 6000, dee.id: 2500}, f"for lost kit people owe {owes}, not each their own wholly")
    h81_has(c, t, "helmet", ann, (2, 0, 2, 0), "with both lost")
    need(h81_kit(c, t, "helmet")[:2] == (4, 1), "count or free changed because kit was lost")

    h81_no(h81_returned(c, t, c.chair, ann, "helmet", 1), 409, "bringing back what is lost")
    h81_no(h81_lost(c, t, ann, "helmet", 1, "30.00", c.chair), 409, "more lost than was taken")
    for body, status in ((dict(count=0), 400), (dict(count=1.5), 400), (dict(price="abc"), 400), (dict(price="-3.00"), 400),
                         (dict(paid_by=None), 400), (dict(paid_by=99999), 400), (dict(name="rope"), 404), (dict(member=99999), 404)):
        args = dict(dict(member=bo, name="helmet", count=1, price="30.00", paid_by=c.chair), **body)
        h81_no(h81_lost(c, t, **args), status, f"kit lost with {body}")
    h81_no(h81_lost(c, 99999, bo, "helmet", 1, "30.00", c.chair), 404, "kit lost on a trip that does not exist")
    need(costs() == want, "a refused call recorded a cost")
    h81_ok(c.call("DELETE", f"/trips/{t}/costs/{ids[0]}", None, c.chair), "deleting a cost")
    h81_has(c, t, "helmet", ann, (2, 0, 2, 0), "after the cost was deleted")
    h81_ok(h81_post(c, t, "settle", {}, c.chair), "settling the costs")
    h81_no(h81_lost(c, t, bo, "helmet", 1, "30.00", c.chair), 409, "kit lost once the accounts are settled")
    h81_ok(h81_returned(c, t, c.chair, bo, "helmet", 1), "kit brought back once the accounts are settled")
    h81_has(c, t, "helmet", bo, (1, 1, 0, 0), "after the accounts were settled")


@check(84, "c", tags=("wording", "export"), start=False, now=at(2027, 4, 20, 12))
def t84c_late_forgotten_and_exported(c):
    """The setting; one kit_late each when the days are over where they live (ticket 01); forgetting; export."""
    path = c.data / "config.json"
    for bad in (0, 61, "7", 2.5, True):
        path.write_text(json.dumps({"kit_back_days": bad}))
        need(not c.start(wait=10), f"the server started with kit_back_days {bad!r}")
        out = c.output().strip()
        need(out and "Traceback" not in out and len(out.splitlines()) == 1,
             f"kit_back_days {bad!r} did not stop the server with one plain line")
    path.write_text(json.dumps({"kit_back_days": 7}))
    c.up()
    kim, rosa, lena, lou = c.members("Kim Asan", "Rosa Diaz", "Lena Lund", "Lou Lamb")
    for p, zone in ((kim, "Asia/Bishkek"), (rosa, "America/Tegucigalpa")):
        h81_ok(c.call("PATCH", "/me", {"timezone": zone}, p), "setting a time zone")
    t = h81_trip(c, "Hut weekend", at(2027, 5, 2, 8), days=2, kit=[{"name": "helmet", "count": 6}, {"name": "ice axe", "count": 2}])
    h81_book(c, t, kim, guest_name="Tom Thorn")
    for p in (rosa, lena, lou):
        h81_book(c, t, p)
        h81_take(c, t, p, "helmet")
    h81_take(c, t, kim, "helmet", 2)
    h81_take(c, t, rosa, "ice axe")
    c.set_now(at(2027, 5, 3, 16))
    h81_ok(h81_returned(c, t, c.chair, lena, "helmet", 1), "bringing one back")
    h81_ok(h81_lost(c, t, lou, "helmet", 1, "30.00", c.chair), "losing one")
    mark = c.mark()
    c.set_now(at(2027, 5, 10, 17, 59))            # the last day is 3 May, and 10 May ends at 18:00Z in Bishkek
    h81_count(c, mark, "kit_late", {}, "a minute before the seven days are over in Bishkek")
    c.set_now(at(2027, 5, 10, 18, 0))
    h81_count(c, mark, "kit_late", {kim: 1}, "when they are over in Bishkek")
    c.set_now(at(2027, 5, 11, 5, 59))
    h81_count(c, mark, "kit_late", {kim: 1}, "a minute before they are over in Roatan")
    c.set_now(at(2027, 5, 11, 6, 0))
    h81_count(c, mark, "kit_late", {kim: 1, rosa: 1}, "when they are over in Roatan")
    c.set_now(at(2027, 5, 20, 12))
    h81_count(c, mark, "kit_late", {kim: 1, rosa: 1}, "days later")
    for p, items in ((kim, ["helmet: 2"]), (rosa, ["helmet: 1", "ice axe: 1"])):
        m = c.since(mark, p, "kit_late")[0]
        got = [x for x in h81_lines(m.get("body")) if x.startswith(("helmet:", "ice axe:"))]
        need("Hut weekend" in h81_text(m), "the kit_late mail does not name the trip")
        need(sorted(got) == items, f"the kit_late mail to {p} has the lines {got}, not {items}")

    out = [(t, "Hut weekend", kim.id, "Kim Asan", "helmet", 2), (t, "Hut weekend", rosa.id, "Rosa Diaz", "helmet", 1),
           (t, "Hut weekend", rosa.id, "Rosa Diaz", "ice axe", 1)]

    def there(d):
        need(h81_out(d) == out, f"in a club started from the export what is out is {h81_out(d)}, not {out}")
        h81_has(d, t, "helmet", lena, (1, 1, 0, 0), "in a club started from the export")
        h81_has(d, t, "helmet", lou, (1, 0, 1, 0), "in a club started from the export")
    h81_leaves(c, rosa)
    h81_again(c, export(c), there)
    h81_again(c, old_export(), lambda d: need(h81_out(d) == [], "in a club started from an older export something is out"))

    def forget():
        return c.call("POST", f"/members/{rosa.id}/forget", {}, c.chair)
    h81_no(forget(), 409, "forgetting a former member with kit out")
    h81_ok(h81_returned(c, t, c.chair, rosa, "helmet", 1), "a former member bringing one back")
    h81_no(forget(), 409, "forgetting a former member with one item still out")
    h81_ok(h81_returned(c, t, c.chair, rosa, "ice axe", 1), "a former member bringing back the other")
    h81_ok(forget(), "forgetting a former member with nothing out")


# --------------------------------------------------------------- 85 a day to change your mind
def h81_until(row, what):
    need("kept_until" in row, f"{what} has no `kept_until`")
    return h81_when(row["kept_until"]) if row["kept_until"] is not None else None


def h81_takers(c, t, name="helmet"):
    """(free, [(member, count, kept_until)])"""
    _, free, rows = h81_kit(c, t, name)
    return free, [(e.get("member_id"), e.get("count"), h81_until(e, "an entry in taken_by")) for e in rows]


def h81_doing(c, t, name="washing up"):
    rows = h81_ok(c.call("GET", f"/trips/{t}/duties", None, c.chair), "GET /trips/{id}/duties").get("duties") or []
    row = next((r for r in rows if r.get("name") == name), None)
    need(row is not None, f"the trip has no duty {name!r}")
    return row.get("free"), [(e.get("member_id"), h81_until(e, "an entry in done_by")) for e in row.get("done_by") or []]


def h81_cars(c, t):
    """[(id, driver, free, kept_until, [(rider, seats, kept_until)])]"""
    rows = h81_ok(c.call("GET", f"/trips/{t}/cars", None, c.chair), "GET /trips/{id}/cars").get("cars") or []
    return [(r.get("id"), r.get("driver_id"), r.get("free"), h81_until(r, "a car"),
             [(x.get("member_id"), x.get("seats"), h81_until(x, "a rider")) for x in r.get("riders") or []]) for r in rows]


def h81_drive(c, t, who, seats=3, starts=START):
    return h81_ok(h81_post(c, t, "cars", {"seats": seats, "from": "the station", "leaves_at": iso(starts - hours(2))}, who),
                  "offering a lift", 201)["id"]


def h81_ride(c, t, car, who, **body):
    return h81_post(c, t, f"cars/{car}/ride", body, who)


def h81_duty(c, t, who, name="washing up"):
    return h81_post(c, t, "duties", {"name": name}, who)


def h81_soon(c, read, want, what):
    """read() is want within the two seconds and a bit that timed work may take."""
    c.wait(lambda: read() == want)
    need(read() == want, f"{what}: {read()}, not {want}")


def h81_set_up(c, title, who, starts=START, places=8, guest=None, count=1):
    """A trip with two helmets and a duty for two; `who` goes and has kit and the duty."""
    t = h81_trip(c, title, starts, places, kit=[{"name": "helmet", "count": 2}], duties=[{"name": "washing up", "people": 2}])
    h81_book(c, t, who, **({"guest_name": guest} if guest else {}))
    h81_take(c, t, who, "helmet", count)
    h81_ok(h81_duty(c, t, who), "taking a duty")
    return t


@check(85, "a")
def t85a_kept_for_a_day(c):
    """Kit, a seat and a duty: kept, there again for whoever comes back, free when the time is over."""
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Dale", "Dee Moor")
    noon = c.now
    t = h81_set_up(c, "Ridge walk", ann)
    for p in (bo, cy, dee):
        h81_book(c, t, p)
    h81_take(c, t, cy, "helmet")
    h81_ok(h81_duty(c, t, cy), "taking a duty")
    car = h81_drive(c, t, bo, 2)
    for p in (ann, cy):
        h81_ok(h81_ride(c, t, car, p), "taking a seat")

    def stands(kit, duty, cars, what):
        need(h81_takers(c, t) == kit, f"{what}: free and taken_by of the kit are {h81_takers(c, t)}, not {kit}")
        need(h81_doing(c, t) == duty, f"{what}: free and done_by of the duty are {h81_doing(c, t)}, not {duty}")
        need(h81_cars(c, t) == cars, f"{what}: the cars are {h81_cars(c, t)}, not {cars}")

    def kept(until, what):
        stands((0, [(cy.id, 1, None), (ann.id, 1, until)]), (0, [(cy.id, None), (ann.id, until)]),
               [(car, bo.id, 0, None, [(cy.id, 1, None), (ann.id, 1, until)])], what)
        need([k.get("free") for k in c.view(t).get("kit") or []] == [0], f"{what}: the trip shows kit that is kept as free")

    # trips that start sooner: in 30 hours, and within the last 24
    near, close = (h81_set_up(c, title, dee, noon + hours(n)) for title, n in (("Near walk", 30), ("Close walk", 20)))
    for trip in (near, close):
        h81_ok(c.dropout(trip, dee), "dropping out")
    need(h81_takers(c, near) == (1, [(dee.id, 1, noon + hours(6))]),
         f"30 hours before the trip kit is kept as {h81_takers(c, near)}, not for 6 hours")
    need(h81_takers(c, close) == (2, []) and h81_doing(c, close) == (2, []), "within the last 24 hours something was kept")

    h81_ok(c.dropout(t, ann), "dropping out")
    kept(noon + hours(24), "after a drop-out at noon")
    h81_no(h81_post(c, t, "kit/take", {"name": "helmet", "count": 1}, dee), 409, "taking kit that is kept for somebody")
    h81_no(h81_duty(c, t, dee), 409, "taking a duty that is kept for somebody")
    h81_no(h81_ride(c, t, car, dee), 409, "taking a seat that is kept for somebody")
    c.set_now(noon + hours(6))
    h81_soon(c, lambda: h81_takers(c, near), (2, []), "24 hours before the near trip its kit")
    h81_book(c, t, ann)
    free, rows = h81_takers(c, t)
    need(free == 0 and set(rows) == {(ann.id, 1, None), (cy.id, 1, None)}, f"back at six, the kit is {rows} with {free} free")
    need(set(h81_doing(c, t)[1]) == {(ann.id, None), (cy.id, None)}, f"back at six, the duty is {h81_doing(c, t)}")
    need([set(x[4]) for x in h81_cars(c, t)] == [{(ann.id, 1, None), (cy.id, 1, None)}], f"back at six, the cars are {h81_cars(c, t)}")
    mine = h81_ok(c.call("GET", f"/trips/{t}/kit", None, ann), "GET /trips/{id}/kit").get("kit") or [{}]
    need(mine[0].get("mine") == 1, "somebody who is back does not have their kit as `mine`")

    # an organiser drops them out, and the time counts from then
    c.set_now(noon + hours(8))
    h81_ok(c.dropout(t, c.chair, member_id=ann.id), "an organiser's drop-out")
    kept(noon + hours(32), "after an organiser's drop-out")
    c.set_now(noon + hours(32) - minutes(1))
    c.quiet(2)
    kept(noon + hours(32), "a minute before the time is over")
    c.set_now(noon + hours(32))
    h81_soon(c, lambda: h81_takers(c, t), (1, [(cy.id, 1, None)]), "when the time is over the kit is")
    stands((1, [(cy.id, 1, None)]), (1, [(cy.id, None)]), [(car, bo.id, 1, None, [(cy.id, 1, None)])], "when the time is over")
    h81_take(c, t, dee, "helmet")
    h81_ok(h81_duty(c, t, dee), "taking a duty that is free again")
    h81_ok(h81_ride(c, t, car, dee), "taking a seat that is free again")
    h81_book(c, t, ann)
    need(ann.id not in [r[0] for r in h81_takers(c, t)[1]], "somebody who came back too late has their kit")


@check(85, "b")
def t85b_cars_mails_and_release(c):
    """car_rider and car_gone go when the time is over, not if they are back; a kept car takes nobody new;
    an organiser can let go of it all at once."""
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Dale", "Dee Moor")
    t = h81_trip(c, starts=START + days(10), kit=[{"name": "helmet", "count": 2}])
    for p in (ann, bo, cy, dee):
        h81_book(c, t, p)
    car = h81_drive(c, t, bo, 3)
    mark = c.mark()
    for p in (ann, cy):
        h81_ok(h81_ride(c, t, car, p), "taking a seat")
    h81_count(c, mark, "car_rider", {bo: 2}, "two riders getting in")

    # a rider: back in time, then not
    mark = c.mark()
    h81_ok(c.dropout(t, ann), "dropping out")
    need([r[0] for x in h81_cars(c, t) for r in x[4]] == [cy.id, ann.id], "the seat of a rider who dropped out is not kept, or not last")
    c.set_now(c.now + hours(5))
    h81_book(c, t, ann)
    c.set_now(c.now + hours(30))
    h81_count(c, mark, "car_rider", {}, "a rider who dropped out and was back in time")
    h81_ok(c.dropout(t, ann), "dropping out")
    c.set_now(c.now + hours(24) - minutes(1))
    h81_count(c, mark, "car_rider", {}, "a rider's drop-out, before the time is over")
    c.set_now(c.now + minutes(1))
    h81_count(c, mark, "car_rider", {bo: 1}, "a rider's drop-out, when the time is over")
    need("Ann" in h81_text(c.since(mark, bo, "car_rider")[0]), "the car_rider mail does not name the rider")
    h81_book(c, t, ann)
    h81_ok(h81_ride(c, t, car, ann), "taking a seat again")

    # the driver: riders keep their seats and may get out, nobody new gets in
    mark = c.mark()
    until = c.now + hours(24)
    h81_ok(c.dropout(t, bo), "dropping out")
    got = [(x[0], x[1], x[3], {r[0]: r[2] for r in x[4]}) for x in h81_cars(c, t)]
    want = [(car, bo.id, until, {cy.id: None, ann.id: None})]
    need(got == want, f"the car of a driver who dropped out is {got}, not {want}")
    h81_no(h81_ride(c, t, car, dee), 409, "getting into a car that is kept")
    h81_ok(h81_ride(c, t, car, cy, ride=False), "getting out of a car that is kept")
    own = h81_drive(c, t, dee, 1, START + days(10))
    need([x[0] for x in h81_cars(c, t)] == [own, car], "a car that is kept does not come last")
    c.set_now(until - minutes(1))
    h81_count(c, mark, "car_gone", {}, "a driver's drop-out, before the time is over")
    c.set_now(until)
    h81_count(c, mark, "car_gone", {ann: 1}, "a driver's drop-out, when the time is over")
    need([x[0] for x in h81_cars(c, t)] == [own], "the car is still there when the time is over")

    # an organiser lets go
    h81_ok(h81_ride(c, t, own, ann), "taking a seat")
    h81_take(c, t, dee, "helmet")
    mark = c.mark()
    h81_ok(c.dropout(t, dee), "dropping out")
    need(h81_takers(c, t)[0] == 1, "the kit of somebody who has just dropped out is free")

    def release(who, p):
        return h81_post(c, t, "kept/release", {"member_id": p.id}, who)
    h81_no(release(cy, dee), 403, "a member releasing what is kept")
    h81_no(release(c.chair, cy), 409, "releasing for somebody for whom nothing is kept")
    h81_count(c, mark, "car_gone", {}, "before it is released")
    h81_ok(release(c.chair, dee), "POST /trips/{id}/kept/release")
    need(h81_takers(c, t) == (2, []) and h81_cars(c, t) == [], "what was released is not free at once")
    h81_count(c, mark, "car_gone", {ann: 1}, "when it is released")
    h81_no(release(c.chair, dee), 409, "releasing twice")
    c.set_now(c.now + hours(25))
    h81_count(c, mark, "car_gone", {ann: 1}, "a day after it was released")
    h81_book(c, t, dee)
    need(h81_takers(c, t) == (2, []), "somebody who came back after the release has their kit")


@check(85, "c", tags=("wording", "export"))
def t85c_what_is_not_kept(c):
    """Less for a smaller booking, nothing for somebody waiting, by another way out, or on a cancelled trip;
    the sheet and the export."""
    ann, bo, cy, dee, eve, finn, gil = c.members("Ann Lee", "Bo King", "Cy Dale", "Dee Moor", "Eve Eck", "Finn Frost", "Gil Gray")
    until = c.now + hours(24)
    # with a guest, then without
    t = h81_set_up(c, "Ridge walk", ann, guest="Tom Thorn", count=2)
    h81_book(c, t, bo)
    car = h81_drive(c, t, bo, 3)
    h81_ok(h81_ride(c, t, car, ann), "taking two seats")
    h81_ok(c.dropout(t, ann), "dropping out")
    need(h81_takers(c, t) == (0, [(ann.id, 2, until)]), f"kit of somebody with a guest is kept as {h81_takers(c, t)}")
    text = h81_ok(c.call("GET", f"/trips/{t}/sheet", None, c.chair), "GET /trips/{id}/sheet").get("text")
    lines = [x.lower() for x in h81_lines(text)]
    need("kit: none" in lines and "washing up: nobody" in lines, f"the sheet counts what is only kept: {lines}")

    def there(d):
        need(h81_takers(d, t) == (0, [(ann.id, 2, until)]) and h81_doing(d, t) == (1, [(ann.id, until)]),
             "a club started from the export does not have what is kept and until when")
        d.set_now(until)
        h81_soon(d, lambda: (h81_takers(d, t), h81_doing(d, t)), ((2, []), (2, [])), "after the import, when the time is over")
    h81_again(c, export(c), there)
    h81_again(c, old_export(), lambda d: need(d.view(1).get("id") == 1, "the trips of an older export did not come back"))
    h81_book(c, t, ann)
    need(h81_takers(c, t) == (1, [(ann.id, 1, None)]), f"back without the guest they have {h81_takers(c, t)}, not one helmet")
    need([(x[2], x[4]) for x in h81_cars(c, t)] == [(2, [(ann.id, 1, None)])], f"back without the guest the cars are {h81_cars(c, t)}")

    # only waiting when the time comes
    small = h81_set_up(c, "Small walk", cy, places=1)
    h81_book(c, small, bo, "waiting")
    h81_ok(c.dropout(small, cy), "dropping out")
    h81_book(c, small, cy, "waiting")
    need(h81_takers(c, small) == (1, [(cy.id, 1, until)]), f"while they wait it is kept as {h81_takers(c, small)}")

    # leaving the club, and a cancelled trip, while things are kept
    left, off = h81_set_up(c, "Left walk", dee), h81_set_up(c, "Off walk", eve)
    for trip, p in ((left, dee), (off, eve)):
        h81_ok(c.dropout(trip, p), "dropping out")
        need(h81_takers(c, trip) == (1, [(p.id, 1, until)]), f"after a drop-out kit is kept as {h81_takers(c, trip)}")
    h81_leaves(c, dee)
    need((h81_takers(c, left), h81_doing(c, left)) == ((2, []), (2, [])), "something is still kept for somebody who left the club")
    h81_ok(h81_post(c, off, "cancel", {}, c.chair), "cancelling")
    need((h81_takers(c, off), h81_doing(c, off)) == ((2, []), (2, [])), "something is still kept on a cancelled trip")
    h81_ok(h81_post(c, off, "restore", {}, c.chair), "restoring")
    h81_book(c, off, eve)
    need(h81_takers(c, off) == (2, []), "on a restored trip somebody has the kit that was kept before it was cancelled")

    # another way out than dropping out
    for title, p in (("Transfer walk", finn), ("Leaving walk", gil)):
        trip = h81_set_up(c, title, p)
        if p is finn:
            h81_ok(h81_post(c, trip, "transfer", {"to": left}, p), "changing to another trip")
        else:
            h81_leaves(c, p)
        need((h81_takers(c, trip), h81_doing(c, trip)) == ((2, []), (2, [])), f"something is kept on the {title.lower()}")

    c.set_now(until)
    h81_soon(c, lambda: (h81_takers(c, small), h81_doing(c, small)), ((2, []), (2, [])), "for somebody only waiting, when the time comes")


@check(85, "r")
def t85r_jobs_and_bed_at_once(c):
    """Tickets 31, 06 and 03: the leader's job, the cook's job and the bed go at the moment of the drop-out.
    The helmet is there only to show that 85 is built."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h81_trip(c, kit=[{"name": "helmet", "count": 2}])
    h81_ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Attic", "beds": 1}]}, c.chair), "setting rooms")
    for p in (ann, bo):
        h81_book(c, t, p)
    h81_take(c, t, ann, "helmet")
    h81_lead(c, t, ann)
    meal = h81_meal(c, t, "Stew", cook=ann)

    def in_bed():
        j = h81_ok(c.call("GET", f"/trips/{t}/cabins", None, c.chair), "GET /trips/{id}/cabins")
        return [o.get("member_id") for r in j.get("rooms") or [] for o in r.get("occupants") or []]
    need(in_bed() == [ann.id], "the first to sign up does not have the only bed")
    mark = c.mark()
    h81_ok(c.dropout(t, ann), "dropping out")
    need(h81_takers(c, t)[0] == 1, "after a drop-out the kit is free at once")
    v = c.view(t)
    need(v.get("leader_id", 0) is None and v.get("leader_name", 0) is None, "somebody who dropped out is still the leader")
    need([m.get("cook", 0) for m in h81_meals(c, t) if m.get("id") == meal] == [None], "somebody who dropped out is still the cook")
    h81_soon(c, in_bed, [bo.id], "in the only bed after the drop-out")
    for kind in ("leader_gone", "meal_cook_gone"):
        h81_count(c, mark, kind, {c.chair: 1}, "at the moment of the drop-out")


@check(85, "s", tags=("wording",), config={"dropout_alert_days": 14})
def t85s_the_alert_at_once(c):
    """Ticket 58: dropout_alert goes at the moment of the drop-out and names what they had taken on; nothing
    more of it when the 24 hours are over. The helmet is there only to show that 85 is built."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h81_trip(c, kit=[{"name": "helmet", "count": 2}], duties=[{"name": "washing up", "people": 1}, {"name": "bins", "people": 1}])
    for p in (ann, bo):
        h81_book(c, t, p)
    h81_take(c, t, ann, "helmet")
    h81_drive(c, t, ann)
    for name in ("bins", "washing up"):
        h81_ok(h81_duty(c, t, ann, name), "taking a duty")
    mark = c.mark()
    h81_ok(c.dropout(t, ann), "dropping out")
    need(h81_takers(c, t)[0] == 1, "after a drop-out the kit is free at once")
    h81_count(c, mark, "dropout_alert", {c.chair: 1}, "at the moment of the drop-out")
    lines = h81_lines(c.since(mark, c.chair, "dropout_alert")[0].get("body"))
    need("Was: driver, washing up, bins" in lines, f"the dropout_alert has not the line 'Was: driver, washing up, bins': {lines}")
    c.set_now(c.now + hours(24) + minutes(1))
    h81_count(c, mark, "dropout_alert", {c.chair: 1}, "when the 24 hours are over")
