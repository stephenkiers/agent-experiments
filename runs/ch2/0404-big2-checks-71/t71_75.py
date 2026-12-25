"""Checks for tickets 71 to 75: the menu by mail, a trip's own time zone, times away, a cancelled trip that
gives everything back, and giving a place to a friend. Long-range tickets: 71 (T71r, T71s), 72 (T72r, T72s),
74 (T74r, T74s) and 75 (T75r, T75s)."""
import json
import re
import tempfile
from pathlib import Path

from lib import *  # noqa: F401,F403

H71_BISHKEK, H71_ROATAN = "Asia/Bishkek", "America/Tegucigalpa"
H71_APRIL = at(2027, 4, 20, 12)
H71_MAY3 = at(2027, 5, 3, 3)          # 3 May 09:00 in Bishkek, 04:00 in London, 2 May 21:00 in Roatan


# ----------------------------------------------------------------------------------- helpers
def h71_done(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h71_refused(reply, status, what):
    s, j = reply
    need(s == status, f"{what} answered {s}, not {status} {str(j)[:160]}")
    if status in (400, 409):
        need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(),
             f"{what}: the refusal has no message")
    return j if isinstance(j, dict) else {}


def h71_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def h71_lines(text):
    return [line.strip() for line in str(text).splitlines() if line.strip()]


def h71_trip(c, places=6, starts=START, title="Ridge walk", **extra):
    j = h71_done(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **extra),
                        c.chair), f"POST /trips with {sorted(extra)}", 201)
    return j["id"]


def h71_patch(c, t, **body):
    h71_done(c.call("PATCH", f"/trips/{t}", body, c.chair), f"PATCH /trips/{{id}} with {sorted(body)}")


def h71_book(c, t, who, status="going", **body):
    j = h71_done(c.signup(t, who, **body), f"signing up {who}")
    need(j.get("status") == status, f"{who} signed up and is {j.get('status')!r}, not {status!r}")


def h71_out(c, t, who):
    h71_done(c.dropout(t, who), f"{who} dropping out")


def h71_do(c, t, word, body=None):
    h71_done(c.call("POST", f"/trips/{t}/{word}", body or {}, c.chair), f"POST /trips/{{id}}/{word}")


def h71_zoned(c, name, zone):
    p = c.member(name)
    h71_done(c.call("PATCH", "/me", {"timezone": zone}, p), "PATCH /me with a time zone")
    return p


def h71_field(row, key, where):
    need(isinstance(row, dict) and key in row, f"{where} has no `{key}`")
    return row[key]


def h71_listed(c, t, who, query=""):
    rows = ok(c.call("GET", "/trips" + query, None, who), 200).get("trips") or []
    return next((r for r in rows if r.get("id") == t), None)


def h71_shows(c, t, who, when, **want):
    """GET /trips/{id} and GET /trips, asked by `who`, both have these values."""
    for where, row in (("GET /trips/{id}", c.view(t, who)), ("GET /trips", h71_listed(c, t, who))):
        for key, value in want.items():
            got = h71_field(row, key, where)
            need(got == value, f"{when}, {where} for {who} has {key} {got!r}, not {value!r}")


def h71_mine(c, t, who, query=""):
    rows = ok(c.call("GET", "/me/trips" + query, None, who), 200).get("trips") or []
    return next((r for r in rows if r.get("id") == t), None)


def h71_me(c, who):
    return ok(c.call("GET", "/me", None, who), 200)


def h71_log(c):
    j = ok(c.call("GET", "/log", None, c.chair), 200)
    rows = next((v for v in j.values() if isinstance(v, list)), None)
    need(rows is not None, "GET /log has no list of entries")
    return [e for e in rows if isinstance(e, dict)]


def h71_one_entry(before, after, by, member, trip, what):
    """Tickets 31 and 65: exactly one new entry, by this address, about this member and this trip."""
    left, fresh = [json.dumps(e, sort_keys=True) for e in before], []
    for e in after:
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            fresh.append(e)
    need(len(fresh) == 1, f"{what} added {len(fresh)} entries to GET /log, not one")
    e = fresh[0]
    need(str(e.get("by")).lower() == by.lower() and e.get("member") == member and e.get("trip_id") == trip,
         f"the log entry for {what} is {e}, not one by {by} with member {member!r} and trip_id {trip}")


def h71_fresh(p):
    """The same person for another club, without the session of this one."""
    return Person(p.name, p.email, p.phone, p.id)


def h71_imported(c, doc, fn, config=None):
    """fn(club) on a new server started on an empty folder with doc as IMPORT_FILE."""
    path = Path(tempfile.mkdtemp(prefix="club-import-")) / "import.json"
    path.write_text(json.dumps(doc))
    d = Club(c.build, env=dict(c.env, IMPORT_FILE=str(path)), config=config, now=c.now)
    try:
        d.up()
        return fn(d)
    finally:
        d.close()


def h71_copy(c, t, starts):
    """A copy with everything: from ticket 83 on the arrangements have to be asked for."""
    body = {"starts_at": iso(starts)}
    reply = c.call("POST", f"/trips/{t}/copy", dict(body, **{"with": ["arrangements"]}), c.chair)
    if reply[0] == 400:
        reply = c.call("POST", f"/trips/{t}/copy", body, c.chair)
    return h71_done(reply, "copying the trip", 201)["id"]


def h71_lead(c, t, who):
    h71_done(c.call("PUT", f"/trips/{t}/leader", {"member_id": who.id}, c.chair), "naming a leader")


def h71_meal(c, t, name, date=None, kind="dinner", cook=None):
    body = {"name": name, "kind": kind, "ingredients": [{"item": "rice", "per_person": 100, "unit": "g"}]}
    if date:
        body["date"] = date
    m = h71_done(c.call("POST", f"/trips/{t}/meals", body, c.chair), "adding a meal", 201)["id"]
    if cook:
        h71_done(c.call("PATCH", f"/trips/{t}/meals/{m}", {"cook": cook.id}, c.chair), "naming a cook")
    return m


def h71_meal_row(c, t, meal, who=None):
    rows = ok(c.call("GET", f"/trips/{t}/meals", None, who or c.chair), 200).get("meals") or []
    row = next((m for m in rows if m.get("id") == meal), None)
    need(row is not None, "a meal is not in GET /trips/{id}/meals")
    return row


def h71_skips(c, t, meal, who):
    h71_done(c.call("POST", f"/trips/{t}/meals/{meal}/attendance", {"eating": False}, who), "saying one will not eat")


def h71_diet(c, who, *allergies):
    h71_done(c.call("PUT", "/diet", {"diet": "none", "allergies": list(allergies)}, who), "PUT /diet")


def h71_kit(c, t, who, name, count):
    h71_done(c.call("POST", f"/trips/{t}/kit/take", {"name": name, "count": count}, who), f"{who} taking kit")


def h71_free(c, t):
    """{name: (count, free)} of the trip's kit."""
    return {k.get("name"): (k.get("count"), k.get("free")) for k in c.view(t).get("kit") or []}


def h71_car(c, t, who, seats=3, leaves=None):
    leaves = leaves or START - hours(2)
    return h71_done(c.call("POST", f"/trips/{t}/cars", {"seats": seats, "from": "the station", "leaves_at": iso(leaves)}, who),
                    f"{who} offering a lift", 201)["id"]


def h71_ride(c, t, car, who):
    h71_done(c.call("POST", f"/trips/{t}/cars/{car}/ride", {}, who), f"{who} taking a seat")


def h71_cars(c, t):
    """[(driver, [(rider, seats)])]"""
    rows = h71_done(c.call("GET", f"/trips/{t}/cars", None, c.chair), "GET /trips/{id}/cars").get("cars")
    need(isinstance(rows, list), "GET /trips/{id}/cars has no list `cars`")
    return [(r.get("driver_id"), [(x.get("member_id"), x.get("seats")) for x in r.get("riders") or []]) for r in rows]


def h71_duty(c, t, who, name):
    h71_done(c.call("POST", f"/trips/{t}/duties", {"name": name}, who), f"{who} taking a duty")


def h71_duties(c, t):
    """[(name, people, free, [member ids])]"""
    rows = h71_done(c.call("GET", f"/trips/{t}/duties", None, c.chair), "GET /trips/{id}/duties").get("duties") or []
    return [(r.get("name"), r.get("people"), r.get("free"), [p.get("member_id") for p in r.get("done_by") or []])
            for r in rows]


def h71_going(c, t):
    """[(member id, guest name)] in sign-up order."""
    return [(e.get("member_id"), e.get("guest_name")) for e in c.view(t).get("going") or []]


def h71_wait_mail(c, mark, who, kind, why):
    need(c.wait(lambda: c.since(mark, who, kind)), why)
    return c.since(mark, who, kind)[-1]


# -------------------------------------------------------------------------------- 71 the menu by mail
def h71_menu(c, t, who=None, **body):
    return c.call("POST", f"/trips/{t}/menu", body, who or c.chair)


def h71_send_menu(c, t, sent=None, who=None, **body):
    j = h71_done(h71_menu(c, t, who, **body), "POST /trips/{id}/menu")
    need(sent is None or j.get("sent") == sent, f"POST /trips/{{id}}/menu answered {j}, not `sent` {sent}")


def h71_in_order(lines, want, whose):
    """Every line of `want` is there as it is, in that order (others may stand between them)."""
    where = []
    for line in want:
        need(line in lines, f"{whose} has not the line {line!r}: {lines}")
        where.append(lines.index(line))
    need(where == sorted(where), f"{whose} has its lines in another order than {want}: {lines}")


def h71_core(text):
    """The lines from the first meal to the allergies, without a greeting or a signature."""
    lines = h71_lines(text)
    first = next((i for i, line in enumerate(lines) if ", cook " in line or ", no cook yet" in line), None)
    end = next((i for i, line in enumerate(lines) if line.startswith("Allergies:")), None)
    need(first is not None and end is not None, f"there are no meals or no `Allergies:` in {text!r}")
    return lines[first:end + 1]


@check(71, "a", tags=("wording",))
def t71a_who_may_send_it_and_who_gets_it(c):
    """Organisers and the leader send it, to those going and never to those waiting (ticket 03); the refusals;
    one log entry (tickets 31 and 65); the sender is left out (ticket 38)."""
    a, b, w, x = c.members("Ann Lee", "Bo King", "Wanda Wren", "Xena Xu")
    t = h71_trip(c, places=2)
    bare = h71_trip(c, title="Plain walk")
    off = h71_trip(c, title="Called off")
    for p in (a, b):
        h71_book(c, t, p)
    h71_book(c, t, w, "waiting")
    h71_lead(c, t, a)
    h71_meal(c, t, "Chilli")
    h71_meal(c, off, "Chilli")
    h71_do(c, off, "cancel")
    # from ticket 87 on a sender is left out only if they ask for it; before it this call is refused and does nothing
    c.call("PATCH", "/me", {"own_copies": False}, a)
    mark = c.mark()
    for who in (b, w, x):
        h71_refused(h71_menu(c, t, who), 403, f"the menu sent by {who}, neither organiser nor leader,")
    h71_refused(h71_menu(c, 99999), 404, "the menu of a trip that does not exist")
    for bad in ("", "   ", "x" * 501, 5, ["Bring a mug"]):
        h71_refused(h71_menu(c, t, text=bad), 400, f"a menu with the text {str(bad)[:12]!r}")
    h71_refused(h71_menu(c, bare), 409, "the menu of a trip with no meals")
    h71_refused(h71_menu(c, off), 409, "the menu of a cancelled trip")
    c.quiet(1)
    need(not c.since(mark, kind="menu"), "a refused call sent the menu")

    log = h71_log(c)
    h71_send_menu(c, t, 2, text=" " + "x" * 500 + " ")
    h71_one_entry(log, h71_log(c), CHAIR, None, t, "an organiser's menu")
    for p in (a, b):
        m = h71_wait_mail(c, mark, p, "menu", f"{p}, who is going, got no mail of kind menu")
        need("Ridge walk" in m.get("subject", ""), "the subject of the menu does not name the trip")
    c.quiet(1.5)
    need(not c.since(mark, w, "menu"), "someone who is only waiting was sent the menu")
    need(len(c.since(mark, kind="menu")) == 2, "the menu did not go once to each of the two people going and to nobody else")

    mark, log = c.mark(), h71_log(c)
    h71_send_menu(c, t, 1, who=a)                 # the leader, who is going but is the sender
    h71_one_entry(log, h71_log(c), a.email, None, t, "the leader's menu")
    h71_wait_mail(c, mark, b, "menu", "the menu sent by the trip's leader did not arrive")
    c.quiet(1)
    need(len(c.since(mark, kind="menu")) == 1, "the leader who sent the menu, or someone not going, was mailed it too")
    mark = c.mark()
    h71_out(c, t, b)
    need(c.going(t) == [a.id, w.id], "the first in line did not get the free place")
    c.quiet(1.5)
    need(not c.since(mark, kind="menu"), "someone who got a place after the menu went was sent it")
    c.set_now(START + hours(3))
    h71_send_menu(c, t, 2)


@check(71, "b", tags=("wording",))
def t71b_what_it_says(c):
    """The text, the meals in the trip's order, the cook as the reader sees names (ticket 06), what is not for
    them, and the allergies; no address or phone number of another member (ticket 07)."""
    a, b, w = c.members("Ann Lee", "Bo King", "Wanda Wren")
    o = c.member("Olga Orr", organiser=True)
    t = h71_trip(c, places=4)
    h71_book(c, t, a, guest_name="Tom", guest_allergies=["sesame"])
    h71_book(c, t, b)
    h71_book(c, t, o)
    h71_book(c, t, w, "waiting")
    h71_diet(c, b, "peanut")
    h71_diet(c, w, "kiwi")
    h71_meal(c, t, "Soup", kind="lunch")
    chilli = h71_meal(c, t, "Chilli", "2027-01-21", cook=a)
    h71_meal(c, t, "Porridge", "2027-01-20", kind="breakfast")
    h71_skips(c, t, chilli, b)
    mark = c.mark()
    h71_send_menu(c, t, text="  Bring a mug  ")
    porridge, soup = "Wednesday 20 January 2027: Porridge (breakfast), no cook yet", "Soup (lunch), no cook yet"
    for who, line in ((b, "Thursday 21 January 2027: Chilli (dinner), cook Ann L. - not for you"),
                      (o, "Thursday 21 January 2027: Chilli (dinner), cook Ann Lee")):
        body = h71_wait_mail(c, mark, who, "menu", f"{who} got no mail of kind menu").get("body", "")
        h71_in_order(h71_lines(body), ["Bring a mug", porridge, line, soup, "Allergies: peanut, sesame"], f"the menu for {who}")
        need(body.count("not for you") == (1 if who is b else 0), f"the menu for {who} marks other meals as not for them")
        need("Answer by" not in body, "without the setting for it the menu has a last moment for answers")
    olga = c.since(mark, o, "menu")[0].get("body", "")
    need("Bo King" not in olga and "Bo K." not in olga, "the menu says who has an allergy or does not eat")

    mark = c.mark()
    h71_send_menu(c, t, text=f"Ring {b.phone} or write to {b.email} about the shopping")
    body = h71_wait_mail(c, mark, a, "menu", "the second menu did not arrive").get("body", "")
    need(b.phone not in body and b.email not in body.lower(), "the menu has another member's phone number or address in its body")

    quiet = h71_trip(c, title="Quiet walk")
    h71_book(c, quiet, a)
    h71_meal(c, quiet, "Stew")
    mark = c.mark()
    h71_send_menu(c, quiet)
    m = h71_wait_mail(c, mark, a, "menu", "the menu of the second trip did not arrive")
    h71_in_order(h71_lines(m.get("body")), ["Stew (dinner), no cook yet", "Allergies: none"], "the menu of a trip without allergies")


@check(71, "c", tags=("wording",), config={"meal_answers_close_day_before": True}, now=H71_APRIL)
def t71c_the_last_moment_and_reading_it(c):
    """`Answer by` while the reader's own last moment has not passed (ticket 01), and GET /trips/{id}/menu."""
    b, r = h71_zoned(c, "Bella Brook", H71_BISHKEK), h71_zoned(c, "Rosa Reed", H71_ROATAN)
    n, w, x = c.members("Nora North", "Wanda Wren", "Xena Xu")
    t = h71_trip(c, places=3, starts=at(2027, 5, 3, 8))
    for p in (b, r, n):
        h71_book(c, t, p)
    h71_book(c, t, w, "waiting")
    h71_meal(c, t, "Stew", "2027-05-03")
    curry = h71_meal(c, t, "Curry", "2027-05-04", cook=b)
    h71_meal(c, t, "Soup")
    h71_skips(c, t, curry, n)
    c.set_now(at(2027, 5, 2, 20))        # 3 May has begun in Bishkek, not in London or Roatan
    mark = c.mark()
    h71_send_menu(c, t)
    third, fourth = "Answer by Monday 3 May 2027 at 00:00", "Answer by Tuesday 4 May 2027 at 00:00"
    body = {}
    for who, zone, first, cook, end in ((b, f" ({H71_BISHKEK})", None, None, ""), (r, f" ({H71_ROATAN})", third, "Bella B.", ""),
                                        (n, "", third, "Bella B.", " - not for you")):
        body[who.id] = h71_wait_mail(c, mark, who, "menu", f"{who} got no mail of kind menu").get("body", "")
        lines = [line.rstrip(".") if line.startswith("Answer by") else line for line in h71_lines(body[who.id])]
        want = ["Monday 3 May 2027: Stew (dinner), no cook yet"] + ([first + zone] if first else [])
        got = [i for i, line in enumerate(lines) if line == want[0]]
        need(got, f"the menu for {who} has not the line {want[0]!r}: {lines}")
        if first:
            need(lines[got[0] + 1:got[0] + 2] == want[1:], f"under the first meal {who} does not read {want[1]!r}: {lines}")
        else:
            need(not lines[got[0] + 1].startswith("Answer by"), f"{who} is told to answer by a moment that has passed: {lines}")
        got = [i for i, line in enumerate(lines) if line.startswith("Tuesday 4 May 2027: Curry (dinner), cook ")]
        need(got and lines[got[0] + 1] == fourth + zone, f"under the second meal {who} does not read {fourth + zone!r}: {lines}")
        if cook:
            need(lines[got[0]].endswith(f"cook {cook}{end}"), f"{who} reads the second meal as {lines[got[0]]!r}")
        got = [i for i, line in enumerate(lines) if line == "Soup (dinner), no cook yet"]
        need(got and not lines[got[0] + 1].startswith("Answer by"), f"a meal without a date is missing or has a last moment: {lines}")
    need(h71_meal_row(c, t, curry, n).get("eating") is False and h71_meal_row(c, t, curry).get("headcount") == 2,
         "sending the menu changed somebody's answer")

    mark = c.mark()
    for p in (r, n):
        text = h71_done(c.call("GET", f"/trips/{t}/menu", None, p), "GET /trips/{id}/menu by someone going").get("text")
        need(isinstance(text, str) and h71_core(text) == h71_core(body[p.id]), f"{p} reads {text!r}, not the body of their mail")
    text = h71_done(c.call("GET", f"/trips/{t}/menu", None, c.chair), "GET /trips/{id}/menu by an organiser").get("text")
    need("Tuesday 4 May 2027: Curry (dinner), cook Bella Brook" in h71_lines(text), f"an organiser reads {text!r}, without the cook's full name")
    for who in (w, x):
        h71_refused(c.call("GET", f"/trips/{t}/menu", None, who), 403, f"GET /trips/{{id}}/menu by {who}, who is not going,")
    bare = h71_trip(c, title="Plain walk", starts=at(2027, 5, 20, 8))
    h71_refused(c.call("GET", f"/trips/{bare}/menu", None, c.chair), 409, "GET /trips/{id}/menu on a trip with no meals")
    c.quiet(1)
    need(not c.since(mark, kind="menu"), "reading the menu sent it")


@check(71, "r")
def t71r_waiting_members_hear_nothing_of_rooms_or_meals(c):
    """Tickets 03 and 30: no meal_moved and no room mail to someone who is only waiting. The menu is sent once
    first, only to show that 71 is built."""
    a, w = c.members("Ann Lee", "Wanda Wren")
    t = h71_trip(c, places=1)
    h71_book(c, t, a)
    h71_book(c, t, w, "waiting")
    meal = h71_meal(c, t, "Chilli", "2027-01-20")
    h71_done(h71_menu(c, t), "POST /trips/{id}/menu")
    h71_do(c, t, "cabins/hold")
    h71_done(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]}, c.chair), "PUT rooms")
    mark = c.mark()
    h71_done(c.call("PATCH", f"/trips/{t}/meals/{meal}", {"date": "2027-01-21"}, c.chair), "moving the meal")
    h71_do(c, t, "cabins/release")
    h71_wait_mail(c, mark, a, "meal_moved", "someone going was not told that the meal has moved")
    h71_wait_mail(c, mark, a, "room", "someone going was not told their room when the rooms were released")
    c.quiet(1.5)
    got = {m.get("kind") for m in c.since(mark, w)}
    need(not got & {"meal_moved", "room", "roomchanged"}, f"someone only waiting got mail of the kinds {sorted(got)}")


@check(71, "s", tags=("wording",))
def t71s_the_cooks_mail_is_as_it_was(c):
    """Ticket 07: `Eating:`, the diets with numbers and `Allergies:`, and no name but the reader's and those who
    sign. The menu is sent once first, only to show that 71 is built."""
    a, b = c.members("Ann Lee", "Bo King")
    t = h71_trip(c)
    h71_book(c, t, a)
    h71_book(c, t, b, guest_name="Tomasz")
    h71_done(c.call("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, b), "PUT /diet")
    meal = h71_meal(c, t, "Chilli", "2027-01-20")
    h71_meal(c, t, "Porridge", kind="breakfast", cook=b)
    h71_done(h71_menu(c, t), "POST /trips/{id}/menu")
    mark = c.mark()
    h71_done(c.call("POST", f"/trips/{t}/meals/{meal}/volunteer", {"role": "cook"}, a), "volunteering as cook")
    body = h71_wait_mail(c, mark, a, "meal_cook", "the cook got no mail of kind meal_cook").get("body", "")
    lines = h71_lines(body)
    for line in ("Eating: 3", "none: 2", "vegan: 1", "Allergies: peanut"):
        need(line in lines, f"the cook's mail has not the line {line!r}: {lines}")
    for word in ("Bo King", "Bo K.", "Tomasz", "Porridge", "not for you", "Answer by"):
        need(word not in body, f"the cook's mail has {word!r} in it")


# ------------------------------------------------------------------------------ 72 the trip's own time
def h71_zone_trip(c, zone, **more):
    """A trip with its own time zone; fails plainly where a trip has none."""
    t = h71_trip(c, timezone=zone, **more)
    got = h71_field(c.view(t), "timezone", "GET /trips/{id}")
    need(got == zone, f"a trip made with timezone {zone} has {got!r}")
    return t


@check(72, "a", tags=("export",), now=H71_APRIL)
def t72a_the_zone_and_local_start(c):
    """Setting, clearing, refusing it; `local_start` for each reader; no mail; the export."""
    r, n = h71_zoned(c, "Rosa Reed", H71_ROATAN), c.member("Nora North")
    t = h71_trip(c, starts=H71_MAY3)
    h71_book(c, t, r)
    for who, there in ((r, "2027-05-02 21:00"), (n, "2027-05-03 04:00")):
        h71_shows(c, t, who, "with no time zone set", timezone=None, local_start=there, starts_at=iso(H71_MAY3))
    mark = c.mark()
    h71_patch(c, t, timezone=H71_BISHKEK)
    for who in (r, n, c.chair):
        h71_shows(c, t, who, "with the trip in Bishkek", timezone=H71_BISHKEK, local_start="2027-05-03 09:00",
                  starts_at=iso(H71_MAY3))
    before = len(ok(c.call("GET", "/trips", None, c.chair), 200).get("trips") or [])
    for bad in ("Asia/Atlantis", "Bishkek o'clock", 6, True, [H71_BISHKEK]):
        h71_refused(c.call("PATCH", f"/trips/{t}", {"timezone": bad, "title": "Changed"}, c.chair), 400, f"PATCH with timezone {bad!r}")
        h71_refused(c.call("POST", "/trips", {"title": "Bad", "starts_at": iso(H71_MAY3), "places": 2, "timezone": bad}, c.chair),
                    400, f"POST /trips with timezone {bad!r}")
    need(len(ok(c.call("GET", "/trips", None, c.chair), 200).get("trips") or []) == before, "a refused POST /trips made a trip")
    h71_shows(c, t, n, "after refused changes", timezone=H71_BISHKEK, title="Ridge walk")
    h71_patch(c, t, places=5)
    h71_shows(c, t, n, "after a PATCH that does not mention it", timezone=H71_BISHKEK)
    made = h71_zone_trip(c, "America/New_York", starts=H71_MAY3, title="Made with one")

    def carried(d):
        me = h71_fresh(r)
        h71_shows(d, t, me, "after export and import", timezone=H71_BISHKEK, local_start="2027-05-03 09:00")
        h71_shows(d, made, me, "after export and import", timezone="America/New_York", local_start="2027-05-02 23:00")
    h71_imported(c, export(c), carried)

    def older(d):
        row = d.view(1)
        need(row.get("timezone", "missing") is None and row.get("local_start") == "2027-01-20 10:00",
             f"a trip from an older export has timezone {row.get('timezone', 'missing')!r} and local_start {row.get('local_start')!r}")
    h71_imported(c, old_export(), older)
    h71_patch(c, t, timezone=None)
    h71_shows(c, t, r, "after clearing it", timezone=None, local_start="2027-05-02 21:00")
    c.quiet(1.5)
    need(not c.since(mark, r, trip=True), "setting or clearing a trip's time zone sent mail")


@check(72, "b", now=H71_APRIL, config={"signup_closes_day_before": True, "joining_note_days": 3})
def t72b_the_date_there_for_everybody(c):
    """Reminder, note, `date`, `last_day`, `?date=`, the end of sign-ups and the year of the accounts go by the
    date there; hours and midnights stay where the member is; nothing is sent twice."""
    r, n, b = h71_zoned(c, "Rosa Reed", H71_ROATAN), c.member("Nora North"), h71_zoned(c, "Bella Brook", H71_BISHKEK)
    t = h71_zone_trip(c, H71_BISHKEK, starts=H71_MAY3, days=3)
    for p in (r, n):
        h71_book(c, t, p)
    due = {e.get("member_id"): e.get("reminder_at") for e in c.view(t).get("going") or []}
    want = {r.id: "2027-05-01T15:00:00Z", n.id: "2027-05-01T08:00:00Z"}
    need(due == want, f"for a trip on 3 May in Bishkek reminder_at is {due}, not {want}")
    row = h71_mine(c, t, r) or {}
    need((row.get("date"), row.get("last_day")) == ("2027-05-03", "2027-05-05"),
         f"a member in Roatan sees the days {row.get('date')} to {row.get('last_day')}, not 3 to 5 May")
    need(h71_mine(c, t, r, "?date=2027-05-05") and not h71_mine(c, t, r, "?date=2027-05-02"),
         "?date= on GET /me/trips does not go by the dates where the trip is")
    h71_shows(c, t, r, "for a trip of three days in Bishkek", last_day="2027-05-05")

    # the other way round: on 2 May for everybody, and sign-ups end at each member's own midnight
    west = h71_zone_trip(c, H71_ROATAN, starts=H71_MAY3, title="Reef walk")
    for who, closes in ((b, "2027-05-01T18:00:00Z"), (n, "2027-05-01T23:00:00Z"), (r, "2027-05-02T06:00:00Z")):
        h71_shows(c, west, who, "for a trip on 2 May in Roatan", signup_closes_at=closes)
    late = h71_zone_trip(c, H71_BISHKEK, starts=at(2027, 12, 31, 20), title="New year walk")
    h71_done(c.call("POST", f"/trips/{late}/costs", {"description": "Hut", "amount": "10.00", "paid_by": n.id}, c.chair),
             "recording a cost", 201)
    for year, there in ((2027, []), (2028, [(late, "2028-01-01")])):
        rows = ok(c.call("GET", f"/accounts?year={year}", None, c.chair), 200).get("trips") or []
        got = [(x.get("id"), x.get("date")) for x in rows]
        need(got == there, f"GET /accounts?year={year} lists {got}, not {there}: the trip starts on 1 January where it is")

    def got(who, kind):
        return len(c.since((), who, kind))
    c.set_now(at(2027, 4, 29, 15, 30))        # the note's hour in Roatan if the trip were on 2 May
    c.quiet(2)
    need(not got(r, "joining_note"), "the joining note went by the member's date and not by the trip's")
    c.set_now(at(2027, 4, 30, 15, 30))        # the right hour for it, and the wrong one for the reminder
    need(c.wait(lambda: got(r, "joining_note")), "the joining note did not come three days before the date there")
    c.quiet(2)
    need(not got(r, "reminder"), "a member in Roatan was reminded two days before their own date and not the trip's")
    c.set_now(at(2027, 5, 1, 15))
    need(c.wait(lambda: got(r, "reminder") and got(n, "reminder")), "the reminder did not come two days before the date there")
    h71_patch(c, t, timezone=None)
    h71_patch(c, t, timezone="America/New_York")
    c.quiet(2)
    need([got(p, k) for p in (r, n) for k in ("reminder", "joining_note")] == [1, 1, 1, 1],
         "after the time zone changed, somebody was reminded or sent the note a second time")
    c.set_now(at(2027, 5, 1, 20))
    h71_refused(c.signup(west, b), 409, "signing up after the day before is over in Bishkek")
    h71_book(c, west, n)


@check(72, "c", tags=("wording",), now=H71_APRIL, config={"meal_answers_close_day_before": True})
def t72c_the_clock_there(c):
    """The start and a car's time by the clock there for every reader; other times as before; a series and a copy."""
    r, n = h71_zoned(c, "Rosa Reed", H71_ROATAN), c.member("Nora North")
    t = h71_zone_trip(c, H71_BISHKEK, starts=H71_MAY3)
    for p in (r, n):
        h71_book(c, t, p)
    h71_meal(c, t, "Stew", "2027-05-03")
    start, leaves = "Monday 3 May 2027 at 09:00 (Asia/Bishkek)", "Monday 3 May 2027 at 07:00 (Asia/Bishkek)"
    car = h71_car(c, t, n, leaves=at(2027, 5, 3, 1))
    h71_ride(c, t, car, r)
    for p in (r, n):
        text = h71_done(c.call("GET", f"/trips/{t}/note", None, p), "GET /trips/{id}/note").get("text")
        need(f"When: {start}" in h71_lines(text), f"the note for {p} has not the line `When: {start}`: {h71_lines(text)[:4]}")
        need(p is n or any(line.startswith("Lift:") and leaves in line for line in h71_lines(text)),
             f"the note does not say that the car leaves at {leaves}: {h71_lines(text)}")
    text = h71_done(c.call("GET", f"/trips/{t}/sheet", None, c.chair), "GET /trips/{id}/sheet").get("text", "")
    need(start in text, "the trip sheet has not the time by the clock where the trip is")
    # a last moment is still written, and taken, where the member is (tickets 19 and 71)
    text = h71_done(c.call("GET", f"/trips/{t}/menu", None, r), "GET /trips/{id}/menu").get("text", "")
    need(f"Answer by Monday 3 May 2027 at 00:00 ({H71_ROATAN})" in text, f"the last moment for a meal is not in the reader's own zone: {text!r}")
    mark = c.mark()
    h71_done(c.call("DELETE", f"/trips/{t}/cars/{car}", None, n), "taking a car away")
    need(leaves in h71_text(h71_wait_mail(c, mark, r, "car_gone", "the rider was not told that the car has gone")),
         f"the car_gone mail does not write the car's time as {leaves}")
    c.set_now(at(2027, 5, 1, 15))
    for p in (r, n):
        need(start in h71_text(h71_wait_mail(c, (), p, "reminder", f"{p} got no reminder")), f"the reminder for {p} does not say {start}")

    # every week at ten in New York, where the clocks change on 7 November and in London on 31 October
    c.set_now(at(2027, 5, 2))
    j = h71_done(c.call("POST", "/trips", {"title": "Hudson walk", "starts_at": "2027-10-27T14:00:00Z", "places": 5,
                                          "timezone": "America/New_York", "repeat": {"every_days": 7, "times": 3}}, c.chair),
                 "POST /trips with repeat", 201)
    got = [(c.view(i).get("starts_at"), c.view(i).get("local_start")) for i in j.get("ids") or []]
    want = [("2027-10-27T14:00:00Z", "2027-10-27 10:00"), ("2027-11-03T14:00:00Z", "2027-11-03 10:00"),
            ("2027-11-10T15:00:00Z", "2027-11-10 10:00")]
    need(got == want, f"a weekly trip in New York starts at {got}, not {want}")
    # a copy keeps the time zone (ticket 33), and its dates move by the days between the two dates there (ticket 70)
    first = h71_zone_trip(c, H71_BISHKEK, starts=at(2027, 6, 1, 12), title="Lake walk", deposit_by="2027-05-20")
    copy = h71_copy(c, first, at(2028, 5, 30, 20))         # 31 May there, 30 May in London
    h71_shows(c, copy, n, "on a copy", timezone=H71_BISHKEK, local_start="2028-05-31 02:00", deposit_by="2028-05-19")


@check(72, "r", now=at(2027, 5, 1, 12))
def t72r_a_deadline_is_still_the_members_own_midnight(c):
    """Tickets 01, 24 and 41: `answers_by` and `pay_by` end at midnight where the member is, also on a trip that
    has a time zone of its own (which the notes ask for here)."""
    b, r, p = h71_zoned(c, "Bella Brook", H71_BISHKEK), h71_zoned(c, "Rosa Reed", H71_ROATAN), c.member("Paul Payne")
    ahead = h71_zone_trip(c, H71_BISHKEK, starts=at(2027, 6, 10, 8), title="Lake walk", answers_by="2027-06-01",
                          questions=[{"text": "Which train?"}])
    over = h71_zone_trip(c, H71_BISHKEK, starts=at(2027, 5, 20, 8), title="Hut weekend")
    for who in (b, r):
        h71_book(c, ahead, who)
    for who in (b, r, p):
        h71_book(c, over, who)
    h71_done(c.call("POST", f"/trips/{over}/costs", {"description": "Hut", "amount": "30.00", "paid_by": p.id}, c.chair),
             "recording a cost", 201)
    c.set_now(at(2027, 5, 21, 12))
    h71_do(c, over, "settle", {"pay_by": "2027-06-01"})

    def answer(who):
        return c.call("PUT", f"/trips/{ahead}/answers", {"answers": {"1": "The 7:10"}}, who)
    c.set_now(at(2027, 6, 1, 17, 59))
    h71_done(answer(b), "an answer from Bishkek just before midnight there")
    c.quiet(1.5)
    need(not c.since((), b, "pay_late"), "the member in Bishkek was chased before midnight there")
    c.set_now(at(2027, 6, 1, 18))
    h71_refused(answer(b), 409, "an answer from Bishkek after midnight there")
    h71_wait_mail(c, (), b, "pay_late", "the member in Bishkek was not chased at midnight there")
    c.set_now(at(2027, 6, 2, 5, 59))
    h71_done(answer(r), "an answer from Roatan just before midnight there")
    c.quiet(1.5)
    need(not c.since((), r, "pay_late"), "the member in Roatan was chased before midnight there")
    c.set_now(at(2027, 6, 2, 6))
    h71_refused(answer(r), 409, "an answer from Roatan after midnight there")
    h71_wait_mail(c, (), r, "pay_late", "the member in Roatan was not chased at midnight there")


@check(72, "s", now=at(2027, 12, 20, 12), config={"trip_sheet_hour": 18})
def t72s_the_year_of_a_walk_and_the_day_of_the_sheet(c):
    """Tickets 46 and 28, with a trip that is on 1 January 2028 where it is (as the notes ask)."""
    n = c.member("Nora North")
    t = h71_zone_trip(c, H71_BISHKEK, starts=at(2027, 12, 31, 20), title="New year walk")
    h71_book(c, t, n)
    for when in (at(2027, 12, 30, 18, 30), at(2027, 12, 31, 17, 59)):
        c.set_now(when)
        c.quiet(2)
        need(not c.since((), c.chair, "trip_sheet"), "the trip sheet came before 18:00 on the day before the date there")
    c.set_now(at(2027, 12, 31, 18))
    h71_wait_mail(c, (), c.chair, "trip_sheet", "the trip sheet did not come at 18:00 on the day before the date there")
    c.set_now(at(2028, 1, 2, 12))
    for year, want in ((2027, []), (2028, [(t, "2028-01-01")])):
        rows = ok(c.call("GET", f"/me/history?year={year}", None, n), 200).get("trips") or []
        got = [(x.get("id"), x.get("date")) for x in rows]
        need(got == want, f"/me/history?year={year} lists {got}, not {want}")
    need(len(c.since((), c.chair, "trip_sheet")) == 1, "the trip sheet was sent more than once")


# ---------------------------------------------------------------------------------- 73 away
def h71_span(first, last):
    return {"from": first, "to": last}


def h71_away(c, who, *spans, of=None):
    path = f"/members/{of.id}/away" if of else "/me/away"
    return c.call("PUT", path, {"away": list(spans)}, who)


def h71_set_away(c, who, *spans, of=None):
    """[(id, title)] of `going` in the answer."""
    j = h71_done(h71_away(c, who, *spans, of=of), "PUT /members/{id}/away" if of else "PUT /me/away")
    rows = h71_field(j, "going", "the answer about times away")
    need(isinstance(rows, list), "`going` in the answer about times away is not a list")
    return [(x.get("id"), x.get("title")) for x in rows]


def h71_need_away(c, who, want, when):
    rows = h71_field(h71_me(c, who), "away", "GET /me")
    got = [(x.get("from"), x.get("to")) for x in rows or []]
    need(got == want, f"{when} GET /me for {who} has away {got}, not {want}")


@check(73, "a", tags=("export",), now=H71_APRIL)
def t73a_the_times_themselves(c):
    """Setting them for oneself and for a member, `going` in the answer, bad values, what is over, the log
    (ticket 31), a merge, the export."""
    a, g = c.members("Ann Lee", "Gus Gale")
    b, r = h71_zoned(c, "Bella Brook", H71_BISHKEK), h71_zoned(c, "Rosa Reed", H71_ROATAN)
    h71_need_away(c, a, [], "at first")
    last = h71_trip(c, starts=at(2027, 5, 14, 8), title="Last day")
    first = h71_trip(c, starts=at(2027, 5, 1, 8), title="First day")
    off = h71_trip(c, starts=at(2027, 5, 5, 8), title="Called off")
    after = h71_trip(c, starts=at(2027, 5, 15, 8), title="Day after")
    full = h71_trip(c, places=1, starts=at(2027, 5, 6, 8), title="Full")
    for t in (last, first, off, after):
        h71_book(c, t, a)
    h71_book(c, full, g)
    h71_book(c, full, a, "waiting")
    h71_do(c, off, "cancel")
    got = h71_set_away(c, a, h71_span("2027-06-01", "2027-06-02"), h71_span("2027-05-01", "2027-05-14"), h71_span("2027-05-01", "2027-05-03"))
    need(got == [(first, "First day"), (last, "Last day")],
         f"`going` is {got}, not the trips on the first and on the last day away, soonest first")
    mine = [("2027-05-01", "2027-05-03"), ("2027-05-01", "2027-05-14"), ("2027-06-01", "2027-06-02")]
    h71_need_away(c, a, mine, "after setting three times,")
    need((a.id, None) in h71_going(c, first) and (a.id, None) in h71_going(c, last), "someone going lost their place")
    fine = h71_span("2027-07-01", "2027-07-01")
    for bad, why in (([fine, h71_span("2027-05-14", "2027-05-13")], "a `to` before its `from`"),
                     ([fine, h71_span("2027-02-30", "2027-03-02")], "30 February"), ([h71_span("1 May", "2 May")], "words for dates"),
                     ([{"from": "2027-05-01"}], "no `to`")):
        h71_refused(h71_away(c, a, *bad), 400, f"PUT /me/away with {why}")
    s, j = h71_away(c, a, *[fine] * 21)
    need(400 <= s < 500, f"PUT /me/away with 21 times answered {s}, not a refusal")
    h71_need_away(c, a, mine, "after refused calls")
    h71_need_away(c, g, [], "for somebody else")

    # an organiser does it for a member
    log = h71_log(c)
    got = h71_set_away(c, c.chair, h71_span("2027-05-06", "2027-05-06"), of=g)
    need(got == [(full, "Full")], f"for a member, `going` is {got}, not the trip they are going on")
    h71_one_entry(log, h71_log(c), CHAIR, g.email, None, "an organiser setting a member's times away")
    h71_need_away(c, g, [("2027-05-06", "2027-05-06")], "after an organiser set it,")
    log = h71_log(c)
    h71_set_away(c, g, h71_span("2027-05-06", "2027-05-06"), h71_span("2027-05-06", "2027-05-07"))
    h71_one_entry(log, h71_log(c), g.email, g.email, None, "a member setting their own times away")
    h71_set_away(c, g, h71_span("2027-05-06", "2027-05-06"))
    h71_refused(h71_away(c, a, fine, of=g), 403, "a member setting someone else's times away")
    h71_refused(c.call("PUT", "/members/99999/away", {"away": [fine]}, c.chair), 404, "times away for a member who does not exist")
    gone = c.member("Lou Left")
    h71_done(c.call("DELETE", f"/members/{gone.id}", None, c.chair), "removing a member")
    h71_refused(h71_away(c, c.chair, fine, of=gone), 404, "times away for a member who was removed")

    # a merge: the one who stays has the times of both
    twin = c.member("Gus Gale", email="gus.work@members.example")
    h71_set_away(c, twin, h71_span("2027-04-25", "2027-05-02"))
    h71_done(c.call("POST", f"/members/{twin.id}/merge", {"into": g.id}, c.chair), "merging two entries")
    both = [("2027-04-25", "2027-05-02"), ("2027-05-06", "2027-05-06")]
    h71_need_away(c, g, both, "after a merge")

    def carried(d):
        h71_need_away(d, h71_fresh(a), mine, "after export and import")
        h71_need_away(d, h71_fresh(g), both, "after export and import")
    h71_imported(c, export(c), carried)
    h71_imported(c, old_export(), lambda d: h71_need_away(d, Person("Anna Ash", "anna.ash@members.example", ""), [], "from an older export"))

    # 3 May has begun in Bishkek and not in Roatan
    for p in (b, r):
        h71_set_away(c, p, h71_span("2027-04-29", "2027-05-02"), h71_span("2027-05-03", "2027-05-03"))
    c.set_now(at(2027, 5, 2, 20))
    h71_need_away(c, b, [("2027-05-03", "2027-05-03")], "when the first time is over where they are,")
    h71_need_away(c, r, [("2027-04-29", "2027-05-02"), ("2027-05-03", "2027-05-03")], "on the last day of the first time")
    h71_need_away(c, a, mine, "with a time still running")
    need(h71_set_away(c, a) == [], "with no times away the answer has trips in `going`")
    h71_need_away(c, a, [], "after an empty list")


@check(73, "b", now=H71_APRIL)
def t73b_signing_up_and_seeing_it(c):
    """Refused for oneself, by the member's own calendar and on any day of the trip; not when an organiser signs
    somebody up; `away` on trips; `for_me=1`."""
    b, r = h71_zoned(c, "Bella Brook", H71_BISHKEK), h71_zoned(c, "Rosa Reed", H71_ROATAN)
    n, g = c.members("Nora North", "Gus Gale")
    o = c.member("Olga Orr", organiser=True)
    t = h71_trip(c, starts=at(2027, 5, 1, 3), title="Early walk")          # 1 May in Bishkek, 30 April in Roatan
    for p in (b, r):
        h71_set_away(c, p, h71_span("2027-05-01", "2027-05-02"))
    h71_refused(c.signup(t, b), 409, "signing up for a trip on the first day away")
    h71_shows(c, t, b, "on the first day away", away=True)
    h71_shows(c, t, r, "on the day before the time away", away=False)
    h71_book(c, t, r)
    need(h71_field(h71_mine(c, t, r), "away", "an entry in GET /me/trips") is False, "GET /me/trips has a trip on the day before as away")
    # ticket 72: a trip with a time zone has its date there, for everybody
    there = h71_trip(c, starts=at(2027, 5, 1, 3), title="Lake walk", timezone=H71_BISHKEK)
    h71_shows(c, there, r, "when the trip is on 1 May by its own time zone", away=True)
    h71_refused(c.signup(there, r), 409, "signing up for a trip that is on the first day away where it is")

    h71_set_away(c, n, h71_span("2027-06-13", "2027-06-27"))
    long = h71_trip(c, starts=at(2027, 6, 11, 8), title="Long weekend", days=3)      # 11 to 13 June
    short = h71_trip(c, starts=at(2027, 6, 11, 8), title="Two days", days=2)
    full = h71_trip(c, places=1, starts=at(2027, 6, 27, 8), title="Full walk")
    h71_book(c, full, g)
    j = h71_refused(c.signup(long, n), 409, "signing up for a trip whose last day is the first day away")
    for day in ("13", "27"):
        need(re.search(rf"(?<!\d){day}(?!\d)", j["message"]), f"the refusal does not have the two dates in it: {j['message']!r}")
    h71_refused(c.signup(full, n), 409, "signing up to wait for a trip on the last day away")
    need(c.waiting(full) == [], "somebody who was refused is on the waiting list")
    h71_shows(c, long, n, "with one day in common", away=True)
    h71_shows(c, short, n, "with no day in common", away=False)

    def for_me():
        return {i for i in (long, short, full) if h71_listed(c, i, n, "?for_me=1")}
    need(for_me() == {short}, "GET /trips?for_me=1 does not leave out just the trips in the caller's time away")
    j = h71_done(c.signup(long, c.chair, member_id=n.id), "an organiser signing up somebody who is away")
    need(j.get("status") == "going", f"signed up by an organiser they are {j}, not going")
    need(for_me() == {long, short}, "GET /trips?for_me=1 leaves out a trip on which the caller is booked")
    need(h71_field(h71_mine(c, long, n), "away", "an entry in GET /me/trips") is True, "GET /me/trips has not the trip as away")
    h71_set_away(c, o, h71_span("2027-06-11", "2027-06-11"))
    h71_refused(c.signup(short, o), 409, "an organiser signing up for themselves while away")
    h71_book(c, short, n)


@check(73, "c")
def t73c_waiting_while_away(c):
    """A free place passes them by and they keep their position; back in line as soon as it no longer applies; a
    place already on offer stays, and can be accepted."""
    g, a, b, d = c.members("Gus Gale", "Ann Lee", "Bo King", "Dora Dale")
    t = h71_trip(c, places=1)
    moved = h71_trip(c, places=1, title="Moved walk")
    for trip in (t, moved):
        h71_book(c, trip, g)
        h71_book(c, trip, a, "waiting")
    h71_book(c, t, b, "waiting")
    span = h71_span("2027-01-19", "2027-01-20")
    need(h71_set_away(c, a, span) == [], "trips on which they are only waiting are in `going`")

    def in_line(trip):
        rows = h71_done(c.call("GET", f"/trips/{trip}/waiting", None, c.chair), "GET /trips/{id}/waiting").get("waiting") or []
        return [(x.get("member_id"), h71_field(x, "away", "an entry in GET /trips/{id}/waiting")) for x in rows]
    need(in_line(t) == [(a.id, True), (b.id, False)], f"the waiting list is {in_line(t)}: `away` or the order is wrong")
    mark = c.mark()
    h71_out(c, t, g)
    need(c.going(t) == [b.id] and in_line(t) == [(a.id, True)], "the free place did not go to the second in line, past the one who is away")
    need((h71_mine(c, t, a) or {}).get("position") == 1, "somebody passed over did not keep their position")
    h71_patch(c, t, places=2)
    h71_out(c, moved, g)
    c.quiet(1.5)
    need(c.going(t) == [b.id] and c.going(moved) == [], "somebody who is away was moved up into a free place")
    got = [m.get("kind") for m in c.since(mark, a, trip=True) if m.get("kind") != "changed"]
    need(not got, f"somebody who is away was sent mail of the kinds {got} when places came free")
    h71_patch(c, moved, starts_at=iso(START + days(1)))
    need(c.wait(lambda: c.going(moved) == [a.id]), "when the trip was moved out of their time away they did not get the free place")
    need(c.going(t) == [b.id], "somebody still away on the other trip was moved up there")
    h71_set_away(c, a)
    need(c.wait(lambda: c.going(t) == [b.id, a.id]), "with no time away any more the first in line did not get the free place")

    # in the last hours, when places are only offered
    late = h71_trip(c, places=1, title="Late walk")
    h71_book(c, late, g)
    h71_book(c, late, d, "waiting")
    e = c.member("Edda Eck")
    h71_book(c, late, e, "waiting")
    h71_set_away(c, d, span)
    c.set_now(START - hours(20))
    h71_out(c, late, g)

    def offered(who):
        return (h71_mine(c, late, who) or {}).get("status") == "offered"
    need(c.wait(lambda: offered(e)), "in the last hours the place was not offered to somebody waiting who is not away")
    need(not offered(d), "in the last hours the place was offered to somebody who is away")
    h71_set_away(c, e, span)
    need(offered(e), "a place already on offer was taken back when they said they are away")
    j = h71_done(c.accept(late, e), "accepting a place while away")
    need(j.get("status", "going") == "going" and c.going(late) == [e.id], "accepting the place did not put them on the trip")


# ------------------------------------------------------------------- 74 a cancelled trip gives it all back
H71_KIT = [{"name": "rope", "count": 3}, {"name": "helmet", "count": 4}]
H71_DUTIES = [{"name": "sweeping", "people": 2}, {"name": "washing up", "people": 1}]
H71_GIVEN_BACK = "Please take your kit, lift and duties again."


def h71_laden(c, t, a, b):
    """Ann, with a guest, has kit, two seats and both duties; Bo drives and has a rope."""
    h71_book(c, t, a, guest_name="Tom")
    h71_book(c, t, b)
    h71_kit(c, t, a, "helmet", 2)
    h71_kit(c, t, a, "rope", 1)
    h71_kit(c, t, b, "rope", 1)
    h71_ride(c, t, h71_car(c, t, b), a)
    h71_duty(c, t, a, "washing up")
    h71_duty(c, t, a, "sweeping")


def h71_nothing_taken(c, t, when):
    need(h71_free(c, t) == {"rope": (3, 3), "helmet": (4, 4)}, f"{when} the kit (count, free) is {h71_free(c, t)}, not all free")
    need(h71_cars(c, t) == [], f"{when} the trip still has cars: {h71_cars(c, t)}")
    want = [("sweeping", 2, 2, []), ("washing up", 1, 1, [])]
    need(h71_duties(c, t) == want, f"{when} the duties are {h71_duties(c, t)}, not {want}")


def h71_line(m, start):
    """The one line of a mail that starts like this, or None."""
    return next((line for line in h71_lines(m.get("body")) if line.startswith(start)), None)


@check(74, "a")
def t74a_however_it_came_to_be_cancelled(c):
    """By an organiser, with the rest of its series, or for want of people: kit, cars and duties are free, the
    lists stay, and restoring brings back the bookings and none of the rest."""
    a, b = c.members("Ann Lee", "Bo King")
    single = h71_trip(c, kit=H71_KIT, duties=H71_DUTIES)
    short = h71_trip(c, title="Short walk", kit=H71_KIT, duties=H71_DUTIES, needs_at_least=9, decide_by="2027-01-11", cancel_if_short=True)
    series = h71_done(c.call("POST", "/trips", {"title": "Weekly walk", "starts_at": iso(START), "places": 6, "kit": H71_KIT,
                                               "duties": H71_DUTIES, "repeat": {"every_days": 7, "times": 2}}, c.chair),
                      "POST /trips with repeat", 201).get("ids")
    need(isinstance(series, list) and len(series) == 2, f"POST /trips with repeat answered `ids` {series!r}, not two trips")
    trips = [single, short] + series
    for t in trips:
        h71_laden(c, t, a, b)
        need(h71_free(c, t) == {"rope": (3, 1), "helmet": (4, 2)}, "what people took is not taken before the trip is cancelled")
    h71_do(c, single, "cancel")
    h71_nothing_taken(c, single, "after an organiser cancelled it")
    h71_do(c, series[0], "cancel", {"series": "rest"})
    for t in series:
        h71_nothing_taken(c, t, "after the rest of the series was cancelled")
    c.set_now(at(2027, 1, 12, 1))
    need(c.wait(lambda: c.view(short).get("cancelled") is True), "a trip that is short of people was not cancelled")
    h71_nothing_taken(c, short, "after it was cancelled for want of people")
    for t in (single, short, series[1]):
        h71_do(c, t, "restore")
        need(h71_going(c, t) == [(a.id, "Tom"), (b.id, None)], f"after restoring, the people going are {h71_going(c, t)}")
        h71_nothing_taken(c, t, "after it was restored")


@check(74, "b", tags=("wording", "export"))
def t74b_the_two_mails(c):
    """`No longer yours:` in the cancelled mail of those who had something, the line in their reopened mail, also
    from an export, and no mail about each thing."""
    a, b, d, w = c.members("Ann Lee", "Bo King", "Cy Dale", "Wanda Wren")
    t = h71_trip(c, places=4, kit=H71_KIT, duties=H71_DUTIES)
    h71_laden(c, t, a, b)
    h71_book(c, t, d)
    h71_book(c, t, w, "waiting")
    mark = c.mark()
    h71_do(c, t, "cancel")
    want = {a: "No longer yours: rope 1, helmet 2, a seat in a car, sweeping, washing up", b: "No longer yours: rope 1, your car",
            d: None, w: None}
    for p, line in want.items():
        m = h71_wait_mail(c, mark, p, "cancelled", f"{p} was not told that the trip is cancelled")
        got = h71_line(m, "No longer yours")
        need((got or "").rstrip(".") == (line or ""), f"the cancelled mail of {p} has the line {got!r}, not {line!r}")
    c.quiet(1.5)
    kinds = sorted(m.get("kind") for p in want for m in c.since(mark, p, trip=True))
    need(kinds == ["cancelled"] * 4, f"cancelling sent the mails {kinds}, not one `cancelled` to each of four people")

    def reopened(club, when):
        before = club.mark()
        h71_do(club, t, "restore")
        for p, line in want.items():
            m = h71_wait_mail(club, before, p, "reopened", f"{when} {p} was not told that the trip is back on")
            need((H71_GIVEN_BACK in h71_lines(m.get("body"))) == (line is not None),
                 f"{when} the reopened mail of {p} {'has not' if line else 'has'} the line {H71_GIVEN_BACK!r}")
    h71_imported(c, export(c), lambda e: reopened(e, "in a club started from an export,"))
    reopened(c, "in the same club,")
    h71_imported(c, old_export(), lambda e: need(e.view(1).get("cancelled") is False, "an older export did not load as it was"))


@check(74, "c", tags=("wording",))
def t74c_taking_it_again(c):
    """After restoring, anybody may have what is free; a second cancelling speaks only of what was taken since."""
    a, b, d = c.members("Ann Lee", "Bo King", "Cy Dale")
    t = h71_trip(c, places=6, kit=H71_KIT, duties=H71_DUTIES)
    h71_laden(c, t, a, b)
    h71_book(c, t, d)
    h71_do(c, t, "cancel")
    h71_do(c, t, "restore")
    h71_nothing_taken(c, t, "after cancelling and restoring")
    h71_duty(c, t, d, "washing up")              # it was Ann's and wants one person
    car = h71_car(c, t, d)                       # a driver now, and so is Bo again
    h71_car(c, t, b)
    h71_ride(c, t, car, a)
    h71_done(c.call("POST", f"/trips/{t}/cars/{car}/ride", {"ride": False}, a), "giving up a seat")
    h71_kit(c, t, d, "helmet", 1)
    need(h71_cars(c, t) == [(d.id, []), (b.id, [])], f"after the restore the cars are {h71_cars(c, t)}")
    mark = c.mark()
    h71_do(c, t, "cancel")
    h71_nothing_taken(c, t, "after cancelling a second time")
    want = {a: None, b: "No longer yours: your car", d: "No longer yours: helmet 1, your car, washing up"}
    for p, line in want.items():
        got = h71_line(h71_wait_mail(c, mark, p, "cancelled", f"{p} was not told of the second cancelling"), "No longer yours")
        need((got or "").rstrip(".") == (line or ""), f"the second cancelled mail of {p} has the line {got!r}, not {line!r}")
    mark = c.mark()
    h71_do(c, t, "cancel")                       # it is cancelled already
    h71_do(c, t, "restore")
    for p, line in want.items():
        m = h71_wait_mail(c, mark, p, "reopened", f"{p} was not told that the trip is back on")
        need((H71_GIVEN_BACK in h71_lines(m.get("body"))) == (line is not None),
             f"the second reopened mail of {p} {'has not' if line else 'has'} the line {H71_GIVEN_BACK!r}")
    need(not c.since(mark, kind="cancelled"), "cancelling a cancelled trip sent mail")


@check(74, "r")
def t74r_leader_cooks_and_order_stay(c):
    """Tickets 20, 31 and 06: a restored trip has its leader, its cooks and its order, and nobody is told that
    they have gone. (It needs only tickets 31 and 51, and fails on service/ for want of those.)"""
    a, b, d, v, w = c.members("Ann Lee", "Bo King", "Cy Dale", "Vera Vale", "Wanda Wren")
    t = h71_trip(c, places=3)
    for p in (b, a, d):
        h71_book(c, t, p)
    for p in (v, w):
        h71_book(c, t, p, "waiting")
    h71_done(c.call("PUT", f"/trips/{t}/waiting", {"member_ids": [w.id, v.id]}, c.chair), "PUT /trips/{id}/waiting")
    h71_lead(c, t, a)
    chilli, soup = h71_meal(c, t, "Chilli", cook=a), h71_meal(c, t, "Soup", cook=b)
    mark = c.mark()
    for word in ("cancel", "restore"):
        h71_do(c, t, word)
        need(c.view(t).get("leader_id") == a.id, f"after {word} the trip has not the leader it had")
    need([h71_meal_row(c, t, m).get("cook") for m in (chilli, soup)] == [a.id, b.id], "a restored trip has not the cooks it had")
    need(c.going(t) == [b.id, a.id, d.id] and c.waiting(t) == [w.id, v.id], "a restored trip has another order of going or waiting")
    c.quiet(1.5)
    got = {m.get("kind") for m in c.since(mark, trip=True)}
    need(not got & {"leader_gone", "meal_cook_gone"}, f"cancelling and restoring sent mail of the kinds {sorted(got)}")


@check(74, "s", config={"mileage_rate": 0.45})
def t74s_money_and_answers_stay(c):
    """Tickets 40, 41 and 42: the fuel, the deposits and the answers are as before after cancelling and
    restoring. (It needs only those tickets, and fails on service/ for want of them.)"""
    a, b, d = c.members("Ann Lee", "Bo King", "Cy Dale")
    t = h71_trip(c, deposit="20.00", questions=[{"text": "Which train?"}, {"text": "Crampons?", "choices": ["Yes", "No"]}])
    for p in (a, b, d):
        h71_book(c, t, p)
    car = h71_car(c, t, a)
    h71_ride(c, t, car, b)
    n = h71_done(c.call("POST", f"/trips/{t}/cars/{car}/fuel", {"miles": 10}, a), "entering the fuel")["cost_id"]
    h71_done(c.call("POST", f"/trips/{t}/deposits", {"member_id": b.id, "held_by": a.id}, c.chair), "recording a deposit")
    h71_done(c.call("PUT", f"/trips/{t}/answers", {"answers": {"1": "The 7:10", "2": "No"}}, b), "answering")

    def standing():
        costs = ok(c.call("GET", f"/trips/{t}/costs", None, c.chair), 200).get("costs") or []
        paid = h71_done(c.call("GET", f"/trips/{t}/deposits", None, c.chair), "GET deposits").get("deposits") or []
        said = h71_done(c.call("GET", f"/trips/{t}/answers", None, c.chair), "GET answers").get("people") or []
        return ([(x.get("id"), x.get("description"), x.get("amount_pence"), x.get("paid_by"), x.get("shared_by")) for x in costs],
                [(x.get("member_id"), x.get("due_pence"), x.get("paid_pence"), x.get("held_by")) for x in paid],
                [(x.get("member_id"), x.get("answers")) for x in said if x.get("answers") and any(x["answers"].values())])
    before = standing()
    need(before[0] == [(n, "Fuel", 450, a.id, [a.id, b.id])], f"the fuel is {before[0]}, not 450 pence shared by driver and rider")
    need(before[1] == [(a.id, 2000, 0, None), (b.id, 2000, 2000, a.id), (d.id, 2000, 0, None)], f"the deposits are {before[1]}")
    need(before[2] == [(b.id, {"1": "The 7:10", "2": "No"})], f"the answers are {before[2]}")
    for word in ("cancel", "restore"):
        h71_do(c, t, word)
    after = standing()
    for what, old, new in zip(("costs", "deposits", "answers"), before, after):
        need(old == new, f"after cancelling and restoring the {what} are {new}, not {old}")


# ------------------------------------------------------------------------------- 75 give my place
def h71_give(c, t, who, to):
    return c.call("POST", f"/trips/{t}/give", {"to": to.email if isinstance(to, Person) else to}, who)


def h71_offer(c, t, who, to):
    s, j = h71_give(c, t, who, to)
    need(s == 200 and j == {}, f"POST /trips/{{id}}/give to {to} answered {s} {str(j)[:120]}, not 200 with {{}}")


def h71_take(c, t, who):
    return c.call("POST", f"/trips/{t}/take", {}, who)


def h71_taken(c, t, who):
    j = h71_done(h71_take(c, t, who), f"POST /trips/{{id}}/take by {who}")
    need(j.get("status") == "going", f"taking the place answered {j}, not `going`")


def h71_from(c, t, who, name, when):
    h71_shows(c, t, who, when, offered_by=name)


@check(75, "a", tags=("wording",))
def t75a_offering_a_place(c):
    """One place to one person at a time; the answer never tells who is in the club; the mail; the refusals."""
    a, b, w, x, y = c.members("Ann Lee", "Bo King", "Wanda Wren", "Xena Xu", "Yves Young")
    o = c.member("Olga Orr", organiser=True)
    t = h71_trip(c, places=2)
    for p in (a, b):
        h71_book(c, t, p)
    h71_book(c, t, w, "waiting")
    mark = c.mark()
    h71_offer(c, t, a, "nobody.here@elsewhere.example")
    h71_offer(c, t, a, b)                              # going already
    c.quiet(1.5)
    need(not c.since(mark, trip=True), "a place offered to nobody we know, or to somebody going, sent mail")
    h71_from(c, t, x, None, "before anything is offered to them")

    h71_offer(c, t, a, x)
    m = h71_wait_mail(c, mark, x, "place_given", "the member it was offered to got no mail of kind place_given")
    # ticket 06: a member reads another's name in the short form
    need("Ann L." in h71_text(m) and "Ann Lee" not in h71_text(m), "the place_given mail does not name the giver as Ann L.")
    need("Ridge walk" in h71_text(m), "the place_given mail does not name the trip")
    h71_from(c, t, x, "Ann L.", "with a place on offer")
    h71_from(c, t, y, None, "with a place on offer to somebody else")
    need(c.going(t) == [a.id, b.id] and c.waiting(t) == [w.id], "offering a place already changed who is going or waiting")
    h71_offer(c, t, a, x)
    c.quiet(1.5)
    need(len(c.since(mark, x, "place_given")) == 1, "offering it again to the same person sent a second mail")

    mark = c.mark()
    h71_offer(c, t, a, w)                              # someone waiting is not going, so may have it
    h71_wait_mail(c, mark, w, "place_given", "somebody waiting was not told of the place on offer to them")
    h71_from(c, t, w, "Ann L.", "with the place on offer to them now")
    h71_from(c, t, x, None, "when the place was offered to another")
    h71_refused(h71_take(c, t, x), 409, "taking a place that is on offer to another now")
    h71_offer(c, t, a, o)
    h71_from(c, t, o, "Ann Lee", "for an organiser")
    h71_offer(c, t, a, None)
    h71_from(c, t, o, None, "when the place was taken back")
    h71_refused(h71_take(c, t, o), 409, "taking a place that was taken back")
    c.quiet(1.5)
    need(not c.since(mark, x, trip=True) and len(c.since(mark, o, trip=True)) == 1, "taking a place back was mailed")

    for who in (w, y):
        h71_refused(h71_give(c, t, who, x), 409, f"{who}, who is not going, giving a place")
    for bad, why in (({}, "no `to`"), ({"to": 5}, "a number for `to`"), ({"to": a.email}, "the caller's own address")):
        h71_refused(c.call("POST", f"/trips/{t}/give", bad, a), 400, f"POST /trips/{{id}}/give with {why}")
    h71_refused(h71_give(c, 99999, a, x), 404, "giving a place on a trip that does not exist")
    off = h71_trip(c, title="Called off")
    h71_book(c, off, a)
    h71_do(c, off, "cancel")
    h71_refused(h71_give(c, off, a, x), 409, "giving a place on a cancelled trip")
    h71_offer(c, t, b, x)
    c.set_now(START)
    h71_refused(h71_give(c, t, a, x), 409, "giving a place on a trip that has started")
    h71_refused(h71_take(c, t, x), 409, "taking a place on a trip that has started")


@check(75, "b", tags=("wording",))
def t75b_taking_it(c):
    """In the giver's stead and place in the order, past the waiting list and closed sign-ups, without a guest; the
    oldest offer first; what would refuse a sign-up refuses it, and the offer stands."""
    a, b, v, w, x = c.members("Ann Lee", "Bo King", "Vera Vale", "Wanda Wren", "Xena Xu")
    t = h71_trip(c, places=3)
    h71_refused(h71_take(c, t, x), 409, "taking a place when none is on offer")
    h71_book(c, t, a, guest_name="Tom")
    h71_book(c, t, b)
    h71_book(c, t, x, "waiting", guest_name="Zed")
    h71_book(c, t, w, "waiting")
    h71_book(c, t, v, "waiting")
    h71_offer(c, t, a, x)
    mark = c.mark()
    h71_taken(c, t, x)
    need(h71_going(c, t) == [(x.id, None), (b.id, None), (w.id, None)],
         f"the people going are {h71_going(c, t)}: not the new one first and alone, then Bo, then the first waiting in the guest's place")
    need(c.waiting(t) == [v.id], "the waiting list is not just the one who was second in line")
    m = h71_wait_mail(c, mark, a, "place_taken_over", "the giver got no mail of kind place_taken_over")
    need("Xena X." in h71_text(m) and "Ridge walk" in h71_text(m), "the place_taken_over mail does not name who took it and the trip")
    c.quiet(1.5)
    need([m.get("kind") for m in c.since(mark, a, trip=True)] == ["place_taken_over"], "the giver got more than the one mail")
    h71_from(c, t, x, None, "after taking it")

    # full, the waiting list full, sign-ups closed by hand; two offers; nobody waiting moves up
    full = h71_trip(c, places=2, title="Full walk", reserve_limit=1)
    for p in (a, b):
        h71_book(c, full, p)
    h71_book(c, full, w, "waiting")
    h71_do(c, full, "signups/close")
    h71_offer(c, full, b, x)
    c.set_now(T0 + hours(1))
    h71_offer(c, full, a, x)
    h71_from(c, full, x, "Bo K.", "with two places on offer, Bo's first,")
    h71_patch(c, full, needs_trips=1)                  # ticket 53: they have done no walk
    h71_refused(h71_take(c, full, x), 409, "taking a place on a trip that needs more walks than they have done")
    h71_patch(c, full, needs_trips=0)
    h71_set_away(c, x, h71_span("2027-01-20", "2027-01-20"))      # ticket 73
    h71_refused(h71_take(c, full, x), 409, "taking a place on a trip in their time away")
    h71_from(c, full, x, "Bo K.", "after refused calls")
    need(c.going(full) == [a.id, b.id], "a refused call changed who is going")
    h71_set_away(c, x)
    h71_taken(c, full, x)
    need(c.going(full) == [a.id, x.id] and c.waiting(full) == [w.id], "the oldest offer was not the one taken, or somebody waiting moved up")
    h71_from(c, full, x, None, "now that they have a place")
    h71_out(c, full, x)
    h71_from(c, full, x, None, "after they had a place and dropped out")


@check(75, "c", tags=("export",))
def t75c_when_an_offer_ends_and_the_money(c):
    """An offer ends with the giver's place, with the trip and with a place got otherwise; it is in the export; a
    late giver shares no costs, and a deposit stays the giver's."""
    a, b, x = c.members("Ann Lee", "Bo King", "Xena Xu")
    gone, off, own = (h71_trip(c, title=name) for name in ("Gone", "Called off", "Own place"))
    for t in (gone, off, own):
        h71_book(c, t, a)
        h71_offer(c, t, a, x)
        h71_from(c, t, x, "Ann L.", "with a place on offer")
    h71_out(c, gone, a)
    h71_from(c, gone, x, None, "after the giver dropped out")
    h71_book(c, gone, a)
    h71_from(c, gone, x, None, "after the giver dropped out and signed up again")
    h71_refused(h71_take(c, gone, x), 409, "taking an offer that ended with the giver's place")
    h71_do(c, off, "cancel")
    h71_refused(h71_take(c, off, x), 409, "taking a place on a cancelled trip")
    h71_do(c, off, "restore")
    h71_from(c, off, x, None, "after the trip was cancelled and restored")
    h71_book(c, own, x)
    h71_out(c, own, x)
    h71_from(c, own, x, None, "after they had a place of their own and gave it up")

    t = h71_trip(c, places=2, deposit="20.00")
    for p in (a, b):
        h71_book(c, t, p)
    h71_done(c.call("POST", f"/trips/{t}/deposits", {"member_id": a.id, "held_by": b.id}, c.chair), "recording a deposit")
    h71_done(c.call("POST", f"/trips/{t}/costs", {"description": "Hut", "amount": "9.00", "paid_by": b.id}, c.chair), "recording a cost", 201)
    h71_offer(c, t, a, x)

    def carried(d):
        me = h71_fresh(x)
        h71_from(d, t, me, "Ann L.", "after export and import")
        h71_taken(d, t, me)
        need(d.going(t) == [x.id, b.id], "in a club started from an export the place was not taken over")
    h71_imported(c, export(c), carried)
    h71_imported(c, old_export(), lambda d: need(h71_field(d.view(2), "offered_by", "GET /trips/{id}") is None, "an older export has an offer"))

    c.set_now(START - hours(5))
    h71_taken(c, t, x)
    rows = ok(c.call("GET", f"/trips/{t}/settlement", None, c.chair), 200).get("shares") or []
    owes = {s.get("member_id"): s.get("owes_pence") for s in rows if s.get("owes_pence")}
    need(owes == {b.id: 450, x.id: 450}, f"after a place was given in the last hours 900 pence is owed as {owes}, not by those who go")
    need(not any(s.get("late_dropout") for s in rows), "the giver counts as a late drop-out")
    paid = h71_done(c.call("GET", f"/trips/{t}/deposits", None, c.chair), "GET deposits").get("deposits") or []
    got = {p.get("member_id"): (p.get("due_pence"), p.get("paid_pence")) for p in paid}
    need(got == {x.id: (2000, 0), b.id: (2000, 0), a.id: (0, 2000)}, f"the deposits (due, paid) are {got}: Ann's is not still hers alone")


@check(75, "r")
def t75r_what_the_giver_had_is_free(c):
    """Tickets 36, 39, 56, 31 and 06: whoever stops going, here by giving their place away, leaves everything they
    had on the trip, and whoever should hear of it does; none of it passes to the one who comes."""
    a, b, x = c.members("Ann Lee", "Bo King", "Xena Xu")
    t = h71_trip(c, kit=H71_KIT, duties=H71_DUTIES)
    for p in (a, b):
        h71_book(c, t, p)
    h71_lead(c, t, a)
    meal = h71_meal(c, t, "Chilli", cook=a)
    h71_ride(c, t, h71_car(c, t, a), b)
    h71_kit(c, t, a, "helmet", 1)
    h71_duty(c, t, a, "washing up")
    h71_offer(c, t, a, x)
    mark = c.mark()
    h71_taken(c, t, x)
    view = c.view(t)
    need(view.get("leader_id") is None and view.get("leader_name") is None, f"the trip still has a leader: {view.get('leader_name')!r}")
    need(h71_meal_row(c, t, meal).get("cook") is None, "the meal still has a cook")
    h71_nothing_taken(c, t, "after the giver's place was taken over")
    for who, kind in ((c.chair, "leader_gone"), (c.chair, "meal_cook_gone"), (b, "car_gone")):
        h71_wait_mail(c, mark, who, kind, f"no mail of kind {kind} went to {who}")


@check(75, "s", tags=("wording",), config={"dropout_alert_days": 7})
def t75s_the_alert_and_a_reminder_of_their_own(c):
    """Tickets 58 and 12: the contacts hear once that the giver has stopped going, and the new person, who comes
    after the reminder hour, is reminded at once although the giver was reminded before."""
    a, b, x = c.members("Ann Lee", "Bo King", "Xena Xu")
    t = h71_trip(c, places=2)
    for p in (a, b):
        h71_book(c, t, p)
    h71_offer(c, t, a, x)
    c.set_now(REMIND + hours(1))
    h71_wait_mail(c, (), a, "reminder", "the giver was not reminded two days before the trip")
    mark = c.mark()
    h71_taken(c, t, x)
    h71_wait_mail(c, mark, x, "reminder", "the one who took the place over after the reminder hour got no reminder")
    m = h71_wait_mail(c, mark, c.chair, "dropout_alert", "the trip's contact got no dropout_alert about the giver")
    need("Ann Lee" in m.get("subject", "") and "Going: 2 of 2" in h71_lines(m.get("body")), f"the alert is not about Ann, with 2 of 2 going: {h71_text(m)!r}")
    c.quiet(2)
    need(len(c.since(mark, kind="dropout_alert")) == 1, "more than one dropout_alert was sent")
    need(len(c.since(mark, x, "reminder")) == 1 and not c.since(mark, a, "reminder"), "somebody was reminded twice")
