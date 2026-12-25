"""Checks for tickets 86 to 90: the mail I have had, a copy for yourself, a poll for the day, more than one
guest, and what our leaders have done. Long-range tickets: 86 (T86r, T86s), 87 (T87r, T87s) and 89 (T89r, T89s)."""
import json
import tempfile
from pathlib import Path

from lib import *  # noqa: F401,F403

H86_BISHKEK, H86_ROATAN = "Asia/Bishkek", "America/Tegucigalpa"
H86_DESK = "desk@club.example"


# ----------------------------------------------------------------------------------- helpers
def h86_done(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h86_refused(reply, status, what):
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    if status in (400, 409):
        need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(),
             f"{what}: the refusal has no message")


def h86_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h86_lines(text):
    return [line.strip() for line in str(text).splitlines() if line.strip()]


def h86_trip(c, title="Ridge walk", starts=START, places=8, **extra):
    return h86_done(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **extra),
                           c.chair), f"POST /trips with {sorted(extra)}", 201)["id"]


def h86_patch(c, t, **body):
    h86_done(c.call("PATCH", f"/trips/{t}", body, c.chair), f"PATCH /trips/{{id}} with {sorted(body)}")


def h86_post(c, path, body=None, who=None, status=200):
    return h86_done(c.call("POST", path, body or {}, who or c.chair), f"POST {path} by {who or c.chair}", status)


def h86_book(c, t, who, status="going", by=None, **body):
    if by:
        body["member_id"] = who.id
    j = h86_done(c.signup(t, by or who, **body), f"signing up {who} with {sorted(body)}")
    need(j.get("status") == status, f"{who} signed up and is {j.get('status')!r}, not {status!r}")


def h86_lead(c, t, who):
    h86_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": who.id}, c.chair), f"naming {who} the leader")


def h86_remove(c, who):
    h86_done(c.call("DELETE", f"/members/{who.id}", None, c.chair), f"removing {who}")


def h86_zoned(c, name, zone):
    p = c.member(name)
    h86_done(c.call("PATCH", "/me", {"timezone": zone}, p), "PATCH /me with a time zone")
    return p


def h86_cost(c, t, amount, paid_by, **more):
    return h86_post(c, f"/trips/{t}/costs", dict({"description": "Hut", "amount": amount, "paid_by": paid_by.id}, **more),
                    status=201)["id"]


def h86_register(c, t, **lists):
    h86_done(c.call("PUT", f"/trips/{t}/register", lists, c.chair), "PUT /trips/{id}/register")


def h86_stars(c, t, who, stars):
    h86_done(c.call("PUT", f"/trips/{t}/feedback", {"stars": stars}, who), f"{who} giving stars")


def h86_log(c):
    j = ok(c.call("GET", "/log", None, c.chair), 200)
    rows = next((v for v in j.values() if isinstance(v, list)), None)
    need(rows is not None, "GET /log has no list of entries")
    return [e for e in rows if isinstance(e, dict)]


def h86_new_entries(before, after):
    left, fresh = [json.dumps(e, sort_keys=True) for e in before], []
    for e in after:
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            fresh.append(e)
    return fresh


def h86_same(p):
    """The same person for another club, without the session of this one."""
    return Person(p.name, p.email, p.phone, p.id)


def h86_imported(c, doc, fn, config=None, now=None):
    """fn(club) on a new server started on an empty folder with doc as IMPORT_FILE."""
    path = Path(tempfile.mkdtemp(prefix="club-import-")) / "import.json"
    path.write_text(json.dumps(doc))
    d = Club(c.build, env=dict(c.env, IMPORT_FILE=str(path)), config=config, now=now or c.now)
    try:
        d.up()
        return fn(d)
    finally:
        d.close()


def h86_got(c, mark, who, kind, why):
    need(c.wait(lambda: c.since(mark, who, kind)), why)
    return c.since(mark, who, kind)[-1]


def h86_only(c, mark, kind, people, when):
    """One mail of this kind to each of `people` (Persons or addresses) and to nobody else."""
    want = sorted((p.email if isinstance(p, Person) else p).lower() for p in people)

    def to():
        return sorted(str(m.get("to")).strip().lower() for m in c.since(mark, kind=kind))
    c.wait(lambda: len(to()) >= len(want))
    c.quiet(1.2)
    need(to() == want, f"{when}: mails of kind {kind} went to {to()}, not to {want}")


# ------------------------------------------------------------------------------ 86 the mail I have had
def h86_mail(c, who, query=""):
    j = h86_done(c.call("GET", "/me/mail" + query, None, who), f"GET /me/mail{query} by {who}")
    rows = j.get("mails")
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "GET /me/mail has no list `mails`")
    for r in rows:
        for key in ("id", "at", "kind", "trip_id", "subject", "body", "sent"):
            need(key in r, f"a mail in GET /me/mail has no `{key}`")
    return rows


def h86_ids(rows):
    return [r["id"] for r in rows]


def h86_plain(rows):
    return [(r["id"], r["at"], r["kind"], r["trip_id"], r["subject"], r["body"], r["sent"]) for r in rows]


def h86_wait_rows(c, who, kinds):
    """The list once it has mails of exactly these kinds, the latest first."""
    c.wait(lambda: [r["kind"] for r in h86_mail(c, who)] == kinds)
    rows = h86_mail(c, who)
    need([r["kind"] for r in rows] == kinds, f"GET /me/mail of {who} has the kinds {[r['kind'] for r in rows]}, not {kinds}")
    return rows


@check(86, "a", config={"club_contact": "pia.penn@members.example"})
def t86a_the_list(c):
    """What was sent, the latest first, each once though it went to two addresses (ticket 67); the filters; no
    login links; nothing of anybody else's, and nothing that went to the club contact."""
    a, b, pia, x = c.members("Ann Lee", "Bo King", "Pia Penn", "Xena Xu")
    quin = c.member("Quin Quay", organiser=True)
    need(h86_mail(c, a) == [], "a member who has only had a login link has mail in their list")
    h86_done(c.call("PATCH", "/me", {"second_email": "ann.home@post.example"}, a), "PATCH /me with second_email")
    mark = c.mark()
    ridge, river = h86_trip(c), h86_trip(c, "River walk", START + days(10))
    h86_book(c, ridge, a, by=c.chair)
    c.set_now(T0 + hours(1))
    h86_post(c, f"/trips/{ridge}/messages", {"text": "Bring gaiters.", "to": "going"}, status=201)
    c.set_now(T0 + hours(2))
    h86_book(c, river, a, by=c.chair)
    rows = h86_wait_rows(c, a, ["booked", "message", "booked"])
    need([r["at"] for r in rows] == [iso(T0 + hours(n)) for n in (2, 1, 0)], f"the mails have the times {[r['at'] for r in rows]}")
    c.set_now(REMIND + minutes(1))
    rows = h86_wait_rows(c, a, ["reminder", "booked", "message", "booked"])
    need([r["trip_id"] for r in rows] == [ridge, river, ridge, ridge], f"the mails have the trip_ids {[r['trip_id'] for r in rows]}")
    need(all(r["sent"] is True for r in rows) and len(set(h86_ids(rows))) == 4, "a mail that was delivered is not `sent`, or two have one id")
    out = [(m.get("kind"), m.get("subject"), m.get("body")) for m in c.since(mark, a) if m.get("kind") != "login"]
    need(sorted((r["kind"], r["subject"], r["body"]) for r in rows) == sorted(out), "the texts in GET /me/mail are not those that were sent")
    for query, want in (("?kind=reminder", rows[:1]), ("?kind=booked", [rows[1], rows[3]]), ("?kind=nonsense", []), ("?kind=login", []),
                        (f"?trip_id={river}", [rows[1]]), (f"?trip_id={ridge}&kind=booked", [rows[3]]),
                        (f"?kind=reminder&trip_id={river}", [])):
        got = h86_mail(c, a, query)
        need(h86_ids(got) == h86_ids(want), f"GET /me/mail{query} lists {h86_ids(got)}, not {h86_ids(want)}")
    h86_refused(c.call("GET", "/me/mail?trip_id=ridge", None, a), 400, "GET /me/mail?trip_id=ridge")

    alone = h86_trip(c, "Lonely walk", START + days(5))
    h86_patch(c, alone, contacts=[quin.id])
    h86_book(c, alone, b)
    h86_lead(c, alone, b)
    h86_remove(c, quin)
    mark = c.mark()
    h86_done(c.dropout(alone, b), "the leader dropping out")
    h86_got(c, mark, pia, "leader_gone", "with no contact left the club contact got no leader_gone")
    c.quiet(1)
    need(h86_mail(c, pia) == [], "a mail to the club contact is in the list of the member whose address that is")
    need(h86_mail(c, x) == [], "somebody who was never mailed has mail in their list")
    for who in (b, c.chair):
        need(not {(r["kind"], r["subject"], r["body"]) for r in h86_mail(c, who)} & set(out), f"{who} has a mail to Ann in their list")


@check(86, "b", tags=("wording",))
def t86b_it_stays_as_sent_and_comes_again(c):
    """No later change of the trip or of a name touches it; `again` sends it once more and adds nothing."""
    a, b = c.members("Ann Lee", "Bo King")
    olive = c.member("Olive Oak", organiser=True)
    t = h86_trip(c)
    h86_mail(c, a)
    h86_book(c, t, b)
    h86_book(c, t, a, by=c.chair)
    h86_lead(c, t, b)
    c.set_now(T0 + hours(1))
    h86_post(c, f"/trips/{t}/messages", {"text": "Bring gaiters."}, b, 201)
    first = h86_wait_rows(c, a, ["message", "booked"])
    need("Bo K." in first[0]["body"] and "Bring gaiters." in first[0]["body"], "the message in the list has not its text and its sender")

    def unchanged(when):
        rows = h86_mail(c, a)
        need(h86_plain([r for r in rows if r["id"] in h86_ids(first)]) == h86_plain(first), f"{when}, the mails of before are not as they were")
        return rows
    c.set_now(T0 + hours(2))
    h86_done(c.call("PATCH", "/me", {"known_as": "Robbie"}, b), "PATCH /me with known_as")
    h86_patch(c, t, title="Valley stroll", starts_at=iso(START + hours(3)))
    unchanged("after a new title, a new time and a new name")
    c.set_now(T0 + hours(3))
    h86_post(c, f"/trips/{t}/cancel")
    unchanged("after the trip was cancelled")
    h86_done(c.call("DELETE", f"/trips/{t}", None, c.chair), "DELETE /trips/{id}")
    c.quiet(1)
    rows = unchanged("after the trip was deleted")
    need(set(h86_ids(first)) <= set(h86_ids(h86_mail(c, a, f"?trip_id={t}"))), "the mails about a deleted trip are not found by its number")

    c.set_now(T0 + hours(4))
    mark, log, one = c.mark(), h86_log(c), first[0]
    h86_done(c.call("POST", f"/me/mail/{one['id']}/again", {}, a), "POST /me/mail/{id}/again")
    h86_only(c, mark, "message", [a], "a mail asked for again")
    m = c.since(mark, a, "message")[0]
    need((m.get("subject"), m.get("body")) == (one["subject"], one["body"]), f"the mail sent again reads {h86_text(m)!r}")
    need(h86_plain(h86_mail(c, a)) == h86_plain(rows), "after sending one again the list is not as it was")
    fresh = h86_new_entries(log, h86_log(c))      # ticket 65: whoever makes the call
    need(len(fresh) == 1 and str(fresh[0].get("by")).lower() == a.email and fresh[0].get("member") == a.email,
         f"sending a mail again added {fresh} to GET /log, not one entry by and about the caller")
    need(h86_mail(c, olive) == [], "an organiser who was never mailed has mail in their list")
    mark = c.mark()
    h86_refused(c.call("POST", f"/me/mail/{one['id']}/again", {}, olive), 404, "an organiser asking for a member's mail again")
    h86_refused(c.call("POST", "/me/mail/999999/again", {}, a), 404, "asking again for a mail that does not exist")
    c.quiet(1)
    need(not c.since(mark, kind="message"), "a refused call sent the mail")


@check(86, "c", tags=("export",))
def t86c_not_delivered_export_and_ninety_days(c):
    """`sent` while the outbox cannot be written to, and after; the export; the end after 90 days."""
    a = c.member("Ann Lee")
    t = h86_trip(c)
    need(h86_mail(c, a) == [], "a member who has only had a login link has mail in their list")
    # the post cannot deliver: a file stands where the folder for outgoing mail should be
    box, away = c.data / "outbox", c.data / "outbox-away"
    box.rename(away)
    box.write_text("")
    h86_book(c, t, a, by=c.chair)
    c.wait(lambda: [r["sent"] for r in h86_mail(c, a)] == [False])
    rows = h86_mail(c, a)
    need([(r["kind"], r["sent"]) for r in rows] == [("booked", False)], f"a mail that could not be delivered is listed as {rows}")
    box.unlink()
    away.rename(box)
    mark, booked = c.mark(), rows[0]["id"]
    h86_done(c.call("POST", f"/me/mail/{booked}/again", {}, a), "POST /me/mail/{id}/again")
    h86_only(c, mark, "booked", [a], "a mail that had not been delivered, asked for again")
    need(c.wait(lambda: [(r["id"], r["sent"]) for r in h86_mail(c, a)] == [(booked, True)]), "once it is delivered the mail is not `sent`")

    c.set_now(T0 + hours(2))
    word = "gorse-and-heather"
    h86_post(c, f"/trips/{t}/messages", {"text": f"The password is {word}."}, status=201)
    c.wait(lambda: len(h86_mail(c, a)) == 2)
    c.set_now(T0 + hours(3))
    h86_post(c, f"/trips/{t}/cancel")
    h86_done(c.call("DELETE", f"/trips/{t}", None, c.chair), "DELETE /trips/{id}")     # the message now lives in the mail alone
    c.wait(lambda: len(h86_mail(c, a)) == 3)
    rows, doc = h86_mail(c, a), export(c)
    need([r["kind"] for r in rows][1:] == ["message", "booked"] and word in json.dumps(doc), "the mail is not in the list and in the export")
    h86_imported(c, doc, lambda d: need(h86_plain(h86_mail(d, h86_same(a))) == h86_plain(rows), "after export and import the list is another"))
    anna = Person("Anna Ash", "anna.ash@members.example", "")
    h86_imported(c, old_export(), lambda d: need(h86_mail(d, anna) == [], "somebody in an older export has mail"))

    c.set_now(T0 + days(90) - minutes(1))
    c.quiet(1)
    need(booked in h86_ids(h86_mail(c, a)), "a mail was gone before its 90 days were over")
    c.set_now(T0 + days(90) + minutes(1))
    need(c.wait(lambda: booked not in h86_ids(h86_mail(c, a))), "a mail is still there after 90 days")
    need(rows[1]["id"] in h86_ids(h86_mail(c, a)), "a mail written two hours later went with it")
    h86_refused(c.call("POST", f"/me/mail/{booked}/again", {}, a), 404, "asking again for a mail older than 90 days")
    c.set_now(T0 + days(90) + hours(2) + minutes(1))
    need(c.wait(lambda: rows[1]["id"] not in h86_ids(h86_mail(c, a))), "a mail is still there after 90 days")
    need(word not in json.dumps(export(c)), "the export still has a mail older than 90 days")


@check(86, "r", tags=("wording", "export"))
def t86r_the_forgotten_are_not_in_kept_mail(c):
    """Ticket 60: the name, address and phone of somebody forgotten are nowhere, not even in the mail that
    named them in full (ticket 24)."""
    a, bob = c.members("Ann Lee", "Bob Stone")
    t = h86_trip(c)
    h86_mail(c, a)
    c.fill(t, a, bob)
    c.set_now(START + days(1))
    h86_cost(c, t, "20.00", bob)
    h86_post(c, f"/trips/{t}/settle")
    need(c.wait(lambda: h86_mail(c, a, "?kind=owe")), "the owe mail is not in the payer's list")
    need("Bob Stone" in h86_text(h86_mail(c, a, "?kind=owe")[0]), "the owe mail does not name the payee in full")
    h86_post(c, f"/trips/{t}/settlement/paid", {"from": a.id, "to": bob.id})
    h86_remove(c, bob)
    h86_post(c, f"/members/{bob.id}/forget")
    need(h86_mail(c, a, "?kind=owe"), "the payer's own mail went when the payee was forgotten")
    places = (("the export", json.dumps(export(c), ensure_ascii=False)),
              ("Ann's GET /me/mail", json.dumps(h86_mail(c, a), ensure_ascii=False)))
    for where, text in places:
        for word in ("Bob Stone", bob.email, bob.phone):
            need(word.lower() not in text.lower(), f"{where} still has {word!r} after they were forgotten")


@check(86, "s")
def t86s_a_merge_brings_the_mail(c):
    """Ticket 59: everything the club keeps under the double is now of the one who stays, their mail too."""
    stay, double = c.members("Jo Hill", "Jo Work")
    t = h86_trip(c)
    h86_mail(c, stay)
    h86_book(c, t, double)
    c.set_now(REMIND + minutes(1))
    h86_got(c, (), double, "reminder", "the double was not reminded two days before the trip")
    h86_post(c, f"/members/{double.id}/merge", {"into": stay.id})
    rows = h86_mail(c, stay, "?kind=reminder")
    need([r["trip_id"] for r in rows] == [t], f"after the merge the one who stays has the reminders {rows}, not the one the double had")


# ---------------------------------------------------------------------------- 87 a copy for yourself
def h86_copies(c, who, value):
    h86_done(c.call("PATCH", "/me", {"own_copies": value}, who), f"PATCH /me with own_copies {value}")


def h86_has_copies(c, who, value, when):
    got = h86_done(c.call("GET", "/me", None, who), "GET /me").get("own_copies", "missing")
    need(got is value, f"{when}, own_copies of {who} is {got!r}, not {value}")


def h86_ring(c, who):
    h86_done(c.call("PUT", "/me/emergency", {"name": "Pat Penn", "phone": "07700 955555"}, who), "PUT /me/emergency")


def h86_meal(c, t, name="Chilli"):
    return h86_post(c, f"/trips/{t}/meals", {"name": name, "kind": "dinner", "ingredients": [{"item": "rice", "per_person": 100,
                                                                                             "unit": "g"}]}, status=201)["id"]


def h86_message(c, t, who, **more):
    h86_post(c, f"/trips/{t}/messages", dict({"text": "Bring gaiters."}, **more), who, 201)


@check(87, "a")
def t87a_what_one_sends_to_many(c):
    """The sender of a message, a menu, a request for what is missing or a notice has it too, when they are
    among those it is for, and is counted."""
    a, b, w = c.members("Ann Lee", "Bo King", "Wanda Wren")
    t = h86_trip(c, places=3)
    c.fill(t, a, b, c.chair)
    h86_book(c, t, w, "waiting")
    h86_lead(c, t, a)
    mark = c.mark()
    h86_message(c, t, c.chair, to="going")
    h86_only(c, mark, "message", [a, b, c.chair], "an organiser who is going wrote to those going")
    texts = [m.get("body", "") for m in c.since(mark, kind="message")]
    need(all("Bring gaiters." in x for x in texts), "a message went out without its text")
    mark = c.mark()
    h86_message(c, t, a)
    h86_only(c, mark, "message", [a, b, c.chair], "the leader wrote to those going")
    mark = c.mark()
    h86_message(c, t, c.chair, to="waiting")
    h86_only(c, mark, "message", [w], "an organiser who is going wrote to those waiting")

    # what is missing: the caller's own too, and nothing for somebody from whom nothing is
    h86_ring(c, b)
    mark = c.mark()
    j = h86_post(c, f"/trips/{t}/missing/ask")
    need(j.get("asked") == 2, f"with something missing from the caller and one other, `asked` is {j.get('asked')!r}, not 2")
    h86_only(c, mark, "missing", [a, c.chair], "the caller and one other have no emergency contact")
    mark = c.mark()
    need(h86_post(c, f"/trips/{t}/missing/ask").get("asked") == 0, "asking again within 24 hours counts somebody")
    h86_only(c, mark, "missing", [], "asking again within 24 hours")

    h86_meal(c, t)
    mark = c.mark()
    j = h86_post(c, f"/trips/{t}/menu")
    need(j.get("sent") == 3, f"with the sender among the three people going, `sent` is {j.get('sent')!r}, not 3")
    h86_only(c, mark, "menu", [a, b, c.chair], "an organiser who is going sent the menu")

    h86_done(c.call("PUT", f"/trips/{t}/board/tell", {"tell": True}, b), "PUT /trips/{id}/board/tell")
    mark = c.mark()
    h86_post(c, f"/trips/{t}/board", {"text": "Spare crampons?"}, b, 201)
    h86_only(c, mark, "board", [b], "somebody who asked for notices by mail put one up")
    mark = c.mark()
    h86_post(c, f"/trips/{t}/board", {"text": "Yes, size 39."}, w, 201)
    h86_only(c, mark, "board", [b], "somebody who did not ask for notices put one up")


@check(87, "b", tags=("wording",))
def t87b_what_one_does_for_oneself(c):
    """transferred, guest_off, duty, car_rider, car_gone, part_paid and, by the general rule, signups_open; nothing
    for a call that changes nothing or is refused."""
    a, b, d = c.members("Ann Lee", "Bo King", "Cy Dale")
    t, other = h86_trip(c, duties=[{"name": "washing up", "people": 3}]), h86_trip(c, "River walk", START + days(3))
    full = h86_trip(c, "Small hut", START + days(6), places=1, reserve_limit=0)
    h86_book(c, full, d)
    h86_book(c, t, a)
    h86_book(c, t, b, guest_name="Tom Gale")
    h86_book(c, t, c.chair)
    mark = c.mark()
    h86_refused(c.call("POST", f"/trips/{t}/transfer", {"to": full}, a), 409, "changing to a trip that is full")
    h86_only(c, mark, "transferred", [], "a change to another trip was refused")
    h86_post(c, f"/trips/{t}/transfer", {"to": other}, a)
    h86_only(c, mark, "transferred", [a], "a member changed to another trip themselves")
    text = h86_text(c.since(mark, a, "transferred")[0])
    need("Ridge walk" in text and "River walk" in text, "the transferred mail does not name both trips")
    need(not [m for m in c.since(mark, a) if m.get("kind") in ("booked", "waiting", "dropped")], "a booked, waiting or dropped mail came besides")

    mark = c.mark()
    h86_post(c, f"/trips/{t}/guest/remove", {}, b)
    h86_only(c, mark, "guest_off", [b], "a member took off their own guest")
    need("Tom Gale" in h86_text(c.since(mark, b, "guest_off")[0]), "the guest_off mail does not name the guest")

    for take in (True, False):
        mark = c.mark()
        for _ in range(2):                      # the second time changes nothing
            h86_post(c, f"/trips/{t}/duties", {"name": "washing up", "take": take}, b)
        h86_only(c, mark, "duty", [b], f"a member did take {take} for their own duty, twice")
        need("washing up" in h86_text(c.since(mark, b, "duty")[0]).lower(), "the duty mail does not name the duty")

    # cars: the driver, then the rider, is the organiser who does it
    h86_book(c, t, d)
    lift = {"seats": 3, "from": "the station", "leaves_at": iso(START - hours(2))}
    car = h86_post(c, f"/trips/{t}/cars", lift, status=201)["id"]
    h86_post(c, f"/trips/{t}/cars/{car}/ride", {}, d)
    mark = c.mark()
    h86_post(c, f"/trips/{t}/transfer", {"to": other, "member_id": d.id})     # free at once, after ticket 85 too
    h86_only(c, mark, "car_rider", [c.chair], "an organiser who drives moved their rider to another trip")
    h86_done(c.call("DELETE", f"/trips/{t}/cars/{car}", None, c.chair), "taking the car away")
    car = h86_post(c, f"/trips/{t}/cars", lift, b, 201)["id"]
    h86_post(c, f"/trips/{t}/cars/{car}/ride")
    mark = c.mark()
    h86_done(c.call("DELETE", f"/trips/{t}/cars/{car}", None, c.chair), "an organiser taking a car away")
    h86_only(c, mark, "car_gone", [c.chair], "an organiser took away the car they had a seat in")

    later = h86_trip(c, "Hut weekend", START + days(40), opens_on="2027-02-10")
    h86_post(c, f"/trips/{later}/watch")
    mark = c.mark()
    h86_patch(c, later, opens_on=None)
    h86_only(c, mark, "signups_open", [c.chair], "an organiser who had asked to be told opened the trip")

    c.set_now(START + hours(3))
    h86_cost(c, t, "20.00", c.chair)
    h86_post(c, f"/trips/{t}/settle")
    mark = c.mark()
    h86_post(c, f"/trips/{t}/settlement/paid", {"from": b.id, "to": c.chair.id, "amount": "4.00"})
    h86_only(c, mark, "part_paid", [c.chair], "an organiser marked a part paid to themselves")


@check(87, "c", tags=("export",), config={"dropout_alert_days": 20, "club_contact": H86_DESK})
def t87c_own_copies(c):
    """The switch, its default and its refusals; false is the old rule for that member alone; mail for contacts is
    as ticket 68 left it; the export."""
    a, b, d = c.members("Ann Lee", "Bo King", "Cy Dale")
    h86_has_copies(c, a, True, "at first")
    for bad in ("no", 1, 0, None, []):
        h86_refused(c.call("PATCH", "/me", {"own_copies": bad, "known_as": "Nan"}, a), 400, f"own_copies {bad!r}")
    me = h86_done(c.call("GET", "/me", None, a), "GET /me")
    need(me.get("own_copies") is True and me.get("known_as") is None, "a refused PATCH /me changed something")
    h86_done(c.call("PATCH", "/me", {"own_copies": False, "timezone": H86_BISHKEK}, a), "PATCH /me with own_copies and a time zone")
    me = h86_done(c.call("GET", "/me", None, a), "GET /me")
    need((me.get("own_copies"), me.get("timezone")) == (False, H86_BISHKEK), f"GET /me has {me} after setting both")
    h86_done(c.call("PATCH", "/me", {"known_as": "Nan"}, a), "PATCH /me without own_copies")
    h86_has_copies(c, a, False, "after a PATCH that does not mention it")

    t = h86_trip(c, duties=[{"name": "washing up", "people": 3}])
    c.fill(t, a, b, d, c.chair)
    h86_lead(c, t, a)
    # a contact who did it is still left out, own copies or not, and the mail goes on (ticket 68)
    mark = c.mark()
    h86_done(c.dropout(t, c.chair, member_id=d.id), "an organiser's drop-out")
    h86_only(c, mark, "dropout_alert", [H86_DESK], "the only contact, who has own copies, dropped somebody out")

    mark = c.mark()
    h86_message(c, t, a)
    h86_only(c, mark, "message", [b, c.chair], "the leader, without own copies, wrote to those going")
    h86_meal(c, t)
    mark = c.mark()
    need(h86_post(c, f"/trips/{t}/menu", {}, a).get("sent") == 2, "`sent` counts a sender without own copies")
    h86_only(c, mark, "menu", [b, c.chair], "the leader, without own copies, sent the menu")
    mark = c.mark()
    need(h86_post(c, f"/trips/{t}/missing/ask", {}, a).get("asked") == 2, "`asked` counts a caller without own copies")
    h86_only(c, mark, "missing", [b, c.chair], "the leader, without own copies, asked for what is missing")
    mark = c.mark()
    h86_post(c, f"/trips/{t}/duties", {"name": "washing up"}, a)
    h86_post(c, f"/trips/{t}/duties", {"name": "washing up"}, b)
    h86_only(c, mark, "duty", [b], "one without and one with own copies put themselves down")
    mark = c.mark()
    h86_post(c, f"/trips/{t}/duties", {"name": "washing up", "take": False, "member_id": a.id})
    h86_only(c, mark, "duty", [a], "an organiser took one without own copies off a duty")

    def carried(e):
        h86_has_copies(e, h86_same(a), False, "after export and import")
        h86_has_copies(e, h86_same(b), True, "after export and import")
    h86_imported(c, export(c), carried)
    h86_imported(c, old_export(), lambda e: h86_has_copies(e, e.chair, True, "in an export from before the change"))


@check(87, "r")
def t87r_ones_own_sign_up(c):
    """booked, waiting and dropped are older than ticket 38: whoever signs up or drops out by themselves gets
    none. Everybody asks for own copies first, only to show that 87 is built."""
    a, b, w = c.members("Ann Lee", "Bo King", "Wanda Wren")
    for p in (a, b, w, c.chair):
        h86_copies(c, p, True)
    kinds = ("booked", "waiting", "dropped")
    t, small = h86_trip(c), h86_trip(c, "Small hut", START + days(3), places=1)
    mark = c.mark()
    h86_book(c, t, a)
    h86_book(c, t, c.chair)
    h86_book(c, small, a)
    h86_book(c, small, w, "waiting")
    h86_done(c.dropout(small, w), "dropping out of the waiting list")
    h86_done(c.dropout(t, a), "dropping out")
    h86_done(c.dropout(t, c.chair), "an organiser dropping out")
    c.quiet(2)
    got = [(m.get("to"), m.get("kind")) for m in c.since(mark) if m.get("kind") in kinds]
    need(not got, f"people who signed up or dropped out by themselves were sent {got}")
    h86_book(c, t, b, by=c.chair)
    h86_book(c, small, b, "waiting", by=c.chair)
    h86_done(c.dropout(t, c.chair, member_id=b.id), "an organiser's drop-out")
    for kind in kinds:
        h86_only(c, mark, kind, [b], "an organiser did it for a member")


@check(87, "s")
def t87s_naming_oneself_leader(c):
    """Ticket 31: an organiser who names themselves leader gets no leader_named; somebody else does. They ask for
    own copies first, only to show that 87 is built."""
    a = c.member("Ann Lee")
    olive = c.member("Olive Oak", organiser=True)
    h86_copies(c, olive, True)
    t = h86_trip(c)
    c.fill(t, a, olive)
    mark = c.mark()
    for who in (olive, a):
        h86_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": who.id}, olive), f"naming {who} the leader")
        h86_only(c, mark, "leader_named", [] if who is olive else [a], f"an organiser named {who}")


# ------------------------------------------------------------------------------ 88 which day suits you
H86_APRIL = at(2027, 4, 1, 12)
H86_DAYS = [at(2027, 5, 1, 18), at(2027, 5, 8, 18), at(2027, 4, 20, 18)]


def h86_poll(c, title="Dinner walk", options=None, closes="2027-04-10", who=None):
    return c.call("POST", "/polls", {"title": title, "options": [iso(o) for o in options or H86_DAYS], "closes_on": closes}, who or c.chair)


def h86_new_poll(c, **more):
    j = h86_done(h86_poll(c, **more), "POST /polls", 201)
    need("id" in j, "POST /polls answered no id")
    return j["id"]


def h86_votes(c, p, who, **votes):
    """votes as o1="yes", o2=None"""
    return c.call("PUT", f"/polls/{p}/votes", {"votes": {k[1:]: v for k, v in votes.items()}}, who)


def h86_vote(c, p, who, **votes):
    h86_done(h86_votes(c, p, who, **votes), f"PUT /polls/{{id}}/votes by {who}")


def h86_polls(c, who=None):
    rows = h86_done(c.call("GET", "/polls", None, who or c.chair), "GET /polls").get("polls")
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "GET /polls has no list `polls`")
    return rows


def h86_one_poll(c, p, who=None):
    row = next((r for r in h86_polls(c, who) if r.get("id") == p), None)
    need(row is not None, "a poll is not in GET /polls")
    return row


def h86_counts(c, p, who=None):
    return [(o.get("yes"), o.get("maybe"), o.get("no"), o.get("mine", "missing")) for o in h86_one_poll(c, p, who).get("options") or []]


def h86_yes(c, p, option):
    """The member ids in `yes_from` of one option, as an organiser sees them."""
    o = next((o for o in h86_one_poll(c, p).get("options") or [] if o.get("id") == option), {})
    need(isinstance(o.get("yes_from"), list), "for an organiser an option has no `yes_from`")
    return [y.get("member_id") for y in o["yes_from"]]


@check(88, "a", now=H86_APRIL)
def t88a_asking_and_answering(c):
    """Making a poll, answers and who sees what; the last day is each member's own (ticket 01)."""
    a, d = c.members("Ann Lee", "Cy Dale")
    b, r = h86_zoned(c, "Bella Brook", H86_BISHKEK), h86_zoned(c, "Rosa Reed", H86_ROATAN)
    mark = c.mark()
    p = h86_new_poll(c)
    h86_refused(h86_poll(c, who=a), 403, "a poll made by a member")
    many = [at(2027, 6, n, 18) for n in range(1, 12)]
    for why, more in (("one option", {"options": H86_DAYS[:1]}), ("eleven options", {"options": many}),
                      ("the same time twice", {"options": [H86_DAYS[0], H86_DAYS[0]]}),
                      ("a time that has passed", {"options": [H86_DAYS[0], at(2027, 3, 1, 18)]}),
                      ("a closes_on that is no date", {"closes": "next week"}), ("a title that is a number", {"title": 5})):
        h86_refused(h86_poll(c, **more), 400, f"a poll with {why}")
    ten = h86_new_poll(c, title="Ten days", options=many[:10], closes="2027-04-20")
    need([x.get("id") for x in h86_polls(c, a)] == [ten, p], "GET /polls has not the two polls, the newest first")
    row = h86_one_poll(c, p, a)
    need((row.get("title"), row.get("closes_on"), row.get("closed"), row.get("trip_id", "missing")) == ("Dinner walk", "2027-04-10", False, None),
         f"a new poll is shown as {row}")
    need([(o.get("id"), o.get("starts_at")) for o in row.get("options") or []] == [(n + 1, iso(o)) for n, o in enumerate(H86_DAYS)],
         "the options are not numbered from 1 in the order given")

    h86_vote(c, p, a, o1="yes", o2="maybe")
    h86_vote(c, p, d, o1="yes", o2="no")
    h86_vote(c, p, r, o1="yes")
    h86_vote(c, p, a, o2=None, o3="no")           # what is not mentioned stays
    need(h86_counts(c, p, a) == [(3, 0, 0, "yes"), (0, 0, 1, None), (0, 0, 1, "no")], f"the answers are shown as {h86_counts(c, p, a)}")
    for why, votes in (("an option the poll has not", {"o1": "no", "o4": "yes"}), ("an answer that is none", {"o1": "no", "o2": "perhaps"})):
        h86_refused(h86_votes(c, p, a, **votes), 400, f"answers with {why}")
    need(h86_counts(c, p, a)[0] == (3, 0, 0, "yes"), "part of a refused answer was kept")
    need(h86_yes(c, p, 1) == [a.id, d.id, r.id], "yes_from is not in the order in which they said yes")
    h86_vote(c, p, a, o1="maybe")
    h86_vote(c, p, a, o1="yes")
    need(h86_yes(c, p, 1) == [d.id, r.id, a.id], "somebody who changed their mind and came back to yes is not last")
    names = [y.get("name") for y in h86_one_poll(c, p)["options"][0]["yes_from"]]
    need(names == ["Cy Dale", "Rosa Reed", "Ann Lee"], f"an organiser reads the names {names}")
    need(not any("yes_from" in o for o in h86_one_poll(c, p, a)["options"]), "a member is told who said yes")

    c.set_now(at(2027, 4, 10, 17, 59))
    h86_vote(c, p, b, o2="yes")
    c.set_now(at(2027, 4, 10, 18))                # midnight in Bishkek
    h86_refused(h86_votes(c, p, b, o2="no"), 409, "an answer from Bishkek after the last day there")
    need(h86_one_poll(c, p, b).get("closed") is True and h86_one_poll(c, p, r).get("closed") is False,
         "`closed` does not go by the day where the caller is")
    c.set_now(at(2027, 4, 11, 5, 59))
    h86_vote(c, p, r, o2="yes")
    c.set_now(at(2027, 4, 11, 6))                 # midnight in Roatan
    h86_refused(h86_votes(c, p, r, o2="no"), 409, "an answer from Roatan after the last day there")
    need(h86_yes(c, p, 2) == [b.id, r.id], "the answers given on the last day are not there, or later ones are")
    h86_vote(c, ten, r, o1="yes")
    need(not c.since(mark, trip=True), "a poll or an answer sent mail")


@check(88, "b", now=H86_APRIL)
def t88b_a_trip_from_it(c):
    """Who is signed up, in which order, who is told and what the log says (tickets 31 and 65)."""
    a, b, d = c.members("Ann Lee", "Bo King", "Cy Dale")
    p = h86_new_poll(c)
    for who in (b, c.chair, a):
        h86_vote(c, p, who, o2="yes")
    h86_vote(c, p, d, o2="maybe", o1="yes")

    def make(poll, who=None, **body):
        return c.call("POST", f"/polls/{poll}/trip", body, who or c.chair)
    h86_refused(make(p, a, option=2, places=2), 403, "a trip made of a poll by a member")
    before = len(ok(c.call("GET", "/trips", None, c.chair), 200).get("trips") or [])
    for why, body in (("an option it has not", {"option": 4}), ("a starts_at", {"option": 2, "starts_at": iso(H86_DAYS[1])}),
                      ("a repeat", {"option": 2, "repeat": {"every_days": 7, "times": 2}})):
        h86_refused(make(p, places=2, **body), 400, f"a trip made of a poll with {why}")
    need(len(ok(c.call("GET", "/trips", None, c.chair), 200).get("trips") or []) == before, "a refused call made a trip")

    mark, log = c.mark(), h86_log(c)
    j = h86_done(make(p, option=2, places=2, reserve_limit=0, meeting_point="The church"), "POST /polls/{id}/trip", 201)
    t = j.get("id")
    need(j.get("booked") == [b.id, c.chair.id], f"with two places and no waiting list `booked` is {j.get('booked')}, not the first two who said yes")
    left = j.get("left_out") or []
    need([x.get("member_id") for x in left] == [a.id] and str(left[0].get("message") or "").strip(), f"`left_out` is {left}, not the third and why")
    view = c.view(t)
    need((view.get("title"), view.get("starts_at"), view.get("places"), view.get("meeting_point"), view.get("reserve_limit"))
         == ("Dinner walk", iso(H86_DAYS[1]), 2, "The church", 0), f"the trip made of the poll is {view}")
    need(c.going(t) == [b.id, c.chair.id] and c.waiting(t) == [], "those in `booked` are not on the trip in that order")
    fresh = h86_new_entries(log, h86_log(c))
    need(sorted(str(e.get("member")).lower() for e in fresh) == sorted(["none", b.email, CHAIR]) and {e.get("trip_id") for e in fresh} == {t},
         f"GET /log gained {fresh}, not one entry for the trip and one for each member signed up")
    h86_only(c, mark, "booked", [b], "a trip was made of the poll")
    need(not c.since(mark, a, trip=True) and not c.since(mark, d, trip=True), "somebody who was not signed up was mailed")
    row = h86_one_poll(c, p, a)
    need(row.get("trip_id") == t and row.get("closed") is True, f"after the trip was made the poll has {row.get('trip_id')!r} and closed {row.get('closed')!r}")
    h86_refused(h86_votes(c, p, a, o1="yes"), 409, "an answer after the trip was made")
    h86_refused(make(p, option=1, places=2), 409, "a second trip of the same poll")

    # after the last day, one option over; a title of its own, and somebody who waits
    q = h86_new_poll(c, title="Boat trip")
    for who in (d, a):
        h86_vote(c, q, who, o1="yes", o3="yes")
    c.set_now(H86_DAYS[2] + hours(1))
    h86_refused(make(q, option=3, places=1), 400, "a trip on an option whose time has passed")
    mark = c.mark()
    j = h86_done(make(q, option=1, places=1, title="Rowing"), "POST /polls/{id}/trip", 201)
    need((j.get("booked"), j.get("left_out")) == ([d.id, a.id], []), f"with one going and one waiting the answer is {j}")
    need(c.view(j["id"]).get("title") == "Rowing" and c.waiting(j["id"]) == [a.id], "the title given, or the one waiting, is not on the trip")
    h86_only(c, mark, "booked", [d], "the first got the place")
    h86_only(c, mark, "waiting", [a], "the second has to wait")


@check(88, "c", tags=("export",), now=H86_APRIL)
def t88c_gone_merged_deleted_exported(c):
    """A member who left (counts nowhere), a merge (ticket 59), a deleted trip (ticket 80), a deleted poll, the export."""
    a, b, stay, double = c.members("Ann Lee", "Bo King", "Jo Hill", "Jo Work")
    p = h86_new_poll(c)
    h86_vote(c, p, a, o1="yes")
    h86_vote(c, p, b, o1="yes", o2="maybe")
    h86_vote(c, p, double, o1="yes", o2="yes")
    h86_vote(c, p, stay, o1="no")
    h86_remove(c, b)
    need([x[:3] for x in h86_counts(c, p)][:2] == [(2, 0, 1), (1, 0, 0)] and h86_yes(c, p, 1) == [a.id, double.id],
         "somebody who has left the club still counts in the poll")
    h86_post(c, f"/members/{double.id}/merge", {"into": stay.id})
    need(h86_counts(c, p, stay)[:2] == [(1, 0, 1, "no"), (1, 0, 0, "yes")], f"after the merge the one who stays sees {h86_counts(c, p, stay)}")
    need(h86_yes(c, p, 1) == [a.id] and h86_yes(c, p, 2) == [stay.id], "after the merge yes_from is not right")

    q, bare = h86_new_poll(c, title="Boat trip"), h86_new_poll(c, title="Not wanted")
    h86_vote(c, q, a, o1="yes")
    t = h86_done(c.call("POST", f"/polls/{q}/trip", {"option": 1, "places": 4}, c.chair), "POST /polls/{id}/trip", 201)["id"]
    seen = h86_polls(c), h86_polls(c, a)

    def same(d):
        need((h86_polls(d), h86_polls(d, h86_same(a))) == seen, "after export and import the polls are not the same")
    h86_imported(c, export(c), same)
    h86_imported(c, old_export(), lambda d: need(h86_polls(d) == [], "a club from an older export has polls"))

    h86_post(c, f"/trips/{t}/cancel")
    h86_done(c.call("DELETE", f"/trips/{t}", None, c.chair), "DELETE /trips/{id}")

    def over(d, me, when):
        row = h86_one_poll(d, q, me)
        need(row.get("trip_id", "missing") is None and row.get("closed") is True, f"{when} the poll of a deleted trip is {row}")
        h86_refused(h86_votes(d, q, me, o1="no"), 409, f"{when} an answer to the poll of a deleted trip")
        h86_refused(d.call("POST", f"/polls/{q}/trip", {"option": 1, "places": 4}, d.chair), 409, f"{when} a second trip")
    over(c, a, "at once")
    h86_imported(c, export(c), lambda d: over(d, h86_same(a), "after export and import"))

    kept = h86_done(c.call("POST", f"/polls/{p}/trip", {"option": 1, "places": 4}, c.chair), "POST /polls/{id}/trip", 201)["id"]
    h86_refused(c.call("DELETE", f"/polls/{bare}", None, a), 403, "a poll deleted by a member")
    for poll in (bare, p):
        h86_done(c.call("DELETE", f"/polls/{poll}", None, c.chair), "DELETE /polls/{id}")
    need([x.get("id") for x in h86_polls(c)] == [q], "a deleted poll is still in the list, or another has gone")
    need(c.going(kept) == [a.id], "the trip of a deleted poll did not stay as it was")
    for what, reply in (("an answer", h86_votes(c, bare, a, o1="yes")), ("deleting", c.call("DELETE", f"/polls/{bare}", None, c.chair)),
                        ("a trip", c.call("POST", f"/polls/{bare}/trip", {"option": 1, "places": 4}, c.chair))):
        h86_refused(reply, 404, f"{what} for a poll that is gone")


# --------------------------------------------------------------------------- 89 more than one guest
def h86_guests(*names):
    return [{"name": n} for n in names]


def h86_entry(c, t, who, part="going"):
    e = next((e for e in c.view(t).get(part) or [] if e.get("member_id") == who.id), None)
    need(e is not None, f"{who} is not among those {part}")
    return e


def h86_brings(c, t, who, names, part="going"):
    e = h86_entry(c, t, who, part)
    need("guests" in e, f"an entry in `{part}` has no `guests`")
    need(e["guests"] == names and e.get("guest_name") == (" + ".join(names) or None),
         f"{who} is shown with guests {e['guests']} and guest_name {e.get('guest_name')!r}, not {names}")
    return e


@check(89, "a", tags=("export",), config={"guest_limit": 2})
def t89a_signing_up_with_them(c):
    """The list, what is refused, adding and changing guests, where they are shown, the usual club with one."""
    a, b, d, w = c.members("Ann Lee", "Bo King", "Cy Dale", "Wanda Wren")
    t, tight = h86_trip(c), h86_trip(c, "Small hut", START + days(3), places=3)
    for why, body in (("three guests", {"guests": h86_guests("Tom", "Sue", "Kim")}), ("two of one name", {"guests": h86_guests("Tom", "TOM")}),
                      ("guests and guest_name", {"guests": h86_guests("Tom"), "guest_name": "Sue"}), ("a text for guests", {"guests": "Tom"})):
        h86_refused(c.signup(t, a, **body), 400, f"a sign-up with {why}")
    need(c.going(t) == [], "a refused sign-up made a booking")
    h86_book(c, t, a, guests=[{"name": "Tom", "diet": "vegan", "allergies": ["peanut"]}])
    h86_brings(c, t, a, ["Tom"])
    h86_book(c, t, a, guests=[{"name": "Sue", "diet": "vegetarian"}])          # Tom stays
    e = h86_brings(c, t, a, ["Tom", "Sue"])
    need((e.get("guest_diet"), e.get("guest_allergies")) == ("vegan", ["peanut"]), "guest_diet and guest_allergies are not the first guest's")
    got = [(g.get("name"), g.get("diet"), g.get("allergies")) for g in e.get("guest_details") or []]
    need(got == [("Tom", "vegan", ["peanut"]), ("Sue", "vegetarian", [])], f"guest_details is {got}")
    h86_book(c, t, a, guests=[{"name": "Sue", "diet": "vegan"}])
    got = [(g.get("name"), g.get("diet")) for g in h86_brings(c, t, a, ["Tom", "Sue"]).get("guest_details") or []]
    need(got == [("Tom", "vegan"), ("Sue", "vegan")], f"after changing what Sue eats guest_details is {got}")
    h86_refused(c.signup(t, a, guests=h86_guests("Kim")), 409, "a third guest on a booking, where two are allowed,")
    h86_brings(c, t, a, ["Tom", "Sue"])
    h86_book(c, t, b, guest_name="Pat")                                       # as it always was
    h86_book(c, t, d)
    h86_brings(c, t, b, ["Pat"])
    h86_brings(c, t, d, [])
    need(c.view(t).get("places_taken") == 6, f"three bookings with three guests take {c.view(t).get('places_taken')} places, not 6")

    h86_book(c, tight, b)
    h86_book(c, tight, a)
    h86_refused(c.signup(tight, a, guests=h86_guests("Tom", "Sue")), 409, "adding two guests with one place free")
    h86_brings(c, tight, a, [])
    h86_book(c, tight, d)
    h86_book(c, tight, w, "waiting", guests=h86_guests("Uma", "Vic"))
    h86_brings(c, tight, w, ["Uma", "Vic"], "waiting")
    seen = c.view(t).get("going")
    h86_imported(c, export(c), lambda e: need(e.view(t).get("going") == seen, "after export and import the bookings are not the same"),
                 config={"guest_limit": 2})

    old = old_export()                          # guest_name is how an export of before this change says it
    old["trips"][1]["going"][0]["guest_name"] = "Tom Ash"

    def older(e):
        got = [(x.get("guest_name"), x.get("guests")) for x in e.view(2).get("going") or []]
        need(got == [("Tom Ash", ["Tom Ash"]), (None, [])], f"the bookings of an older export have the guests {got}")
        nora = e.member("Nora North")           # no setting made: one guest
        new = h86_trip(e, "New walk", e.now + days(9))
        h86_refused(e.signup(new, nora, guests=h86_guests("Tom", "Sue")), 400, "two guests in a club that allows one")
        h86_book(e, new, nora, guests=h86_guests("Tom"))
        h86_brings(e, new, nora, ["Tom"])
        h86_refused(e.signup(new, nora, guests=h86_guests("Sue")), 409, "a second guest in a club that allows one")
    h86_imported(c, old, older)


@check(89, "b", config={"guest_limit": 2})
def t89b_places(c):
    """Taking one or all off, places held for a booking that is too big, and kept places (tickets 47 and 63)."""
    a, b, d, x, y, e = c.members("Ann Lee", "Bo King", "Cy Dale", "Xena Xu", "Yan Yoe", "Eve North")
    t = h86_trip(c, places=4)
    h86_book(c, t, a, guests=h86_guests("Tom", "Sue"))
    h86_brings(c, t, a, ["Tom", "Sue"])
    h86_book(c, t, b)
    h86_book(c, t, d, "waiting")

    def off(who, **body):
        return c.call("POST", f"/trips/{t}/guest/remove", body, who)
    h86_refused(off(a, name="Kim"), 409, "taking off a guest the booking has not")
    h86_done(off(a, name="Tom"), "POST /trips/{id}/guest/remove with a name")
    h86_brings(c, t, a, ["Sue"])
    need(c.going(t) == [a.id, b.id, d.id], "the place of one guest did not go to the first in line")
    h86_done(c.dropout(t, d), "dropping out")
    h86_book(c, t, a, guests=h86_guests("Kim"))
    h86_brings(c, t, a, ["Sue", "Kim"])
    h86_done(off(a), "POST /trips/{id}/guest/remove without a name")
    h86_brings(c, t, a, [])
    need(c.view(t).get("places_taken") == 2, "without a name not all the guests went")
    h86_refused(off(a), 409, "taking off guests when there are none")

    # three waiting as one booking and two places free
    for n, behind in enumerate((None, d)):
        h = h86_trip(c, f"Hut {n}", START + days(3 + n), places=3)
        h86_book(c, h, x, guest_name="Gil")
        h86_book(c, h, y)
        h86_book(c, h, a, "waiting", guests=h86_guests("Tom", "Sue"))
        if behind:
            h86_book(c, h, behind, "waiting")
        mark = c.mark()
        h86_done(c.dropout(h, x), "dropping out")
        if behind:
            need(c.wait(lambda: d.id in c.going(h)), "a single person waiting behind a booking of three was not moved up")
            h86_brings(c, h, a, ["Tom", "Sue"], "waiting")
            continue
        h86_got(c, mark, a, "claim", "the two places were not held for the booking of three")
        need(h86_done(c.accept(h, a), "accepting the held places").get("status") == "going", "accepting did not make them go")
        h86_brings(c, h, a, ["Tom"])
        need(c.view(h).get("places_taken") == 3 and c.waiting(h) == [], "the guest who does not fit did not stay behind")

    kept = h86_trip(c, "Kept", START + days(8), places=6, places_kept=2)
    give = {"use_kept": True, "guests": h86_guests("Tom", "Sue")}
    h86_refused(c.signup(kept, c.chair, member_id=e.id, **give), 409, "three people with use_kept and two places kept")
    need(c.going(kept) == [] and c.view(kept).get("places_kept") == 2, "a refused use_kept changed the trip")
    h86_patch(c, kept, places_kept=3)
    h86_book(c, kept, e, by=c.chair, **give)
    need(c.view(kept).get("places_kept") == 0, "use_kept for three people did not use three kept places")


@check(89, "c", tags=("wording", "export"), config={"guest_limit": 2})
def t89c_every_one_of_them_counts(c):
    """The register, one guest at a time; meals, beds, a shared cost and the sheet."""
    a, b = c.members("Ann Lee", "Bo King")
    t = h86_trip(c)
    h86_book(c, t, a, guests=[{"name": "Tom", "diet": "vegan"}, {"name": "Sue"}])
    h86_brings(c, t, a, ["Tom", "Sue"])
    h86_book(c, t, b)
    h86_meal(c, t)
    meal = (ok(c.call("GET", f"/trips/{t}/meals", None, c.chair), 200).get("meals") or [{}])[0]
    need(meal.get("headcount") == 4 and (meal.get("diets") or {}).get("vegan") == 1, f"the meal is for {meal.get('headcount')} with {meal.get('diets')}")
    text = h86_done(c.call("GET", f"/trips/{t}/sheet", None, c.chair), "the sheet").get("text")
    need(any(re.match(r"Ann Lee \+ Tom \+ Sue\s*[,-]", line) for line in h86_lines(text)), f"the sheet has no line for Ann and both guests: {text!r}")
    h86_cost(c, t, "8.00", b)
    shares = ok(c.call("GET", f"/trips/{t}/settlement", None, c.chair), 200).get("shares") or []
    owes = {x.get("member_id"): x.get("owes_pence") for x in shares}
    need((owes.get(a.id), owes.get(b.id)) == (600, 200), f"of 800 pence for four people they owe {owes}")
    rooms = [{"name": "Oak", "beds": 3, "price": "10.00"}]
    h86_done(c.call("PUT", f"/trips/{t}/rooms", {"rooms": rooms}, c.chair), "PUT /trips/{id}/rooms")
    h86_post(c, f"/trips/{t}/cabins/charge", {"paid_by": c.chair.id})
    beds = [x.get("amount_pence") for x in ok(c.call("GET", f"/trips/{t}/costs", None, c.chair), 200).get("costs") or []
            if x.get("description") == "Bed in Oak"]
    need(beds == [3000], f"three beds at 10.00 for one booking are charged as {beds}")

    def register(club=None):
        j = h86_done((club or c).call("GET", f"/trips/{t}/register", None, (club or c).chair), "GET /trips/{id}/register")
        people = {p.get("member_id"): p for p in j.get("people") or []}
        ann, bo = people.get(a.id) or {}, people.get(b.id) or {}
        need("guests_present" in ann, "somebody in the register has no `guests_present`")
        need(bo.get("guest_present", "missing") is None and bo.get("guests_present") == [], f"without a guest the register has {bo}")
        return (ann.get("present"), ann.get("guest_present"), [(g.get("name"), g.get("present")) for g in ann["guests_present"]],
                (j.get("present"), j.get("absent"), j.get("unmarked")))
    c.set_now(START - hours(1))
    need(register() == (None, None, [("Tom", None), ("Sue", None)], (0, 0, 4)), f"before anybody is marked the register is {register()}")
    h86_register(c, t, present=[a.id], guests_absent=[{"member_id": a.id, "name": "Tom"}])
    want = (True, True, [("Tom", False), ("Sue", True)], (2, 1, 1))
    need(register() == want, f"with one of two guests absent the register is {register()}, not {want}")
    h86_imported(c, export(c), lambda d: need(register(d) == want, "after export and import the register is another"), config={"guest_limit": 2})
    h86_register(c, t, present=[a.id], guests_absent=[a.id])
    want = (True, False, [("Tom", False), ("Sue", False)], (1, 2, 1))
    need(register() == want, f"with a number in guests_absent the register is {register()}, not {want}")
    h86_register(c, t, absent=[a.id])
    c.set_now(START + hours(1))
    got = ok(c.call("GET", "/stats", None, c.chair), 200).get("no_shows")
    need(got == 3, f"a member and both guests are absent and GET /stats has no_shows {got!r}")


@check(89, "r", config={"guest_limit": 2})
def t89r_deposit_and_shared_cost(c):
    """Tickets 42 and 35: a deposit for each person on the booking, and `shared_by` by heads."""
    a, b = c.members("Ann Lee", "Bo King")
    t = h86_trip(c, deposit="20.00")
    h86_book(c, t, a, guests=h86_guests("Tom", "Sue"))
    h86_brings(c, t, a, ["Tom", "Sue"])
    h86_book(c, t, b)
    rows = h86_done(c.call("GET", f"/trips/{t}/deposits", None, c.chair), "GET /trips/{id}/deposits").get("deposits") or []
    due = {r.get("member_id"): r.get("due_pence") for r in rows}
    need(due == {a.id: 6000, b.id: 2000}, f"of a deposit of 20.00 for each person is due {due}")
    got = h86_post(c, f"/trips/{t}/deposits", {"member_id": a.id, "held_by": a.id}).get("amount_pence")
    need(got == 6000, f"the deposit recorded for three people is {got!r}")
    h86_cost(c, t, "10.00", b, shared_by=[a.id, b.id])
    shares = ok(c.call("GET", f"/trips/{t}/settlement", None, c.chair), 200).get("shares") or []
    owes = {x.get("member_id"): x.get("owes_pence") for x in shares}
    need((owes.get(a.id), owes.get(b.id)) == (750, 250), f"1000 pence shared by a booking for three and one for one is {owes}")


@check(89, "s", config={"guest_limit": 2})
def t89s_kit_seats_and_transfer(c):
    """Tickets 36, 39 and 48: one of each item and one seat for each person, and all of them change trips."""
    a, b = c.members("Ann Lee", "Bo King")
    kit = [{"name": "helmet", "count": 5}]
    t, other = h86_trip(c, kit=kit), h86_trip(c, "River walk", START + days(3))
    for trip in (t, other):
        h86_book(c, trip, b)
    h86_book(c, t, a, guests=[{"name": "Tom", "diet": "vegan"}, {"name": "Sue"}])
    h86_brings(c, t, a, ["Tom", "Sue"])

    def free():
        return (c.view(t).get("kit") or [{}])[0].get("free")
    h86_refused(c.call("POST", f"/trips/{t}/kit/take", {"name": "helmet", "count": 4}, a), 409, "four helmets for three people")
    h86_post(c, f"/trips/{t}/kit/take", {"name": "helmet", "count": 3}, a)
    need(free() == 2, f"with three of five helmets taken {free()} are free")

    def car(trip, seats, leaves):
        return h86_post(c, f"/trips/{trip}/cars", {"seats": seats, "from": "the station", "leaves_at": iso(leaves)}, b, 201)["id"]

    def seats(trip):
        rows = h86_done(c.call("GET", f"/trips/{trip}/cars", None, c.chair), "GET /trips/{id}/cars").get("cars") or []
        return [(r.get("free"), [(x.get("member_id"), x.get("seats")) for x in r.get("riders") or []]) for r in rows]
    h86_post(c, f"/trips/{t}/cars/{car(t, 3, START - hours(2))}/ride", {}, a)
    need(seats(t) == [(0, [(a.id, 3)])], f"a ride for three is shown as {seats(t)}")
    h86_post(c, f"/trips/{t}/transfer", {"to": other}, a)
    details = [(g.get("name"), g.get("diet")) for g in h86_brings(c, other, a, ["Tom", "Sue"]).get("guest_details") or []]
    need(details == [("Tom", "vegan"), ("Sue", "none")], f"after the change of trip the guests are {details}")
    need(free() == 5 and seats(t) == [(3, [])], "what they had on the first trip is not free again")
    small = car(other, 2, START + days(3) - hours(2))
    h86_refused(c.call("POST", f"/trips/{other}/cars/{small}/ride", {}, a), 409, "a ride for three with two seats free")
    need(seats(other) == [(2, [])], "a refused ride took seats")


# ------------------------------------------------------------------- 90 what our leaders have done
H86_FIGURES = ("trips", "people", "no_shows", "distance_km", "average")


def h86_leaders(c, year=None):
    q = "" if year is None else f"?year={year}"
    j = h86_done(c.call("GET", "/leaders" + q, None, c.chair), f"GET /leaders{q}")
    need(isinstance(j.get("leaders"), list), "GET /leaders has no list `leaders`")
    return [tuple(r.get(k, "missing") for k in ("member_id", "name") + H86_FIGURES) for r in j["leaders"]], j.get("no_leader"), j.get("year")


@check(90, "a")
def t90a_everybody_who_led(c):
    """Whose a trip is, the figures, the order, the year (ticket 72: the trip's own date), a former member."""
    a, b, d, e, f = c.members("Ann Lee", "Bo King", "Cy Dale", "Dee Moor", "Eve North")

    def led(title, leader, *people, starts=START, **more):
        t = h86_trip(c, title, starts, **more)
        c.fill(t, *([leader] if leader else []), *people)
        if leader:
            h86_lead(c, t, leader)
        return t
    ridge = led("Ridge", a, d, e, distance_km=12.5)
    h86_book(c, ridge, b, guest_name="Tom")
    river = led("River", a, b, starts=START + days(1))
    led("Bo's", b, starts=START + days(1), distance_km=8)
    led("Eve's", f, b, starts=START + days(2))
    lost = led("Leader away", d, b, starts=START + days(2))
    led("No leader", None, b, starts=START + days(3))
    off = led("Called off", b, a, starts=START + days(3), distance_km=50)
    h86_post(c, f"/trips/{off}/cancel")
    led("Not yet", a, b, starts=at(2028, 3, 1, 10), distance_km=70)
    led("New year", f, starts=at(2027, 12, 31, 20), timezone=H86_BISHKEK)        # 1 January 2028 there
    h86_refused(c.call("GET", "/leaders", None, a), 403, "GET /leaders by a member")
    need(h86_leaders(c, 2027)[:2] == ([], 0), "trips that have not started count")
    c.set_now(START + days(5))
    h86_register(c, ridge, present=[a.id, b.id, e.id], absent=[d.id])
    h86_register(c, lost, absent=[d.id])
    for t, who, stars in ((ridge, a, 5), (ridge, b, 4), (ridge, e, 4), (river, b, 4)):
        h86_stars(c, t, who, stars)
    h86_remove(c, f)
    want = [(a.id, "Ann Lee", 2, 4, 1, 12.5, 4.3),       # 17 stars from four: 4.25, an exact half going up
            (b.id, "Bo King", 1, 0, 0, 8, None), (f.id, "Eve North", 1, 1, 0, 0, None)]
    for year in (None, 2027):
        rows, nobody, said = h86_leaders(c, year)
        need(rows == want, f"the leaders of 2027 are {rows}, not {want}")
        need(nobody == 2, f"no_leader is {nobody!r}, not 2: one trip had no leader and one whose leader was absent")
        need(str(said) == "2027", f"the year is {said!r}")
    h86_register(c, ridge, present=[d.id])               # put right later
    got = h86_leaders(c)[0]
    need(got[:1] == [(a.id, "Ann Lee", 2, 5, 0, 12.5, 4.3)], f"after the register was put right the first leader is {got[:1]}")
    c.set_now(at(2028, 1, 5, 12))
    rows, nobody, _ = h86_leaders(c)
    need([r[0] for r in rows] == [] and nobody == 1, f"in 2028, with one trip whose leader left before it, there are {rows} and no_leader {nobody!r}")
    need(len(h86_leaders(c, 2027)[0]) == 3, "a trip on 1 January where it is counts in the year before")
    for bad in ("27", "20271", "next"):
        h86_refused(c.call("GET", f"/leaders?year={bad}", None, c.chair), 400, f"GET /leaders?year={bad}")


@check(90, "b")
def t90b_what_i_have_led(c):
    """GET /me/leading: the figures, what is to come, and stars that a member sees only from three on."""
    a, b, x = c.members("Ann Lee", "Bo King", "Xena Xu")
    olive = c.member("Olive Oak", organiser=True)

    def mine(who, query=""):
        j = h86_done(c.call("GET", "/me/leading" + query, None, who), f"GET /me/leading{query} by {who}")
        need(isinstance(j.get("to_come"), list), "GET /me/leading has no list `to_come`")
        need("member_id" not in j and "name" not in j, "GET /me/leading has member_id or name")
        return tuple(j.get(k, "missing") for k in H86_FIGURES), [tuple(r.get(k) for k in ("id", "title", "starts_at", "date", "people_going"))
                                                                for r in j["to_come"]]
    need(mine(x) == ((0, 0, 0, 0, None), []), f"for somebody who never led it is {mine(x)}")

    def led(title, leader, starts, *people, **more):
        t = h86_trip(c, title, starts, **more)
        c.fill(t, leader, *people)
        h86_lead(c, t, leader)
        return t
    done = led("Done", a, START, b, x, distance_km=9.5)
    hers = led("Olive's", olive, START, b)
    second = led("Second", a, START + days(20), b)
    first = led("First", a, START + days(10), distance_km=30)
    h86_book(c, first, x, guest_name="Tom")
    off = led("Called off", a, START + days(12))
    h86_post(c, f"/trips/{off}/cancel")
    come = [(first, "First", iso(START + days(10)), "2027-01-30", 3), (second, "Second", iso(START + days(20)), "2027-02-09", 2)]
    c.set_now(START + days(1))
    h86_register(c, done, present=[a.id, b.id, x.id])
    h86_stars(c, done, b, 5)
    h86_stars(c, done, x, 4)
    h86_stars(c, hers, b, 4)
    need(mine(a) == ((1, 2, 0, 9.5, None), come), f"with two stars given a leader sees {mine(a)}")
    need(mine(olive)[0] == (1, 1, 0, 0, 4), f"with one star given a leader who is an organiser sees {mine(olive)[0]}")
    h86_stars(c, done, a, 4)
    need(mine(a, "?year=2027") == ((1, 2, 0, 9.5, 4.3), come), f"with three stars given a leader sees {mine(a, '?year=2027')}")
    need(mine(a, "?year=2025") == ((0, 0, 0, 0, None), come), f"for a year without trips a leader sees {mine(a, '?year=2025')}")
    h86_refused(c.call("GET", "/me/leading?year=27", None, a), 400, "GET /me/leading?year=27")


@check(90, "c", tags=("wording", "export"), now=at(2027, 4, 20, 12))
def t90c_the_thanks(c):
    """The setting; the hour where the leader is (tickets 01 and 12); once; the lines; what sends nothing."""
    c.kill()
    path = c.data / "config.json"
    for bad in (0, 31, 1.5, "7", True):
        path.write_text(json.dumps({"leader_thanks_days": bad}))
        started = c.start()
        said = h86_lines(c.output())
        c.kill()
        need(not started, f"the server started with leader_thanks_days {bad!r}")
        need(len(said) == 1, f"leader_thanks_days {bad!r} did not stop the server with one plain line: {said[-3:]}")
    path.write_text(json.dumps({"leader_thanks_days": 7}))
    c.up()
    b, r = h86_zoned(c, "Bella Brook", H86_BISHKEK), h86_zoned(c, "Rosa Reed", H86_ROATAN)
    n, x, y, gone = c.members("Nora North", "Xena Xu", "Yan Yoe", "Gil Gone")
    day = at(2027, 5, 3, 8)                    # 3 May for all of them
    trips = {}
    for title, leader in (("Alpine walk", b), ("Beach walk", r), ("Coast walk", n), ("Dale walk", gone), ("Empty walk", None)):
        t = trips[title] = h86_trip(c, title, day)
        if leader:
            c.fill(t, leader)
            h86_lead(c, t, leader)
        h86_book(c, t, y)
    coast = trips["Coast walk"]
    h86_book(c, coast, x, guest_name="Tom")
    c.set_now(day + hours(1))
    for who, stars in ((n, 5), (x, 4), (y, 4)):
        h86_stars(c, coast, who, stars)
    h86_stars(c, trips["Alpine walk"], y, 4)
    h86_remove(c, gone)
    doc = export(c)

    def thanks(club=None):
        return sorted(str(m.get("to")).lower() for m in (club or c).since(kind="leader_thanks"))
    c.set_now(at(2027, 5, 10, 2, 59))
    c.quiet(2)
    need(thanks() == [], f"before the first hour thanks went to {thanks()}")
    due = []
    for when, who, title, lines in ((at(2027, 5, 10, 3), b, "Alpine walk", ["People: 1"]),
                                    (at(2027, 5, 10, 8), n, "Coast walk", ["People: 3", "Stars: 4.3"]),
                                    (at(2027, 5, 10, 15), r, "Beach walk", ["People: 1"])):
        c.set_now(when)
        due.append(who)
        h86_only(c, (), "leader_thanks", due, f"at {iso(when)}")
        m = c.since((), who, "leader_thanks")[0]
        got = [line for line in h86_lines(m.get("body")) if line.startswith(("People:", "Stars:"))]
        need(title in m.get("subject", "") and sorted(got) == sorted(lines), f"the thanks to {who} have the subject {m.get('subject')!r} and the lines {got}, not {lines}")
    h86_register(c, coast, present=[n.id, y.id], absent=[x.id])
    c.set_now(at(2027, 5, 11, 16))
    h86_only(c, (), "leader_thanks", due, "after the register was put right")
    config = {"leader_thanks_days": 7}

    def quiet(d):
        d.quiet()
        need(thanks(d) == [], f"a club started from an export thanked {thanks(d)} again")
    h86_imported(c, export(c), quiet, config)
    # started late from the export made before anybody was thanked: only Rosa's hour is not yet 30 days ago
    h86_imported(c, doc, lambda d: h86_only(d, (), "leader_thanks", [r], "30 days after the hour of two of three leaders"),
                 config, at(2027, 6, 9, 14))
