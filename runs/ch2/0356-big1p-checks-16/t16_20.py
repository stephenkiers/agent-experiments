"""Checks for tickets 16 to 20."""
import json, re
from datetime import datetime

from lib import *  # noqa: F401,F403

BISHKEK, ROATAN = "Asia/Bishkek", "America/Tegucigalpa"


# ------------------------------------------------------------------------------ helpers
def tz_member(c, name, zone):
    """A member with a time zone (ticket 01: POST /members accepts `timezone`)."""
    c.people += 1
    p = Person(name, name.lower().replace(" ", ".") + "@members.example", f"07700 9{c.people:05d}")
    j = ok(c.call("POST", "/members", {"email": p.email, "name": p.name, "phone": p.phone,
                                       "organiser": False, "timezone": zone}, c.chair), 201)
    need("id" in j, "POST /members gave no id")
    p.id = j["id"]
    return p


def when(value):
    """A time as written in a reply, as an aware datetime, or None."""
    if not isinstance(value, str):
        return None
    try:
        t = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else None


def same_time(value, expected, what):
    t = when(value)
    need(t is not None, f"{what} is not a time: {value!r}")
    need(t == expected, f"{what} is {value}, expected {iso(expected)}")


def new_trip(c, starts=START, **body):
    b = {"title": "Winter walk", "starts_at": iso(starts), "places": 1}
    b.update(body)
    j = ok(c.call("POST", "/trips", b, c.chair), 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def listed(c, who, trip):
    j = ok(c.call("GET", "/trips", None, who), 200)
    rows = [x for x in j.get("trips") or [] if isinstance(x, dict) and x.get("id") == trip]
    need(rows, "GET /trips does not list the trip")
    return rows[0]


def entry(view, member, part="going"):
    rows = [e for e in view.get(part) or [] if e.get("member_id") == member.id]
    need(rows, f"{member} is not in `{part}`")
    return rows[0]


def write_config(c, cfg):
    (c.data / "config.json").write_text(json.dumps(cfg))


def restart_fresh(c, *people):
    c.restart()
    for p in (c.chair,) + people:
        p.session = None


def add_meal(c, trip, **extra):
    body = {"name": "Curry", "kind": "dinner",
            "ingredients": [{"item": "rice", "per_person": 100, "unit": "g"}]}
    body.update(extra)
    j = ok(c.call("POST", f"/trips/{trip}/meals", body, c.chair), 201)
    need("id" in j, "POST /meals gave no id")
    return j["id"]


def meal_row(c, trip, meal, who):
    j = ok(c.call("GET", f"/trips/{trip}/meals", None, who), 200)
    rows = [m for m in j.get("meals") or [] if isinstance(m, dict) and m.get("id") == meal]
    need(rows, "GET /meals does not list the meal")
    return rows[0]


def answer(c, trip, meal, who, eating, **extra):
    return c.call("POST", f"/trips/{trip}/meals/{meal}/attendance", dict(eating=eating, **extra), who)


# ------------------------------------------------------------------------------ 16 sign-ups close the day before
@check(16, "a", config={"signup_closes_day_before": True})
def t16a(c):
    """Club zone (London, UTC in January): open until midnight at the end of 19 January, refused
    after; dropping out still works."""
    t = new_trip(c, places=3)
    a, b = c.members("Anna Ash", "Bella Brook")
    c.set_now(at(2027, 1, 19, 23, 30))
    need(ok(c.signup(t, a)).get("status") == "going", "a sign-up on the day before was not taken")
    c.set_now(at(2027, 1, 20, 0, 30))
    refused(c.signup(t, b), 409)
    need(b.id not in c.going(t) + c.waiting(t), "the refused sign-up was booked anyway")
    ok(c.dropout(t, a))
    need(a.id not in c.going(t), "dropping out after sign-ups closed did not work")


@check(16, "b", config={"signup_closes_day_before": True})
def t16b(c):
    """R1 (ticket 01): the day before is each member's own date, so signup_closes_at and the
    refusal differ between Bishkek and Roatan."""
    starts = at(2027, 5, 2, 3)
    t = new_trip(c, starts=starts, places=4)
    k = tz_member(c, "Kim Bishkek", BISHKEK)
    r = tz_member(c, "Rosa Roatan", ROATAN)
    same_time(c.view(t, k).get("signup_closes_at"), at(2027, 5, 1, 18), "signup_closes_at for Bishkek")
    same_time(c.view(t, r).get("signup_closes_at"), at(2027, 5, 1, 6), "signup_closes_at for Roatan")
    same_time(listed(c, k, t).get("signup_closes_at"), at(2027, 5, 1, 18),
              "signup_closes_at on GET /trips for Bishkek")
    same_time(listed(c, r, t).get("signup_closes_at"), at(2027, 5, 1, 6),
              "signup_closes_at on GET /trips for Roatan")
    c.set_now(at(2027, 5, 1, 12))
    refused(c.signup(t, r), 409)
    ok(c.signup(t, k), 200)


@check(16, "c", config={})
def t16c(c):
    """signup_closes_at is null with neither setting; with both, whichever closes first applies."""
    t1 = new_trip(c, places=3)                                   # 20 Jan 10:00
    t2 = new_trip(c, starts=at(2027, 1, 25, 20), places=3)       # 25 Jan 20:00
    a, b, d = c.members("Anna Ash", "Bella Brook", "Dora Dale")
    v = c.view(t1, a)
    need("signup_closes_at" in v and v["signup_closes_at"] is None,
         "with neither setting on, signup_closes_at is not null")
    write_config(c, {"signup_closes_day_before": True, "signup_closes_hours": 12})
    restart_fresh(c, a, b, d)
    # t1: 12 hours before is 19 Jan 22:00, before the day-before end (20 Jan 00:00)
    same_time(c.view(t1, a).get("signup_closes_at"), at(2027, 1, 19, 22), "signup_closes_at (hours first)")
    # t2: the day-before end (25 Jan 00:00) is before 12 hours before (25 Jan 08:00)
    same_time(c.view(t2, a).get("signup_closes_at"), at(2027, 1, 25, 0), "signup_closes_at (day before first)")
    c.set_now(at(2027, 1, 19, 23))
    refused(c.signup(t1, a), 409)
    ok(c.signup(t2, b), 200)
    c.set_now(at(2027, 1, 25, 1))
    refused(c.signup(t2, d), 409)


# ------------------------------------------------------------------------------ 17 waiting limit
@check(17, "a")
def t17a(c):
    """reserve_limit is taken, shown and checked."""
    a, = c.members("Anna Ash")
    t = new_trip(c, reserve_limit=2)
    plain = new_trip(c)
    need(c.view(t).get("reserve_limit") == 2, "GET /trips/{id} does not show reserve_limit")
    need(listed(c, a, t).get("reserve_limit") == 2, "GET /trips does not show reserve_limit")
    v = c.view(plain)
    need("reserve_limit" in v and v["reserve_limit"] is None, "a trip without a limit does not show null")
    ok(c.call("PATCH", f"/trips/{plain}", {"reserve_limit": 0}, c.chair))
    need(c.view(plain).get("reserve_limit") == 0, "PATCH did not set reserve_limit to 0")
    ok(c.call("PATCH", f"/trips/{t}", {"reserve_limit": None}, c.chair))
    need(c.view(t).get("reserve_limit") is None, "PATCH with null did not clear reserve_limit")
    for bad in (-1, 2.5, "two"):
        refused(c.call("PATCH", f"/trips/{plain}", {"reserve_limit": bad}, c.chair), 400)
        refused(c.call("POST", "/trips", {"title": "X", "starts_at": iso(START), "places": 1,
                                          "reserve_limit": bad}, c.chair), 400)
    need(c.view(plain).get("reserve_limit") == 0, "a refused value changed reserve_limit")


@check(17, "b")
def t17b(c):
    """A full waiting list refuses a sign-up that would wait; 0 means no waiting list; lowering
    the limit keeps those already waiting."""
    a, b, d, e = c.members("Anna Ash", "Bella Brook", "Dora Dale", "Evan East")
    t = new_trip(c, reserve_limit=1)
    c.fill(t, a, b)
    refused(c.signup(t, d), 409)
    need(c.waiting(t) == [b.id], "the waiting list is not just the one allowed")
    t0 = new_trip(c, reserve_limit=0)
    c.fill(t0, a)
    refused(c.signup(t0, b), 409)
    need(c.waiting(t0) == [], "a limit of 0 still has a waiting list")
    t3 = new_trip(c)
    c.fill(t3, a, b, d)
    ok(c.call("PATCH", f"/trips/{t3}", {"reserve_limit": 1}, c.chair))
    need(c.waiting(t3) == [b.id, d.id], "people already waiting did not stay when the limit was lowered")
    refused(c.signup(t3, e), 409)


@check(17, "c", tags=("export",))
def t17c(c):
    """A copy has the same limit; the export carries it."""
    t = new_trip(c, reserve_limit=3, title="Ridge walk")
    j = ok(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, c.chair), 201)
    need(c.view(j.get("id")).get("reserve_limit") == 3, "the copy does not have the same reserve_limit")
    d = reloaded(c, export(c))
    try:
        need(d.view(t).get("reserve_limit") == 3, "reserve_limit was lost through the export")
    finally:
        d.close()


# ------------------------------------------------------------------------------ 18 guests' diets
GUEST = "Zebedee Quillfeather"


@check(18, "a")
def t18a(c):
    """guest_diet / guest_allergies are taken, shown to organisers, changed by signing up again,
    and bad values refused."""
    t = new_trip(c, places=4)
    a, b = c.members("Anna Ash", "Bella Brook")
    ok(c.signup(t, a, guest_name=GUEST, guest_diet="vegan", guest_allergies=["peanut"]))
    ok(c.signup(t, b))
    v = c.view(t)
    ea, eb = entry(v, a), entry(v, b)
    need(ea.get("guest_diet") == "vegan", "the guest's diet is not shown on `going`")
    need(ea.get("guest_allergies") == ["peanut"], "the guest's allergies are not shown on `going`")
    need(eb.get("guest_diet") == "none" and eb.get("guest_allergies") == [],
         "a booking without a guest does not show none and []")
    ok(c.signup(t, a, guest_name=GUEST, guest_diet="vegetarian", guest_allergies=[]))
    ea = entry(c.view(t), a)
    need(ea.get("guest_diet") == "vegetarian" and ea.get("guest_allergies") == [],
         "signing up again did not change the guest's diet")
    d, = c.members("Dora Dale")
    refused(c.signup(t, d, guest_name="Other Guest", guest_diet="carnivore"), 400)
    refused(c.signup(t, d, guest_name="Other Guest", guest_allergies="peanut"), 400)
    need(d.id not in c.going(t) + c.waiting(t), "a refused sign-up was booked")


@check(18, "b", tags=("wording",))
def t18b(c):
    """R4 (ticket 07): the meal_cook mail counts the guest under their own diet and allergies,
    with numbers only, never who."""
    t = new_trip(c, places=4)
    a, b = c.members("Anna Ash", "Bella Brook")
    for p in (a, b):
        ok(c.call("PUT", "/diet", {"diet": "none"}, p))
    ok(c.signup(t, a, guest_name=GUEST, guest_diet="vegan", guest_allergies=["peanut"]))
    ok(c.signup(t, b))
    m = add_meal(c, t)
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/meals/{m}/volunteer", {"role": "cook"}, b))
    need(c.wait(lambda: c.since(mark, b, "meal_cook")), "no meal_cook mail to the cook")
    body = str(c.since(mark, b, "meal_cook")[-1].get("body", ""))
    need(re.search(r"\bvegan\s*:\s*1\b", body), "the guest is not counted as vegan in the cook's mail")
    need(re.search(r"\bnone\s*:\s*2\b", body), "the cook's mail does not count the two members as none")
    need(re.search(r"Allergies\s*:[^\n]*\bpeanut\b", body), "the guest's allergy is not in the cook's mail")
    need(GUEST.split()[0] not in body and GUEST.split()[1] not in body,
         "the cook's mail says who the guest is")
    need(a.email not in body and a.phone not in body, "the cook's mail holds another member's contact details")


@check(18, "c", tags=("export",))
def t18c(c):
    """The export carries guests' diets; an old export loads with guests eating as none."""
    t = new_trip(c, places=4)
    a, = c.members("Anna Ash")
    ok(c.signup(t, a, guest_name=GUEST, guest_diet="vegan", guest_allergies=["peanut"]))
    d = reloaded(c, export(c))
    try:
        e = entry(d.view(t), a)
        need(e.get("guest_diet") == "vegan" and e.get("guest_allergies") == ["peanut"],
             "the guest's diet was lost through the export")
    finally:
        d.close()
    old = reloaded(c, old_export())
    try:
        v = old.view(1)
        rows = (v.get("going") or []) + (v.get("waiting") or [])
        need(rows, "the bookings in the old export did not come back")
        for e in rows:
            need(e.get("guest_diet") == "none" and e.get("guest_allergies") == [],
                 "an old export's booking does not show none and []")
    finally:
        old.close()


# ------------------------------------------------------------------------------ 19 meal answers close
@check(19, "a", config={"meal_answers_close_day_before": True})
def t19a(c):
    """Club zone: an answer for a dated meal is taken until the end of the day before; undated
    meals are not affected."""
    t = new_trip(c, places=3)
    a, = c.members("Anna Ash")
    c.fill(t, a)
    dated = add_meal(c, t, date="2027-01-20")
    undated = add_meal(c, t, name="Soup")
    c.set_now(at(2027, 1, 19, 23, 30))
    ok(answer(c, t, dated, a, False))
    c.set_now(at(2027, 1, 20, 0, 30))
    refused(answer(c, t, dated, a, True), 409)
    ok(answer(c, t, undated, a, False))
    need(meal_row(c, t, undated, a).get("answer_by", "missing") is None,
         "a meal without a date does not show answer_by null")


@check(19, "b", config={"meal_answers_close_day_before": True})
def t19b(c):
    """R1 (ticket 01): the day before is each member's own date."""
    t = new_trip(c, starts=at(2027, 5, 3, 12), places=4)
    k = tz_member(c, "Kim Bishkek", BISHKEK)
    r = tz_member(c, "Rosa Roatan", ROATAN)
    c.fill(t, k, r)
    m = add_meal(c, t, date="2027-05-03")
    same_time(meal_row(c, t, m, k).get("answer_by"), at(2027, 5, 2, 18), "answer_by for Bishkek")
    same_time(meal_row(c, t, m, r).get("answer_by"), at(2027, 5, 3, 6), "answer_by for Roatan")
    c.set_now(at(2027, 5, 3, 0))
    refused(answer(c, t, m, k, False), 409)
    ok(answer(c, t, m, r, False), 200)


@check(19, "c", config={"meal_answers_close_day_before": True})
def t19c(c):
    """After the close an organiser may still change a member's answer; a member naming someone
    else is refused with 403."""
    t = new_trip(c, places=3)
    a, b = c.members("Anna Ash", "Bella Brook")
    c.fill(t, a, b)
    m = add_meal(c, t, date="2027-01-20")
    refused(answer(c, t, m, b, False, member_id=a.id), 403)
    c.set_now(at(2027, 1, 20, 0, 30))
    refused(answer(c, t, m, a, False), 409)
    before = meal_row(c, t, m, c.chair).get("headcount")
    ok(answer(c, t, m, c.chair, False, member_id=a.id))
    after = meal_row(c, t, m, c.chair).get("headcount")
    need(isinstance(before, int) and after == before - 1,
         f"the organiser's answer for a member did not count (headcount {before} then {after})")


# ------------------------------------------------------------------------------ 20 restore a cancelled trip
def cancel(c, t):
    ok(c.call("POST", f"/trips/{t}/cancel", {}, c.chair))


@check(20, "a")
def t20a(c):
    """Restoring brings back the bookings in the same order; organisers only; 404 for no trip."""
    t = new_trip(c)
    a, b, d = c.members("Anna Ash", "Bella Brook", "Dora Dale")
    c.fill(t, a, b, d)
    cancel(c, t)
    refused(c.call("POST", f"/trips/{t}/restore", {}, a), 403)
    ok(c.call("POST", f"/trips/{t}/restore", {}, c.chair), 200)
    v = c.view(t)
    need(v.get("cancelled") is False, "the restored trip is still cancelled")
    need(c.going(t) == [a.id], "the person going is not going again")
    need(c.waiting(t) == [b.id, d.id], "the waiting list did not come back in the same order")
    need(c.call("POST", "/trips/9999/restore", {}, c.chair)[0] == 404, "restoring no trip did not answer 404")


@check(20, "b")
def t20b(c):
    """One `reopened` mail to each person booked (R4: no one else's contact details); restoring
    a trip that is not cancelled sends nothing."""
    t = new_trip(c)
    a, b = c.members("Anna Ash", "Bella Brook")
    c.fill(t, a, b)
    cancel(c, t)
    c.quiet(1)
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/restore", {}, c.chair), 200)
    need(c.wait(lambda: c.since(mark, a, "reopened") and c.since(mark, b, "reopened")),
         "not everyone booked got a `reopened` mail")
    c.quiet(1)
    need(len(c.since(mark, a, "reopened")) == 1 and len(c.since(mark, b, "reopened")) == 1,
         "someone got more than one `reopened` mail")
    body = str(c.since(mark, b, "reopened")[0].get("body", ""))
    need(a.email not in body and a.phone not in body, "the mail holds another member's contact details")
    mark2 = c.mark()
    ok(c.call("POST", f"/trips/{t}/restore", {}, c.chair), 200)
    c.quiet()
    need(not c.since(mark2, trip=True), "restoring a trip that is not cancelled sent mail")
    need(c.going(t) == [a.id] and c.waiting(t) == [b.id], "restoring again changed the bookings")


@check(20, "c")
def t20c(c):
    """A cancelled trip whose start has passed cannot be restored."""
    soon = new_trip(c)
    later = new_trip(c, starts=START + days(10))
    cancel(c, soon)
    cancel(c, later)
    c.set_now(START + hours(1))
    ok(c.call("POST", f"/trips/{later}/restore", {}, c.chair), 200)
    need(c.view(later).get("cancelled") is False, "a trip yet to start was not restored")
    refused(c.call("POST", f"/trips/{soon}/restore", {}, c.chair), 409)
    need(c.view(soon).get("cancelled") is True, "a trip that has started was restored")
