"""Checks for tickets 76 to 80: a club fund, the leader on top of the places, what is missing, refusals in the
log, and deleting a trip. Long-range tickets here: 76, 77, 79 and 80, each with r and s; 78 is an ordinary one."""
import json
import tempfile
from datetime import datetime
from pathlib import Path

from lib import *  # noqa: F401,F403

H76_BISHKEK, H76_ROATAN = "Asia/Bishkek", "America/Tegucigalpa"
H76_ANY = object()


# ----------------------------------------------------------------------------------- helpers
def h76_yes(reply, what, status=200):
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    return j if isinstance(j, dict) else {}


def h76_no(reply, status, what):
    """A refusal with this status, and a plain message unless it is a 404."""
    s, j = reply
    need(s == status, f"{what}: expected {status}, got {s} {str(j)[:160]}")
    if status != 404:
        need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(),
             f"{what}: the refusal has no message")
    return j if isinstance(j, dict) else {}


def h76_trip(c, title="Ridge walk", starts=START, places=6, **details):
    return h76_yes(c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **details),
                          c.chair), f"POST /trips with {sorted(details)}", 201)["id"]


def h76_patch(c, trip, **body):
    h76_yes(c.call("PATCH", f"/trips/{trip}", body, c.chair), f"PATCH /trips/{{id}} with {body}")


def h76_post(c, trip, what, body, who):
    return c.call("POST", f"/trips/{trip}/{what}", body, who)


def h76_book(c, trip, who, status="going", **body):
    j = h76_yes(c.signup(trip, who, **body), f"signing up {who}")
    need(j.get("status") == status, f"{who} signed up and is {j.get('status')!r}, not {status!r}")


def h76_out(c, trip, who):
    h76_yes(c.dropout(trip, who), f"{who} dropping out")


def h76_lead(c, trip, who):
    h76_yes(c.call("PUT", f"/trips/{trip}/leader", {"member_id": who.id if who else None}, c.chair),
            f"naming {who or 'nobody'} as the leader")


def h76_cancel(c, trip, **body):
    h76_yes(h76_post(c, trip, "cancel", body, c.chair), "cancelling a trip")


def h76_zoned(c, name, zone):
    p = c.member(name)
    h76_yes(c.call("PATCH", "/me", {"timezone": zone}, p), "setting a time zone")
    return p


def h76_no_phone(c, name):
    p = Person(name, name.lower().replace(" ", ".") + "@members.example", "")
    p.id = h76_yes(c.call("POST", "/members", {"email": p.email, "name": name, "phone": "", "organiser": False}, c.chair),
                   "adding a member without a phone number", 201)["id"]
    return p


def h76_ring(c, *people):
    for p in people:
        h76_yes(c.call("PUT", "/me/emergency", {"name": "Pat Quill", "phone": "01999 123456"}, p), "setting an emergency contact")


def h76_meal(c, trip, name="Curry"):
    return h76_yes(h76_post(c, trip, "meals", {"name": name, "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}]}, c.chair), "adding a meal", 201)["id"]


def h76_car(c, trip, who, starts=START, seats=3):
    return h76_post(c, trip, "cars", {"seats": seats, "from": "Station", "leaves_at": iso(starts - hours(1))}, who)


def h76_same(p):
    """The same person, not logged in yet, for a club started from an export."""
    return Person(p.name, p.email, p.phone, p.id)


def h76_import(c, doc, fn, config=None):
    """fn(club) on a new server started on an empty folder with doc as IMPORT_FILE."""
    path = Path(tempfile.mkdtemp(prefix="club-import-")) / "import.json"
    path.write_text(json.dumps(doc))
    d = Club(c.build, env=dict(c.env, IMPORT_FILE=str(path)), config=config, now=c.now)
    try:
        d.up()
        return fn(d)
    finally:
        d.close()


def h76_bad_setting(c, key, *values):
    """Each value stops the server with one plain line. The server is down afterwards."""
    for value in values:
        c.kill()
        (c.data / "config.json").write_text(json.dumps({key: value}))
        need(not c.start(wait=8), f"the server started with {key} {value!r}")
        out = [x for x in c.output().splitlines() if x.strip()]
        need(len(out) == 1 and "Traceback" not in out[0], f"{key} {value!r} did not stop the server with one plain line")


def h76_when(value):
    try:
        return datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def h76_lines(m):
    return [x.strip() for x in str(m.get("body", "")).splitlines() if x.strip()]


def h76_count(c, mark, kind, want, what):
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
    c.quiet(2)
    need(got() == want, f"{what}: mails of kind {kind} are {got()}, not {want}")


# costs
def h76_cost(c, trip, amount, who, description="Hut", **more):
    return h76_yes(h76_post(c, trip, "costs", dict({"description": description, "amount": amount, "paid_by": who.id}, **more),
                            c.chair), f"recording a cost of {amount}", 201)["id"]


def h76_costs(c, trip):
    j = h76_yes(c.call("GET", f"/trips/{trip}/costs", None, c.chair), "GET /trips/{id}/costs")
    return {x.get("id"): x for x in j.get("costs") or []}


def h76_shares(c, trip):
    """{member: (owes, paid)} for whoever owes or has paid something."""
    j = h76_yes(c.call("GET", f"/trips/{trip}/settlement", None, c.chair), "GET /trips/{id}/settlement")
    got = {s.get("member_id"): (s.get("owes_pence"), s.get("paid_pence")) for s in j.get("shares") or []}
    return {k: v for k, v in got.items() if v != (0, 0)}


def h76_year(c, trip):
    """The accounts of 2027, and this trip in them."""
    j = h76_yes(c.call("GET", "/accounts?year=2027", None, c.chair), "GET /accounts")
    rows = [t for t in j.get("trips") or [] if t.get("id") == trip]
    need(len(rows) == 1, "GET /accounts does not have the trip once")
    return j, rows[0]


# the log
def h76_log(c, query=""):
    j = h76_yes(c.call("GET", "/log" + query, None, c.chair), f"GET /log{query}")
    rows = next((v for v in j.values() if isinstance(v, list)), None)
    need(rows is not None, "GET /log has no list of entries")
    return [e for e in rows if isinstance(e, dict)]


def h76_new(c, act):
    """The entries GET /log gains by act()."""
    left = [json.dumps(e, sort_keys=True) for e in h76_log(c)]
    act()
    new = []
    for e in h76_log(c):
        k = json.dumps(e, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            new.append(e)
    return new


def h76_silent(c, what, act):
    new = h76_new(c, act)
    need(not new, f"{what} added {len(new)} entries to GET /log, not none")


def h76_low(value):
    return value.strip().lower() if isinstance(value, str) else value


def h76_entry(c, what, act, by, member, trip, own):
    """act() adds exactly one entry with these values; the entry."""
    new = h76_new(c, act)
    need(len(new) == 1, f"{what} added {len(new)} entries to GET /log, not one")
    e = new[0]
    need(h76_low(e.get("by")) == by.email.lower(), f"{what}: `by` is {e.get('by')!r}, not {by.email}")
    if member is not H76_ANY:
        want = member.email.lower() if member else None
        need("member" in e and h76_low(e["member"]) == want, f"{what}: `member` is {e.get('member')!r}, not {want!r}")
        need(e.get("own") is own, f"{what}: `own` is {e.get('own', 'missing')!r}, not {own}")
    if trip is not H76_ANY:
        need("trip_id" in e and e["trip_id"] == trip, f"{what}: `trip_id` is {e.get('trip_id')!r}, not {trip!r}")
    need(h76_when(e.get("at")) == c.now, f"{what}: `at` is {e.get('at')!r}, not {iso(c.now)}")
    return e


def h76_logged_no(c, what, act, by, member, trip, own):
    """act() is refused with 409 and adds the entry it would have added, with the message as `refused`."""
    said = {}

    def do():
        said.update(h76_no(act(), 409, what))
    e = h76_entry(c, what + " (refused with 409)", do, by, member, trip, own)
    need(e.get("refused") == said["message"],
         f"{what}: `refused` is {e.get('refused', 'missing')!r}, not the message {said['message']!r}")
    return e


# ------------------------------------------------------------------------------ 76 the club fund
def h76_fund(c, trip, who, by=None, **body):
    return h76_post(c, trip, "fund", dict({"held_by": who.id}, **body), by or c.chair)


def h76_made(c, trip, who, want, what, cost=None, **body):
    """The fund is worked out as want pence; its cost_id."""
    j = h76_yes(h76_fund(c, trip, who, **body), f"POST /trips/{{id}}/fund {what}")
    need(j.get("amount_pence") == want, f"the fund {what} is {j.get('amount_pence')!r} pence, not {want}")
    need(isinstance(j.get("cost_id"), int), f"the fund {what} has no cost_id")
    need(cost is None or j["cost_id"] == cost, f"the fund {what} has cost_id {j['cost_id']}, not {cost} as before")
    row = h76_costs(c, trip).get(j["cost_id"]) or {}
    need(row.get("amount_pence") == want, f"the cost of the fund {what} is {row.get('amount_pence')!r} pence, not {want}")
    return j["cost_id"]


@check(76, "a")
def t76a_worked_out_and_worked_out_again(c):
    ann, bo, tess = c.members("Ann Lee", "Bo King", "Tess Till")
    t = h76_trip(c)
    c.fill(t, ann, bo)
    h76_cost(c, t, "100.00", ann, category="beds")
    food = h76_cost(c, t, "40.00", bo, "Food", category="food")
    # the one who holds it is a member and need not be on the trip
    fund = h76_made(c, t, tess, 700, "at 5 percent of 14000", percent=5)
    row = h76_costs(c, t)[fund]
    got = tuple(row.get(k) for k in ("description", "category", "paid_by"))
    need(got == ("Club fund", "other", tess.id), f"the fund is recorded as {got}")
    # shared like any cost: 14700 for two
    need(h76_shares(c, t) == {ann.id: (7350, 10000), bo.id: (7350, 4000), tess.id: (0, 700)},
         f"with the fund the settlement has {h76_shares(c, t)} (owes, paid)")

    # in between nothing changes it
    def still(when):
        need(h76_costs(c, t)[fund].get("amount_pence") == 700, f"the fund changed by itself when a cost was {when}")
    h76_cost(c, t, "20.00", ann, "Maps")                                    # no category
    still("added")
    h76_yes(c.call("PATCH", f"/trips/{t}/costs/{food}", {"amount": "60.00"}, c.chair), "changing a cost")
    still("changed")
    # now 10000 beds, 6000 food and 2000 without a category; the fund's own 700 never count
    h76_made(c, t, bo, 1800, "worked out again at 10 percent", cost=fund, percent=10)
    need(h76_costs(c, t)[fund].get("paid_by") == bo.id, "worked out again, the fund is not held by the new holder")
    h76_made(c, t, bo, 800, "without beds", cost=fund, percent=10, leave_out=["beds"])
    h76_made(c, t, bo, 200, "without any category", cost=fund, percent=10, leave_out=["travel", "food", "beds", "other"])
    h76_made(c, t, bo, 1800, "with everything again", cost=fund, percent=10)
    h76_yes(c.call("DELETE", f"/trips/{t}/costs/{food}", None, c.chair), "deleting a cost")
    need(h76_costs(c, t)[fund].get("amount_pence") == 1800, "the fund changed by itself when a cost was deleted")
    need(len([x for x in h76_costs(c, t).values() if x.get("description") == "Club fund"]) == 1, "there is more than one fund")

    h76_yes(c.call("DELETE", f"/trips/{t}/costs/{fund}", None, c.chair), "deleting the fund")
    c.set_now(START + days(3))                                             # after the trip too
    h76_made(c, t, tess, 1200, "after it was deleted", percent=10)


@check(76, "b", config={"fund_percent": 2.5})
def t76b_percent_and_refusals(c):
    """The rule of ticket 05 for the percent: an exact half penny is rounded down. The setting. What is refused."""
    ann = c.member("Ann Lee")

    def spent(amount):
        t = h76_trip(c)
        c.fill(t, ann)
        if amount:
            h76_cost(c, t, amount, ann)
        return t
    for amount, percent, want in (("10.10", 5, 50), ("10.20", 2.5, 25), ("10.30", 5, 51), ("10.11", 5, 51), ("9.00", 100, 900)):
        h76_made(c, spent(amount), ann, want, f"at {percent} percent of {amount}", percent=percent)
    h76_made(c, spent("10.20"), ann, 25, "at the club's 2.5 percent of 10.20")
    h76_made(c, spent("0.11"), ann, 1, "at 5 percent of 0.11", percent=5)

    t = spent("40.00")
    for bad in (0, -5, 100.1, 2.55, "lots"):
        h76_no(h76_fund(c, t, ann, percent=bad), 400, f"a percent of {bad!r}")
    for bad in (["petrol"], "beds", 5):
        h76_no(h76_fund(c, t, ann, percent=5, leave_out=bad), 400, f"leave_out {bad!r}")
    h76_no(h76_post(c, t, "fund", {"percent": 5}, c.chair), 400, "a fund without held_by")
    h76_no(h76_post(c, t, "fund", {"percent": 5, "held_by": 99999}, c.chair), 400, "a fund held by nobody in the club")
    h76_no(h76_fund(c, t, ann, by=ann, percent=5), 403, "a member recording the fund")
    h76_no(h76_fund(c, 99999, ann, percent=5), 404, "the fund of a trip that does not exist")
    need(len(h76_costs(c, t)) == 1, "a refused fund was recorded")
    for amount in (None, "0.10"):                                          # 5 percent of 10 is half a penny
        small = spent(amount)
        h76_no(h76_fund(c, small, ann, percent=5), 409, f"5 percent of {amount or 'no costs'}")
        need(len(h76_costs(c, small)) == (1 if amount else 0), "a fund of less than a penny was recorded")

    h76_bad_setting(c, "fund_percent", 0, 101, 2.55, "5")
    c.kill()
    (c.data / "config.json").write_text(json.dumps({"fund_percent": None}))
    c.up()
    t = spent("40.00")
    h76_no(h76_fund(c, t, ann), 400, "a fund without a percent when the club has none")
    h76_made(c, t, ann, 200, "at 5 percent when the club has none", percent=5)

    t = spent("40.00")
    c.set_now(START + days(1))                 # accounts are settled after the trip
    h76_yes(h76_post(c, t, "settle", {}, c.chair), "settling")
    h76_no(h76_fund(c, t, ann, percent=5), 409, "a fund on settled accounts")
    need(len(h76_costs(c, t)) == 1, "a fund was recorded on settled accounts")


@check(76, "c", tags=("export",))
def t76c_where_it_shows(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    t, plain = h76_trip(c), h76_trip(c, "Stroll", START + days(1))
    for trip in (t, plain):
        c.fill(trip, ann, bo)
    hut = h76_cost(c, t, "100.00", ann)
    h76_cost(c, plain, "10.00", ann)
    # a call of its own, by an organiser for the club: one entry (rule of ticket 31)
    made = {}
    h76_entry(c, "recording the fund", lambda: made.update(id=h76_made(c, t, bo, 750, "at 7.5 percent", percent=7.5)),
              c.chair, H76_ANY, t, False)
    fund = made["id"]

    def shows(club, percent, pence, when):
        rows = h76_costs(club, t)
        need(all("fund_percent" in x for x in rows.values()), "a cost in GET /trips/{id}/costs has no fund_percent")
        need(rows[hut]["fund_percent"] is None, "an ordinary cost has a fund_percent")
        need(rows[fund]["fund_percent"] == percent, f"{when} the fund has fund_percent {rows[fund]['fund_percent']!r}, not {percent}")
        year, trip = h76_year(club, t)
        got = (year.get("fund_pence"), trip.get("fund_pence"), h76_year(club, plain)[1].get("fund_pence"))
        need(got == (pence, pence, 0), f"{when} GET /accounts, the trip and one without a fund have fund_pence {got}, "
             f"not {(pence, pence, 0)}")
    shows(c, 7.5, 750, "once recorded")

    def again(d):
        shows(d, 7.5, 750, "after export and import")
        h76_made(d, t, h76_same(ann), 500, "at 5 percent after export and import", cost=fund, percent=5)
    h76_import(c, export(c), again)

    # an amount typed by hand makes an ordinary cost of it, which the next fund counts: 5 percent of 10800
    h76_yes(c.call("PATCH", f"/trips/{t}/costs/{fund}", {"amount": "8.00"}, c.chair), "changing the fund's amount by hand")
    shows(c, None, 0, "changed by hand")
    new = h76_made(c, t, bo, 540, "after the old one was changed by hand", percent=5)
    need(new != fund, "the fund took over a cost that had become an ordinary one")
    need(h76_costs(c, t)[fund].get("amount_pence") == 800, "the cost changed by hand was changed again")

    def old(d):
        for trip in (1, 2):
            need(all(x.get("fund_percent", 0) is None for x in h76_costs(d, trip).values()), "a cost from an older export is a fund")
        need(h76_yes(d.call("GET", "/accounts?year=2027", None, d.chair), "GET /accounts").get("fund_pence") == 0,
             "an older export has something in the fund")
    h76_import(c, old_export(), old)


# Passes on service/ as it is today: it is about tickets 05 and 21 only, which this ticket could break.
@check(76, "r")
def t76r_a_split_is_rounded_as_before(c):
    """Ticket 21 with the rule of ticket 05: 500.5 each is 500, and the penny left over goes to the first named."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h76_trip(c)
    c.fill(t, ann, bo)
    h76_cost(c, t, "10.01", ann, split=[{"member_id": bo.id, "percent": 50}, {"member_id": ann.id, "percent": 50}])
    got = {k: v[0] for k, v in h76_shares(c, t).items()}
    need(got == {bo.id: 501, ann.id: 500}, f"1001 pence split 50 and 50, Bo named first: {got}, not 501 for Bo and 500")


@check(76, "s", config={"mileage_rate": 0.45})
def t76s_other_sums_are_rounded_as_before(c):
    """The rule of ticket 05 in tickets 05 and 40: an exact half penny is rounded down."""
    ann = c.member("Ann Lee")
    t = h76_trip(c)
    c.fill(t, ann)
    boat = h76_yes(h76_post(c, t, "costs", {"description": "Boat", "foreign_amount": "25.00", "currency": "HNL", "rate": "0.0302",
                                            "paid_by": ann.id}, c.chair), "a cost in lempira", 201)["id"]
    car = h76_yes(h76_car(c, t, ann), "offering a lift", 201)["id"]
    fuel = h76_yes(h76_post(c, t, f"cars/{car}/fuel", {"miles": 12.5}, ann), "entering the miles")["cost_id"]
    got = [h76_costs(c, t)[x].get("amount_pence") for x in (boat, fuel)]
    need(got == [75, 562], f"25 HNL at 0.0302 and 12.5 miles at 0.45 are {got} pence, not 75 and 562")


# ---------------------------------------------------------------------------- 77 the leader on top
def h76_extra(c, title="Ridge walk", starts=START, places=2, **details):
    """A trip whose leader takes no place."""
    t = h76_trip(c, title, starts, places, leader_extra=True, **details)
    need(c.view(t).get("leader_extra") is True, f"a trip made with leader_extra true shows {c.view(t).get('leader_extra', 'none')!r}")
    return t


def h76_places(c, trip, taken, free, people, when, who=None):
    rows = h76_yes(c.call("GET", "/trips", None, who or c.chair), "GET /trips").get("trips") or []
    for where, v in (("GET /trips/{id}", c.view(trip, who)), ("GET /trips", next((r for r in rows if r.get("id") == trip), {}))):
        got = tuple(v.get(k) for k in ("places_taken", "places_free", "people_going"))
        need(got == (taken, free, people),
             f"{when} {where} has places_taken, places_free and people_going {got}, not {(taken, free, people)}")


def h76_lists(c, trip, going, waiting, when):
    got = (c.going(trip), c.waiting(trip))
    need(got == ([p.id for p in going], [p.id for p in waiting]), f"{when} going and waiting are {got}, "
         f"not {going} and {waiting} ({[p.id for p in going]}, {[p.id for p in waiting]})")


@check(77, "a")
def t77a_a_place_comes_free(c):
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor")
    t = h76_trip(c, places=2)
    need(c.view(t, ann).get("leader_extra", 0) is False, "a trip on which nothing was set does not have leader_extra false")
    c.fill(t, ann, bo)
    h76_book(c, t, cy, "waiting")
    h76_lead(c, t, ann)
    h76_places(c, t, 2, 0, 2, "with leader_extra false")
    for bad in ("yes", 1, None):
        h76_no(c.call("PATCH", f"/trips/{t}", {"leader_extra": bad, "title": "Changed"}, c.chair), 400, f"leader_extra {bad!r}")
        h76_no(c.call("POST", "/trips", {"title": "Bad", "starts_at": iso(START), "places": 1, "leader_extra": bad}, c.chair),
               400, f"POST /trips with leader_extra {bad!r}")
    need(c.view(t).get("title") == "Ridge walk", "a refused PATCH changed the trip")
    c.quiet(1)
    mark = c.mark()
    h76_patch(c, t, leader_extra=True)
    h76_lists(c, t, [ann, bo, cy], [], "after leader_extra was set to true")
    h76_places(c, t, 2, 0, 3, "after leader_extra was set to true", dee)
    need(c.wait(lambda: c.since(mark, cy, trip=True)), "the one who moved up was not told")
    c.quiet(1.5)
    others = [m.get("to") for m in c.since(mark, trip=True) if h76_low(m.get("to")) != cy.email]
    need(not others, f"setting leader_extra sent mail to {others}")

    # set first, the leader named later; the leader's guest does take a place
    g = h76_extra(c, "Hut weekend", START + days(5), 3)
    h76_book(c, g, ann, guest_name="Tom Gale")
    c.fill(g, bo)
    h76_places(c, g, 3, 0, 3, "without a leader")
    h76_lead(c, g, ann)
    h76_places(c, g, 2, 1, 3, "with a leader who brings a guest")
    h76_patch(c, g, places_kept=1)
    h76_places(c, g, 2, 0, 3, "with one place kept back")
    h76_patch(c, g, places_kept=0)
    h76_book(c, g, cy)
    h76_book(c, g, dee, "waiting")
    h76_places(c, g, 3, 0, 4, "with every place taken")


@check(77, "b")
def t77b_leaders_come_and_go(c):
    ann, bo, cy, dee, eve, fay = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor", "Eve North", "Fay Orme")
    t = h76_extra(c)
    c.fill(t, ann)
    h76_lead(c, t, ann)
    c.fill(t, bo, cy)
    h76_book(c, t, dee, "waiting")
    h76_book(c, t, eve, "waiting")
    h76_places(c, t, 2, 0, 3, "with a leader and two others")

    h76_lead(c, t, bo)                         # one after the other: nobody moves up in between
    h76_lists(c, t, [ann, bo, cy], [dee, eve], "after one leader followed another")
    h76_places(c, t, 2, 0, 3, "after one leader followed another")
    h76_no(c.call("PUT", f"/trips/{t}/leader", {"member_id": dee.id}, c.chair), 409, "naming somebody who is waiting as the leader")
    need(c.view(t).get("leader_id") == bo.id, "a refused leader was named")

    h76_lead(c, t, None)                       # more are taken than there are, and nobody loses a place
    h76_lists(c, t, [ann, bo, cy], [dee, eve], "after the leader stopped leading")
    h76_places(c, t, 3, 0, 3, "after the leader stopped leading")
    h76_out(c, t, cy)
    h76_lists(c, t, [ann, bo], [dee, eve], "after one dropped out of a trip with one too many")
    h76_places(c, t, 2, 0, 2, "after one dropped out of a trip with one too many")
    h76_out(c, t, bo)
    h76_lists(c, t, [ann, dee], [eve], "after a second dropped out")

    h76_lead(c, t, ann)                        # the trip has been leader_extra all along
    h76_lists(c, t, [ann, dee, eve], [], "after somebody going was named as the leader")
    h76_book(c, t, fay, "waiting")
    h76_patch(c, t, leader_extra=False)
    h76_lists(c, t, [ann, dee, eve], [fay], "after leader_extra was set back to false")
    h76_places(c, t, 3, 0, 3, "after leader_extra was set back to false")
    h76_patch(c, t, leader_extra=True)
    h76_places(c, t, 2, 0, 3, "after leader_extra was set to true again")
    h76_out(c, t, ann)                         # the leader had no place to give up
    h76_lists(c, t, [dee, eve], [fay], "after the leader dropped out")
    h76_places(c, t, 2, 0, 2, "after the leader dropped out")


def h76_copy(c, trip, starts):
    """A copy with everything that can come along: from ticket 83 on that has to be asked for with
    the word "arrangements", which is refused with 400 before."""
    body = {"starts_at": iso(starts)}
    s, j = h76_post(c, trip, "copy", dict(body, **{"with": ["arrangements"]}), c.chair)
    if s == 400:
        s, j = h76_post(c, trip, "copy", body, c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j, f"copying a trip answered {s}")
    return j["id"]


@check(77, "c", tags=("export",))
def t77c_people_places_offers_copy_export(c):
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor")
    t = h76_extra(c, starts=START)
    c.fill(t, ann)
    h76_lead(c, t, ann)
    c.fill(t, bo, cy)
    h76_meal(c, t)
    meals = h76_yes(c.call("GET", f"/trips/{t}/meals", None, c.chair), "GET /trips/{id}/meals").get("meals") or [{}]
    need(meals[0].get("headcount") == 3, f"a meal for the leader and two others has headcount {meals[0].get('headcount')}, not 3")
    taken = h76_yes(c.call("GET", "/stats", None, c.chair), "GET /stats").get("places_taken")
    need(taken == 2, f"GET /stats has places_taken {taken}, not 2: the leader takes no place")

    # a new detail of a trip comes along to a copy, the leader does not (rule of ticket 33)
    copy = h76_copy(c, t, START + days(30))
    v = c.view(copy)
    need(v.get("leader_extra") is True and v.get("leader_id") is None,
         f"a copy has leader_extra {v.get('leader_extra')!r} and leader_id {v.get('leader_id')!r}, not true and null")

    def again(d):
        h76_places(d, t, 2, 0, 3, "after export and import")
        need(d.view(t).get("leader_extra") is True, "leader_extra was lost in export and import")
        h76_book(d, t, h76_same(dee), "waiting")
    h76_import(c, export(c), again)

    def old(d):
        need(d.view(1).get("leader_extra", 0) is False, "a trip from an older export does not have leader_extra false")
        h76_places(d, 1, 2, 0, 2, "from an older export")
    h76_import(c, old_export(), old)

    # in the last hours a place that comes free by it is offered, as any other is then
    late = h76_trip(c, "Moor walk", START + days(2), 2)
    c.fill(late, bo, ann)
    h76_book(c, late, dee, "waiting")
    h76_lead(c, late, bo)
    c.set_now(START + days(2) - hours(10))
    mark = c.mark()
    h76_patch(c, late, leader_extra=True)
    need(c.wait(lambda: c.since(mark, dee, "offer")), "in the last hours the place that came free was not offered to the one waiting")
    h76_lists(c, late, [bo, ann], [dee], "while the place is on offer")
    need(h76_yes(c.accept(late, dee), "accepting").get("status") == "going", "the place on offer could not be accepted")
    h76_places(c, late, 2, 0, 3, "after the place was accepted")


@check(77, "r")
def t77r_people_are_counted_not_places(c):
    """Tickets 49 and 57: how many people are going, and who shares a cost, has the leader in it."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h76_extra(c, needs_at_least=3)
    c.fill(t, ann)
    h76_lead(c, t, ann)
    c.fill(t, bo)
    need(c.view(t).get("short_by") == 1, f"with two of three people going short_by is {c.view(t).get('short_by')!r}, not 1")
    c.fill(t, cy)
    need(c.view(t).get("short_by") == 0, f"with three people going short_by is {c.view(t).get('short_by')!r}, not 0")
    h76_cost(c, t, "9.00", bo)
    row = h76_year(c, t)[1]
    need((row.get("people"), row.get("per_person_pence")) == (3, 300),
         f"GET /accounts has people {row.get('people')} and per_person_pence {row.get('per_person_pence')}, not 3 and 300")
    got = {k: v[0] for k, v in h76_shares(c, t).items()}
    need(got == {ann.id: 300, bo.id: 300, cy.id: 300}, f"900 pence are shared as {got}, not 300 for each of the three")


@check(77, "s", tags=("wording",), config={"dropout_alert_days": 7})
def t77s_the_places_in_the_drop_out_alert(c):
    """Ticket 58: `Going:` has the places taken and the places of the trip."""
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h76_extra(c)
    c.fill(t, ann)
    h76_lead(c, t, ann)
    c.fill(t, bo, cy)
    c.set_now(START - days(4))

    def told(who):
        h76_out(c, t, who)

        def mails():
            return [m for m in c.since((), c.chair, "dropout_alert") if who.name in str(m.get("subject"))]
        need(c.wait(mails), f"no dropout_alert about {who}")
        need("Going: 1 of 2" in h76_lines(mails()[0]), f"the dropout_alert about {who} has no line 'Going: 1 of 2': {h76_lines(mails()[0])}")
    told(bo)
    told(ann)                                  # the leader, who took none of the places


# ------------------------------------------------------------------------------ 78 what is missing
H76_CRAMPONS, H76_KNEES = "Do you need crampons?", "How are your knees?"
H76_ALL = ["phone", "emergency", "answers", "deposit", "diet"]


def h76_missing(c, trip, who):
    """A member's own list."""
    j = h76_yes(c.call("GET", f"/trips/{trip}/missing", None, who), f"GET /trips/{{id}}/missing by {who}")
    need(isinstance(j.get("missing"), list) and "people" not in j, f"{who}, who is no organiser, reads {j}, not just their own `missing`")
    return j["missing"]


def h76_people(c, trip):
    j = h76_yes(c.call("GET", f"/trips/{trip}/missing", None, c.chair), "GET /trips/{id}/missing by an organiser")
    need(isinstance(j.get("people"), list), "an organiser's GET /trips/{id}/missing has no list `people`")
    return [(p.get("member_id"), p.get("name"), p.get("missing")) for p in j["people"]]


def h76_ask(c, trip, want, who=None, when=""):
    j = h76_yes(h76_post(c, trip, "missing/ask", {}, who or c.chair), f"POST /trips/{{id}}/missing/ask {when}")
    need(j.get("asked") == want, f"asking {when} answered {j}, not asked {want}")


def h76_weekend(c, **more):
    """A trip on which all five things can be missing."""
    t = h76_trip(c, "Hut weekend", places=3, deposit="20.00", questions=[
        {"text": H76_CRAMPONS, "choices": ["Yes", "No"], "required": True}, {"text": "Which train?"},
        {"text": H76_KNEES, "required": True}], **more)
    h76_meal(c, t)
    return t


def h76_pays(c, trip, who, holder, **more):
    h76_yes(h76_post(c, trip, "deposits", dict({"member_id": who.id, "held_by": holder.id}, **more), c.chair), "recording a deposit")


def h76_answers(c, trip, who, answers):
    h76_yes(c.call("PUT", f"/trips/{trip}/answers", {"answers": answers}, who), "answering questions")


@check(78, "a")
def t78a_who_is_told_what(c):
    ann = h76_no_phone(c, "Ann Lee")
    bo, cy, dee, xan = c.members("Bo King", "Cy Lane", "Dee Moor", "Xan Yates")
    t = h76_weekend(c)
    h76_book(c, t, cy)
    need(h76_missing(c, t, cy) == H76_ALL[1:], f"somebody who has only a phone number is missing {h76_missing(c, t, cy)}")
    h76_lead(c, t, cy)
    plain = h76_trip(c, "Stroll", START + days(3))
    h76_patch(c, t, places=4)
    h76_book(c, t, ann, guest_name="Tom Gale")
    h76_book(c, t, bo)
    h76_book(c, t, dee, "waiting")
    c.fill(plain, ann)

    h76_ring(c, bo, cy)
    h76_answers(c, t, bo, {"1": "No", "3": "Fine"})                      # not the one that is not required
    h76_answers(c, t, cy, {"1": "Yes", "2": "The 10:15"})
    h76_pays(c, t, bo, cy)
    h76_pays(c, t, ann, bo, amount="20.00")                              # one of the two that are due with a guest
    h76_pays(c, t, cy, bo)
    for who in (bo, cy):
        h76_yes(c.call("PUT", "/diet", {"diet": "none"}, who), "saying what one eats")
    want = [(cy.id, "Cy Lane", ["answers"]), (ann.id, "Ann Lee", H76_ALL)]
    need(h76_people(c, t) == want, f"an organiser reads {h76_people(c, t)}, not {want}")
    for who, own in ((ann, H76_ALL), (bo, []), (cy, ["answers"])):       # the leader too reads only their own
        need(h76_missing(c, t, who) == own, f"{who} reads that {h76_missing(c, t, who)} is missing, not {own}")
    need(h76_missing(c, plain, ann) == ["phone", "emergency"],
         f"on a trip with no questions, deposit or meal {h76_missing(c, plain, ann)} is missing")
    h76_no(c.call("GET", f"/trips/{t}/missing", None, dee), 403, "somebody waiting asking what is missing")
    h76_no(c.call("GET", f"/trips/{t}/missing", None, xan), 403, "somebody with no booking asking what is missing")
    h76_no(c.call("GET", "/trips/99999/missing", None, c.chair), 404, "what is missing on a trip that does not exist")

    # only while they can still answer, which ends where each member is (tickets 01 and 41)
    kim, rosa = h76_zoned(c, "Kim Asan", H76_BISHKEK), h76_zoned(c, "Rosa Diaz", H76_ROATAN)
    h76_ring(c, kim, rosa)
    q = h76_trip(c, "Moor walk", START + days(5), questions=[{"text": H76_KNEES, "required": True}], answers_by="2027-01-12")
    c.fill(q, kim, rosa)
    c.set_now(at(2027, 1, 12, 17, 59))
    need(h76_missing(c, q, kim) == ["answers"], "a minute before the last day is over the answer is not missing")
    c.set_now(at(2027, 1, 13, 0))
    got = h76_missing(c, q, kim), h76_missing(c, q, rosa)
    need(got == ([], ["answers"]), f"with the last day over in Bishkek and not in Roatan the two read {got}")

    h76_cancel(c, plain)
    h76_people(c, plain)                       # still answers
    c.set_now(START + hours(3))
    h76_people(c, t)


@check(78, "b", tags=("wording",))
def t78b_asking(c):
    ann = h76_no_phone(c, "Ann Lee")
    bo, cy, dee, eve = c.members("Bo King", "Cy Lane", "Dee Moor", "Eve North")
    t = h76_weekend(c)
    h76_people(c, t)                           # nobody yet
    h76_patch(c, t, places=4)
    h76_book(c, t, ann, guest_name="Tom Gale")
    c.fill(t, bo, cy)
    h76_book(c, t, dee, "waiting")
    h76_lead(c, t, bo)
    other = h76_trip(c, "Stroll", START + days(3))
    c.fill(other, ann)
    h76_ring(c, bo, cy)
    for who in (bo, cy):
        h76_yes(c.call("PUT", "/diet", {"diet": "vegan"}, who), "saying what one eats")
    h76_answers(c, t, bo, {"1": "No", "3": "Fine"})
    h76_answers(c, t, cy, {"1": "No"})
    h76_pays(c, t, bo, cy)
    h76_pays(c, t, cy, bo, amount="5.50")

    for who in (cy, dee):
        h76_no(h76_post(c, t, "missing/ask", {}, who), 403, f"{who}, neither organiser nor leader, asking")
    h76_no(h76_post(c, 99999, "missing/ask", {}, c.chair), 404, "asking on a trip that does not exist")
    # the leader asks, who has nothing missing; an entry about nobody in particular (rules of tickets 31 and 65)
    h76_entry(c, "a leader asking for what is missing", lambda: h76_ask(c, t, 2, bo, "for the first time"), bo, None, t, False)
    h76_count(c, (), "missing", {ann: 1, cy: 1}, "those going from whom something is missing")
    every = ["Your phone number", "Somebody to ring in an emergency", f"Your answer to: {H76_CRAMPONS}",
             f"Your answer to: {H76_KNEES}", "Your deposit: £40.00", "What you eat"]
    for who, want in ((ann, every), (cy, [f"Your answer to: {H76_KNEES}", "Your deposit: £14.50"])):
        m = c.since((), who, "missing")[0]
        need("Hut weekend" in str(m.get("subject")), f"the subject {m.get('subject')!r} does not name the trip")
        got = [x for x in h76_lines(m) if x in every or x.startswith(("Your answer to:", "Your deposit:"))]
        need(got == want, f"the mail to {who} has the lines {got}, not {want}")

    # nobody twice in 24 hours about the same trip
    h76_silent(c, "asking when everybody has just been asked", lambda: h76_ask(c, t, 0, None, "again at once"))
    h76_ask(c, other, 1, None, "on another trip")
    h76_patch(c, t, places=5)                  # somebody waiting moves up
    need(c.wait(lambda: dee.id in c.going(t)), "the one waiting did not move up")
    c.set_now(T0 + hours(23))
    h76_ask(c, t, 1, None, "23 hours later, with somebody new")
    c.set_now(T0 + hours(24) + minutes(1))
    h76_ask(c, t, 2, None, "more than 24 hours later")
    h76_count(c, (), "missing", {ann: 3, cy: 2, dee: 1}, "after asking again")

    c.fill(other, eve)
    h76_cancel(c, other)
    h76_no(h76_post(c, other, "missing/ask", {}, c.chair), 409, "asking on a cancelled trip")
    c.set_now(START + minutes(1))
    h76_no(h76_post(c, t, "missing/ask", {}, c.chair), 409, "asking on a trip that has started")
    h76_count(c, (), "missing", {ann: 3, cy: 2, dee: 1}, "after a refusal")


@check(78, "c", tags=("export",), config={"missing_days": 5}, now=at(2027, 4, 20, 12))
def t78c_by_itself(c):
    """Five days before the trip's date at nine, both where the member is (rule of ticket 01)."""
    kim, rosa = h76_zoned(c, "Kim Asan", H76_BISHKEK), h76_zoned(c, "Rosa Diaz", H76_ROATAN)
    lena, bo, max_, gus, nia = c.members("Lena Lund", "Bo King", "Max Moor", "Gus Gray", "Nia North")
    h76_ring(c, bo, gus)
    starts = at(2027, 5, 10, 3)                # still 9 May in Roatan
    t, off = h76_trip(c, "Hut weekend", starts), h76_trip(c, "Rained off", starts)
    need(h76_people(c, t) == [], "something is missing on a trip on which nobody is going")
    c.fill(t, kim, rosa, lena, bo)
    c.fill(off, nia)
    h76_cancel(c, off)
    c.set_now(at(2027, 5, 4, 12))
    h76_ask(c, t, 3, None, "by hand before the time")
    h76_count(c, (), "missing", {kim: 1, rosa: 1, lena: 1}, "asked by hand")
    mark = c.mark()

    def told(want, when):
        h76_count(c, mark, "missing", want, when)
    c.set_now(at(2027, 5, 4, 14, 58))
    told({}, "before nine in Roatan on 4 May")
    c.set_now(at(2027, 5, 4, 15, 1))
    told({rosa: 1}, "at nine in Roatan on 4 May")
    c.set_now(at(2027, 5, 5, 3, 1))
    told({rosa: 1, kim: 1}, "at nine in Bishkek on 5 May")
    doc = export(c)
    c.set_now(at(2027, 5, 5, 8, 1))
    told({rosa: 1, kim: 1, lena: 1}, "at nine in London on 5 May")
    h76_ask(c, t, 0, None, "when all have just had the mail")

    c.set_now(at(2027, 5, 6, 12))
    h76_yes(c.call("DELETE", "/me/emergency", None, bo), "taking away one's emergency contact")
    c.fill(t, max_, gus)                       # a place after the time: at once, if something is missing
    told({rosa: 1, kim: 1, lena: 1, max_: 1}, "with two given a place later")
    c.set_now(at(2027, 5, 8, 12))
    told({rosa: 1, kim: 1, lena: 1, max_: 1}, "two days later")

    def again(d):
        d.set_now(at(2027, 5, 5, 8, 1))
        h76_count(d, (), "missing", {lena: 1}, "in a club started from an export, those already told left out")
        h76_ask(d, t, 0, None, "in a club started from an export, less than 24 hours after")
    c.set_now(at(2027, 5, 5, 3, 1))            # the clock on which the new club starts
    h76_import(c, doc, again, {"missing_days": 5})

    def old(d):
        got = [(p[0], p[2]) for p in h76_people(d, 1)]
        need(got == [(2, ["emergency"]), (3, ["emergency", "diet"])], f"in an older export {got} is missing")
    c.set_now(T0)
    h76_import(c, old_export(), old)
    h76_bad_setting(c, "missing_days", 0, 31, 2.5, "5")


# ----------------------------------------------------------------------------- 79 refusals in the log
@check(79, "a")
def t79a_one_person_refused(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    t = h76_trip(c, kit=[{"name": "helmet", "count": 3}], duties=[{"name": "washing up", "people": 1}])
    c.fill(t, ann, bo)
    chair = c.chair

    def kit(who, count, **more):
        return h76_post(c, t, "kit/take", dict({"name": "helmet", "count": count}, **more), who)

    def lead(body, who=None):
        return c.call("PUT", f"/trips/{t}/leader", body, who or chair)
    c.login(ann), c.login(bo), c.login(chair)
    c.quiet(1)
    mark = c.mark()
    h76_logged_no(c, "naming a leader who is not going", lambda: lead({"member_id": cy.id}), chair, cy, t, False)
    h76_logged_no(c, "a member taking too much kit", lambda: kit(ann, 2), ann, ann, t, True)
    h76_logged_no(c, "an organiser taking too much kit for a member", lambda: kit(chair, 2, member_id=bo.id), chair, bo, t, False)
    c.quiet(1)
    need(not c.since(mark, trip=True), "a refused call sent a mail")
    need([k.get("free") for k in c.view(t).get("kit") or []] == [3] and c.view(t).get("leader_id") is None,
         "a refused call changed something")

    e = h76_entry(c, "a member taking kit", lambda: h76_yes(kit(ann, 1), "taking kit"), ann, ann, t, True)
    need("refused" in e and e["refused"] is None, f"the entry of something that was done has refused {e.get('refused', 'missing')!r}")
    h76_yes(h76_post(c, t, "duties", {"name": "washing up"}, ann), "taking a duty")
    h76_logged_no(c, "taking a duty that has all its people", lambda: h76_post(c, t, "duties", {"name": "washing up"}, bo), bo, bo, t, True)
    car = h76_yes(h76_car(c, t, ann, seats=1), "offering a lift", 201)["id"]
    h76_logged_no(c, "offering a second car", lambda: h76_car(c, t, ann), ann, ann, t, True)
    h76_logged_no(c, "a driver taking a seat", lambda: h76_post(c, t, f"cars/{car}/ride", {}, ann), ann, ann, t, True)

    # refused for any other reason, or without effect and not refused: nothing
    h76_silent(c, "a leader call without member_id", lambda: h76_no(lead({}), 400, "a leader call without member_id"))
    h76_silent(c, "a bad count", lambda: h76_no(kit(ann, -1), 400, "a count of -1"))
    h76_silent(c, "a member naming a leader", lambda: h76_no(lead({"member_id": ann.id}, bo), 403, "a member naming a leader"))
    h76_silent(c, "an item that is not there",
               lambda: h76_no(h76_post(c, t, "kit/take", {"name": "tent", "count": 1}, ann), 404, "an item the trip does not have"))
    h76_silent(c, "taking the kit one has", lambda: h76_yes(kit(ann, 1), "taking the kit one has"))


@check(79, "b")
def t79b_whole_calls_and_filters(c):
    ann, bo, cy, dee = c.members("Ann Lee", "Bo King", "Cy Lane", "Dee Moor")
    t = h76_trip(c, places=2)
    other = h76_trip(c, "Stroll", START + days(2), kit=[{"name": "rope", "count": 1}])
    c.fill(t, ann)
    h76_lead(c, t, ann)
    c.login(ann)
    c.quiet(1)
    mark = c.mark()
    # a call about several people, or about nobody in particular: one entry, `member` null
    h76_logged_no(c, "signing up a group that cannot all go", lambda: h76_post(
        c, t, "signups", {"people": [{"member_id": cy.id}, {"member_id": dee.id}], "all_or_none": True}, c.chair), c.chair, None, t, False)
    h76_logged_no(c, "a leader's register that is too early",
                  lambda: c.call("PUT", f"/trips/{t}/register", {"present": [ann.id]}, ann), ann, None, t, False)
    need(c.going(t) == [ann.id], "a refused group was signed up")
    c.quiet(1)
    need(not c.since(mark, trip=True), "a refused call sent a mail")
    c.fill(t, bo)
    for p in (cy, dee):
        h76_book(c, t, p, "waiting")
    h76_logged_no(c, "a new order for a waiting list that has changed",
                  lambda: c.call("PUT", f"/trips/{t}/waiting", {"member_ids": [dee.id]}, c.chair), c.chair, None, t, False)
    need(c.waiting(t) == [cy.id, dee.id], "a refused order changed the waiting list")
    h76_yes(c.call("PUT", f"/trips/{t}/waiting", {"member_ids": [dee.id, cy.id]}, c.chair), "a new order")
    h76_logged_no(c, "a member who is not going taking kit",
                  lambda: h76_post(c, other, "kit/take", {"name": "rope", "count": 1}, dee), dee, dee, other, True)

    rows = h76_log(c)
    need(all("refused" in e for e in rows), "an entry in GET /log has no `refused`")
    no, done = [e for e in rows if e["refused"] is not None], [e for e in rows if e["refused"] is None]
    need(len(no) == 4 and done, f"GET /log has {len(no)} entries of refused calls, not 4")
    for query, want in (("?refused=1", no), ("?refused=0", done),
                        (f"?refused=1&trip_id={t}", [e for e in no if e.get("trip_id") == t]),
                        (f"?trip_id={t}&refused=0", [e for e in done if e.get("trip_id") == t]),
                        (f"?refused=1&trip_id={other}", [e for e in no if e.get("trip_id") == other])):
        got = h76_log(c, query)
        need(got == want, f"GET /log{query} has {len(got)} entries, not the {len(want)} it should have in the order of GET /log")
    for bad in ("2", "yes"):
        h76_no(c.call("GET", f"/log?refused={bad}", None, c.chair), 400, f"GET /log?refused={bad}")


@check(79, "c", tags=("export",))
def t79c_every_kind_and_export(c):
    olive = c.member("Olive Oak", organiser=True)
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h76_trip(c, questions=[{"text": "Which train?"}], answers_by="2027-01-12", deposit="20.00")
    off = h76_trip(c, "Rained off", START + days(3))
    h76_cancel(c, off)
    c.fill(t, ann, bo)
    car = h76_yes(h76_car(c, t, ann), "offering a lift", 201)["id"]
    entries = []

    def no(what, act, by, member, trip, own):
        entries.append(h76_logged_no(c, what, act, by, member, trip, own))
    no("changing to a cancelled trip", lambda: h76_post(c, t, "transfer", {"to": off}, ann), ann, ann, H76_ANY, True)
    need(entries[0].get("trip_id") in (t, off), "the entry about changing trips is about neither of the two")
    no("taking a place nobody offered", lambda: h76_post(c, off, "take", {}, bo), bo, bo, off, True)
    # the entry of a merge names the one who stays (ticket 59)
    no("an organiser merging themselves away", lambda: c.call("POST", f"/members/{olive.id}/merge", {"into": ann.id}, olive),
       olive, ann, None, False)
    no("forgetting somebody who has not left", lambda: c.call("POST", f"/members/{bo.id}/forget", {}, c.chair),
       c.chair, H76_ANY, None, False)
    c.set_now(at(2027, 1, 14, 12))
    no("an answer that comes too late", lambda: c.call("PUT", f"/trips/{t}/answers", {"answers": {"1": "The zigzag express"}}, ann),
       ann, ann, t, True)
    need("zigzag" not in json.dumps(entries), "the log has the answer in it")
    h76_cost(c, t, "10.00", ann)
    c.set_now(START + days(1))                 # accounts are settled after the trip
    h76_yes(h76_post(c, t, "settle", {}, c.chair), "settling")
    no("a deposit on settled accounts", lambda: h76_post(c, t, "deposits", {"member_id": bo.id, "held_by": ann.id}, c.chair),
       c.chair, bo, t, False)
    no("fuel on settled accounts", lambda: h76_post(c, t, f"cars/{car}/fuel", {"amount": "5.00"}, c.chair), c.chair, ann, t, False)
    c.set_now(at(2027, 2, 5, 12))              # the fourteenth day after the trip was 3 February
    no("stars given too late", lambda: c.call("PUT", f"/trips/{t}/feedback", {"stars": 4}, bo), bo, bo, t, True)

    before = h76_log(c)

    def again(d):
        need([e for e in h76_log(d) if e in before] == before, "GET /log does not have the same entries after export and import")
        need(len(h76_log(d, "?refused=1")) == len(entries), "after export and import refused=1 does not give the refused calls")
    h76_import(c, export(c), again)

    def old(d):
        need(all(e.get("refused", 0) is None for e in h76_log(d)), "an entry from an older export does not have refused null")
    h76_import(c, old_export(), old)


# Passes on service/ as it is today: it is about calls older than ticket 31, which this ticket must leave alone.
@check(79, "r")
def t79r_older_calls_refused_leave_nothing(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    t, off = h76_trip(c), h76_trip(c, "Rained off", START + days(1))
    c.fill(t, ann)
    meal = h76_meal(c, t)
    h76_cancel(c, off)
    h76_silent(c, "a refused sign-up of somebody else on a cancelled trip",
               lambda: h76_no(c.signup(off, c.chair, member_id=bo.id), 409, "a sign-up on a cancelled trip"))
    h76_silent(c, "refusing a cook who is not going",
               lambda: h76_no(c.call("PATCH", f"/trips/{t}/meals/{meal}", {"cook": bo.id}, c.chair), 409, "a cook who is not going"))
    new = h76_new(c, lambda: h76_yes(c.signup(t, c.chair, member_id=bo.id), "an organiser's sign-up"))
    need(len(new) == 1, f"an organiser signing up somebody else added {len(new)} entries, not one")


@check(79, "s", tags=("export",))
def t79s_forgotten_in_refused_entries_too(c):
    """Ticket 60: a forgotten member's address becomes `former member` in the log and is nowhere in the export."""
    zed, bo = c.members("Zedekiah Quill", "Bo King")
    t = h76_trip(c, kit=[{"name": "helmet", "count": 3}])
    e = h76_logged_no(c, "somebody who is not going taking kit",
                      lambda: h76_post(c, t, "kit/take", {"name": "helmet", "count": 1}, zed), zed, zed, t, True)
    h76_logged_no(c, "another member taking kit",
                  lambda: h76_post(c, t, "kit/take", {"name": "helmet", "count": 1}, bo), bo, bo, t, True)
    h76_yes(c.call("DELETE", f"/members/{zed.id}", None, c.chair), "taking somebody out of the club")
    h76_yes(c.call("POST", f"/members/{zed.id}/forget", {}, c.chair), "forgetting somebody who has left")

    def gone(club):
        log = h76_log(club)
        need(zed.email not in json.dumps(log).lower(), "the address of a forgotten member is still in GET /log")
        rows = [x for x in log if x.get("by") == "former member"]
        need(len(rows) == 1 and rows[0].get("member") == "former member" and rows[0].get("trip_id") == t
             and rows[0].get("at") == e.get("at"), f"what the forgotten member was refused now reads {rows}")
        need(any(h76_low(x.get("by")) == bo.email for x in log), "the entry of another member is gone from GET /log")
    gone(c)
    doc = export(c)
    need(zed.email not in json.dumps(doc).lower(), "the address of a forgotten member is still in the export")
    h76_import(c, doc, gone)


# -------------------------------------------------------------------------------- 80 delete a trip
def h76_delete(c, trip, who=None):
    return c.call("DELETE", f"/trips/{trip}", None, who or c.chair)


def h76_gone(c, trip, what="deleting a trip"):
    h76_yes(h76_delete(c, trip), what)


def h76_deleted(c):
    j = h76_yes(c.call("GET", "/trips/deleted", None, c.chair), "GET /trips/deleted")
    need(isinstance(j.get("trips"), list), "GET /trips/deleted has no list `trips`")
    return [(t.get("id"), t.get("title"), h76_when(t.get("starts_at")), h76_when(t.get("deleted_at")), t.get("deleted_by"))
            for t in j["trips"]]


@check(80, "a")
def t80a_what_can_be_deleted(c):
    ann, bo = c.members("Ann Lee", "Bo King")
    typo = h76_trip(c, "Typed 2072", at(2072, 1, 20, 10))
    h76_no(h76_delete(c, typo, ann), 403, "a member deleting a trip")
    h76_gone(c, typo, "deleting a trip on which there is nobody")
    h76_no(h76_delete(c, typo), 404, "deleting a trip a second time")
    h76_no(h76_delete(c, 99999), 404, "deleting a trip that does not exist")

    going, wait = h76_trip(c, "Somebody going"), h76_trip(c, "Somebody waiting", places=1, places_kept=1)
    c.fill(going, ann)
    h76_book(c, wait, bo, "waiting")
    booked = h76_no(h76_delete(c, going), 409, "deleting a trip on which somebody is going")["message"]
    h76_no(h76_delete(c, wait), 409, "deleting a trip on which somebody is only waiting")
    need(c.going(going) == [ann.id] and c.waiting(wait) == [bo.id], "a refused call took a booking away")

    # money keeps a trip, cancelled or not, for as long as it is there
    cost, dep = h76_trip(c, "With a cost"), h76_trip(c, "With a deposit", deposit="20.00")
    c.fill(cost, ann)
    c.fill(dep, bo)
    h76_cost(c, cost, "10.00", ann)
    h76_pays(c, dep, bo, ann)
    for trip in (going, wait, cost, dep):
        h76_cancel(c, trip)
    money = h76_no(h76_delete(c, cost), 409, "deleting a cancelled trip with a cost")["message"]
    h76_no(h76_delete(c, dep), 409, "deleting a cancelled trip with a deposit recorded")
    need(len(h76_costs(c, cost)) == 1, "a refused call took a cost away")
    h76_yes(c.call("DELETE", f"/trips/{dep}/deposits/{bo.id}", None, c.chair), "taking a deposit away")
    h76_gone(c, dep, "deleting a cancelled trip whose deposit was taken away")
    h76_gone(c, going, "deleting a cancelled trip with somebody going")
    h76_gone(c, wait, "deleting a cancelled trip with somebody waiting")

    begun, off = h76_trip(c, "Begun"), h76_trip(c, "Called off in time")
    h76_cancel(c, off)
    c.set_now(START + minutes(1))
    started = h76_no(h76_delete(c, begun), 409, "deleting a trip that has started")["message"]
    h76_gone(c, off, "deleting a cancelled trip after its start")
    need(len({booked, money, started}) == 3, f"the messages do not say which of the reasons it is: {[booked, money, started]}")
    left = {t.get("id") for t in h76_yes(c.call("GET", "/trips?past=1", None, c.chair), "GET /trips?past=1").get("trips") or []}
    need(left == {begun, cost}, f"the trips left are {left}, not {[begun, cost]}")


@check(80, "b")
def t80b_gone_everywhere_and_silent(c):
    ann, bo, cy = c.members("Ann Lee", "Bo King", "Cy Lane")
    stay = h76_trip(c, "Summer walk", START + days(90), places=5)
    c.fill(stay, ann)
    first = h76_trip(c, "Mistake", START + days(1))
    h76_gone(c, first)
    booked = h76_trip(c, "Called off", kit=[{"name": "helmet", "count": 2}])
    h76_book(c, booked, ann, guest_name="Tom Gale")
    c.fill(booked, bo)
    watched = h76_trip(c, "Hut weekend", START + days(5), opens_on="2027-01-15")
    h76_yes(h76_post(c, watched, "watch", {}, cy), "asking to be told when a trip opens")
    offered = h76_trip(c, "Moor walk", T0 + hours(20), places=1)
    c.fill(offered, bo)
    h76_book(c, offered, cy, "waiting")
    h76_out(c, offered, bo)                    # in the last hours the place is only offered
    need(c.wait(lambda: c.since((), cy, "offer")), "the free place was not offered to the one waiting")
    for trip in (booked, offered):
        h76_cancel(c, trip)
    c.quiet(1.5)
    mark = c.mark()
    dead = (booked, watched, offered)
    for trip in dead:
        h76_gone(c, trip)

    for trip in dead:
        for who, method, tail, body in ((c.chair, "GET", "", None), (ann, "GET", "", None), (c.chair, "PATCH", "", {"title": "Back"}),
                                        (ann, "POST", "/signup", {}), (ann, "POST", "/dropout", {}), (c.chair, "POST", "/restore", {}),
                                        (c.chair, "POST", "/cancel", {}), (c.chair, "POST", "/copy", {"starts_at": iso(START + days(9))}),
                                        (c.chair, "GET", "/costs", None), (c.chair, "GET", "/kit", None),
                                        (ann, "GET", "/cabins", None), (cy, "POST", "/watch", {})):
            h76_no(c.call(method, f"/trips/{trip}{tail}", body, who), 404, f"{method} /trips/{{id}}{tail} of a deleted trip")
    for who in (c.chair, ann, bo, cy):
        for path in ("/trips", "/trips?past=1", "/me/trips"):
            got = {t.get("id") for t in h76_yes(c.call("GET", path, None, who), f"GET {path}").get("trips") or []}
            need(not got & set(dead), f"GET {path} still lists a deleted trip")
    s = h76_yes(c.call("GET", "/stats", None, c.chair), "GET /stats")
    got = tuple(s.get(k) for k in ("upcoming_trips", "places", "places_taken", "waiting"))
    need(got == (1, 5, 1, 0), f"GET /stats has {got} for upcoming_trips, places, places_taken and waiting, not (1, 5, 1, 0)")

    for now in (at(2027, 1, 11, 6), at(2027, 1, 15, 1), REMIND + minutes(1), START - hours(1), START + days(3) + hours(1)):
        c.set_now(now)
        c.quiet(1.2)
    got = [(m.get("kind"), m.get("to")) for m in c.since(mark) if m.get("kind") != "login"]
    need(not got, f"mail went out by, or after, the deletion of a trip: {got}")

    # the numbers are never given again
    new = h76_trip(c, "The next one", START + days(60))
    need(new not in dead + (first,), f"a new trip has number {new}, that of a deleted one")
    h76_gone(c, new)
    need(h76_trip(c, "And the next", START + days(60)) not in dead + (first, new), "a new trip has the number of the one just deleted")


@check(80, "c", tags=("export",))
def t80c_what_is_kept(c):
    olga, pete = c.member("Olga Orr", organiser=True), c.member("Pete Pine", organiser=True)
    ann = c.member("Ann Lee")
    need(h76_deleted(c) == [], "a club that has deleted nothing has deleted trips")
    a = h76_trip(c, "Zigzag walk", questions=[{"text": "Which marzipan do you like?"}])
    b = h76_trip(c, "Typed twice", START + days(4))
    c.fill(a, ann)
    h76_answers(c, a, ann, {"1": "The splendid gooseberry kind"})
    h76_cancel(c, a)

    def gone(trip, who):
        """One entry in the log for the call (rule of ticket 31)."""
        h76_entry(c, "deleting a trip", lambda: h76_yes(h76_delete(c, trip, who), "deleting a trip"), who, H76_ANY, trip, False)
    c.set_now(T0 + hours(1))
    gone(b, pete)
    c.set_now(T0 + hours(5))
    gone(a, olga)
    want = [(a, "Zigzag walk", START, T0 + hours(5), "Olga Orr"), (b, "Typed twice", START + days(4), T0 + hours(1), "Pete Pine")]
    need(h76_deleted(c) == want, f"GET /trips/deleted has {h76_deleted(c)}, not {want}, the last one deleted first")
    h76_no(c.call("GET", "/trips/deleted", None, ann), 403, "a member asking for the deleted trips")

    doc = export(c)
    text = json.dumps(doc).lower()
    need("zigzag walk" in text, "the export does not have the deleted trip")
    for words, what in (("marzipan", "a question of"), ("gooseberry", "an answer given on")):
        need(words not in text, f"the export still has {what} a deleted trip")

    def again(d):
        need(h76_deleted(d) == want, f"after export and import GET /trips/deleted has {h76_deleted(d)}")
        for trip in (a, b):
            h76_no(d.call("GET", f"/trips/{trip}", None, d.chair), 404, "a deleted trip after export and import")
            need(any(e.get("trip_id") == trip for e in h76_log(d)), "after export and import the log has nothing about a deleted trip")
        need(h76_trip(d, "A new one") not in (a, b), "after export and import a new trip has the number of a deleted one")
    h76_import(c, doc, again)
    h76_import(c, old_export(), lambda d: need(h76_deleted(d) == [], "an older export has deleted trips"))


@check(80, "r", tags=("export",))
def t80r_the_rest_of_the_series(c):
    """Ticket 50: the later trips are still one series, with the number it always had, when the first is gone."""
    ids = h76_yes(c.call("POST", "/trips", {"title": "Tuesday walk", "starts_at": iso(START), "places": 4,
                                            "repeat": {"every_days": 7, "times": 3}}, c.chair), "POST /trips with repeat", 201).get("ids")
    need(isinstance(ids, list) and len(ids) == 3, f"POST /trips with repeat gave the ids {ids!r}, not three")
    first, rest = ids[0], ids[1:]
    h76_cancel(c, first)
    h76_gone(c, first, "deleting the first trip of a series")

    def series(club, when):
        got = [club.view(t).get("series") for t in rest]
        need(got == [first, first], f"{when} the other trips have series {got}, not {first}")
        j = h76_yes(club.call("GET", f"/trips?series={first}", None, club.chair), "GET /trips?series=N")
        need([t.get("id") for t in j.get("trips") or []] == rest, f"{when} GET /trips?series={first} does not list the other two")
        h76_cancel(club, rest[0], series="rest")
        need([club.view(t).get("cancelled") for t in rest] == [True, True],
             f"{when} cancelling the rest of the series from the second trip on did not cancel both")
    doc = export(c)
    series(c, "after the first was deleted")
    h76_import(c, doc, lambda d: series(d, "after the first was deleted, and export and import,"))


@check(80, "s", tags=("export",))
def t80s_the_log_keeps_what_was_there(c):
    """Ticket 31 and before: the entries about a trip stay, with its number, when the trip is gone."""
    ann, bo = c.members("Ann Lee", "Bo King")
    t = h76_trip(c, kit=[{"name": "helmet", "count": 2}])
    c.fill(t, ann)
    h76_yes(c.signup(t, c.chair, member_id=bo.id), "an organiser's sign-up")
    h76_lead(c, t, ann)
    h76_yes(h76_post(c, t, "kit/take", {"name": "helmet", "count": 1, "member_id": bo.id}, c.chair), "taking kit for a member")
    h76_cancel(c, t)
    before = [e for e in h76_log(c) if e.get("trip_id") == t]
    need(len(before) >= 5, f"GET /log has {len(before)} entries about the trip, not one for each thing an organiser did")
    h76_gone(c, t)

    def kept(club, when):
        rows = h76_log(club)
        lost = [e for e in before if e not in rows]
        need(not lost, f"{when} GET /log no longer has {lost[:2]}")
        need(len([e for e in rows if e.get("trip_id") == t]) >= len(before), f"{when} entries of GET /log about the trip are gone")
    kept(c, "after the trip was deleted")
    h76_import(c, export(c), lambda d: kept(d, "after the trip was deleted, and export and import,"))
