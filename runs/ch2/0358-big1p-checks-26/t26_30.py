"""Checks for tickets 26 to 30."""
import json
import re
from decimal import Decimal, InvalidOperation

from lib import *  # noqa: F401,F403


# ----------------------------------------------------------------------------------- helpers
def short(name):
    """Ticket 06: the first word and the first letter of the last word with a dot."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0]}."


def first(name):
    return name.split()[0]


def set_zone(c, who, zone):
    ok(c.call("PATCH", "/me", {"timezone": zone}, who))


def contacts(c, trip, *people):
    ok(c.call("PATCH", f"/trips/{trip}", {"contacts": [p.id for p in people]}, c.chair))


def meeting_point(c, trip, text):
    ok(c.call("PATCH", f"/trips/{trip}", {"meeting_point": text}, c.chair))


def rooms(c, trip, *pairs):
    ok(c.call("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": n, "beds": b} for n, b in pairs]},
              c.chair))


def cabins(c, trip, who):
    return ok(c.call("GET", f"/trips/{trip}/cabins", None, who), 200)


def add_meal(c, trip, name, kind="dinner", date=None, per_person=100):
    body = {"name": name, "kind": kind,
            "ingredients": [{"item": "rice", "per_person": per_person, "unit": "g"}]}
    if date is not None:
        body["date"] = date
    j = ok(c.call("POST", f"/trips/{trip}/meals", body, c.chair), 201)
    need("id" in j, "adding a meal gave no id")
    return j["id"]


def meals(c, trip, who=None):
    j = ok(c.call("GET", f"/trips/{trip}/meals", None, who or c.chair), 200)
    return j.get("meals") or []


def waiting_signup(c, trip, who):
    s, j = c.signup(trip, who)
    need(s == 200 and isinstance(j, dict) and j.get("status") == "waiting",
         f"a sign-up on a full trip was not put on the waiting list ({s} {j})")


def pack(c, trip, who):
    s, j = c.call("GET", f"/trips/{trip}/pack", None, who)
    need(s == 200 and isinstance(j, dict),
         f"GET /trips/{{id}}/pack for someone going on the trip answered {s}, not 200 with the pack")
    return j


def mate_names(view):
    return sorted(str(m.get("name")) for m in (view.get("mates") or []) if isinstance(m, dict))


def same_room(p, cab, when):
    need("room" in p and "mates" in p, f"the pack has no room or mates ({when})")
    need(p.get("room") == cab.get("room"),
         f"the pack's room is {p.get('room')!r} but GET /cabins shows {cab.get('room')!r} ({when})")
    need(isinstance(p.get("mates"), list) and mate_names(p) == mate_names(cab),
         f"the pack's mates {mate_names(p)} are not those on GET /cabins {mate_names(cab)} ({when})")


def text_of(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def my_trips(c, who, query=""):
    s, j = c.call("GET", "/me/trips" + query, None, who)
    return s, j


def my_entries(c, who, query=""):
    s, j = my_trips(c, who, query)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("trips"), list),
         f"GET /me/trips{query} answered {s}")
    return j["trips"]


def entry(c, who, trip):
    found = [e for e in my_entries(c, who) if isinstance(e, dict) and e.get("id") == trip]
    need(len(found) == 1, f"GET /me/trips does not list trip {trip} once for {who}")
    return found[0]


def sheet(c, trip):
    s, j = c.call("GET", f"/trips/{trip}/sheet", None, c.chair)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("text"), str) and j["text"].strip(),
         f"GET /trips/{{id}}/sheet for an organiser answered {s}, not 200 with a text")
    return j["text"]


def lines_with(text, word):
    return [(i, line) for i, line in enumerate(text.splitlines()) if re.search(rf"\b{re.escape(word)}\b", line)]


def cost(c, trip, body):
    j = ok(c.call("POST", f"/trips/{trip}/costs", body, c.chair), 201)
    need("id" in j, "adding a cost gave no id")
    return j["id"]


def cost_row(c, trip, cost_id):
    j = ok(c.call("GET", f"/trips/{trip}/costs", None, c.chair), 200)
    rows = [x for x in j.get("costs") or [] if isinstance(x, dict) and x.get("id") == cost_id]
    need(len(rows) == 1, f"cost {cost_id} is not in GET /trips/{{id}}/costs")
    return rows[0]


def number(value):
    m = re.search(r"\d+(?:\.\d+)?", str(value))
    return float(m.group(0)) if m else 0.0


def same_number(text, expected):
    try:
        return isinstance(text, str) and Decimal(text) == Decimal(expected)
    except InvalidOperation:
        return False


# --------------------------------------------------------------------------- 26 trip pack
@check(26, "a")
def t26a_trip_room_and_who_may_ask(c):
    a, b, w, x = c.members("Anouk Ashby", "Bertil Brook", "Wanda Wren", "Xavier Xu")
    t = c.trip(places=2, title="Hut weekend")
    meeting_point(c, t, "Car park by the church")
    c.fill(t, a, b)
    waiting_signup(c, t, w)
    rooms(c, t, ("Loft", 4))

    p = pack(c, t, a)
    trip = c.view(t, a)
    for field in ("title", "starts_at", "meeting_point"):
        need(field in p and p.get(field) == trip.get(field),
             f"the pack's {field} {p.get(field)!r} is not the trip's {trip.get(field)!r}")
    same_room(p, cabins(c, t, a), "after the rooms were set")
    # ticket 06: a member sees other members' names only in short form
    for other in (b, w, x):
        need(other.name not in json.dumps(p), f"the pack shows a member the full name of {other.name}")

    # a change of rooms shows at once
    rooms(c, t, ("Byre", 4))
    same_room(pack(c, t, a), cabins(c, t, a), "after the rooms changed")
    # ticket 03: while the room plan is held the member sees no room
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair))
    same_room(pack(c, t, a), cabins(c, t, a), "while the room plan is held")

    refused(c.call("GET", f"/trips/{t}/pack", None, x), 403)
    refused(c.call("GET", f"/trips/{t}/pack", None, w), 403)
    need(c.call("GET", "/trips/99999/pack", None, a)[0] == 404, "a pack for a trip that does not exist is not 404")


@check(26, "b")
def t26b_meals(c):
    a, b, cc = c.members("Anouk Ashby", "Bertil Brook", "Cosima Crane")
    t = c.trip(places=4, title="Hut weekend")
    c.fill(t, a, b, cc)
    porridge = add_meal(c, t, "Porridge", "dinner", "2027-01-21")
    stew = add_meal(c, t, "Stew", "dinner", "2027-01-20")
    soup = add_meal(c, t, "Soup", "dinner")
    ok(c.call("POST", f"/trips/{t}/meals/{stew}/attendance", {"eating": False}, a))
    ok(c.call("POST", f"/trips/{t}/meals/{porridge}/attendance", {"eating": True}, a))
    ok(c.call("POST", f"/trips/{t}/meals/{stew}/volunteer", {"role": "cook"}, b))

    p = pack(c, t, a)
    listed = meals(c, t, a)
    got = p.get("meals")
    need(isinstance(got, list) and all(isinstance(m, dict) for m in got), "the pack has no list of meals")
    need([m.get("id") for m in got] == [m.get("id") for m in listed],
         f"the pack's meals {[m.get('id') for m in got]} are not those of GET /meals in its order "
         f"{[m.get('id') for m in listed]}")
    by_id = {m.get("id"): m for m in got}
    for m in listed:
        for field in ("name", "kind", "date"):
            need(by_id[m["id"]].get(field) == m.get(field),
                 f"a meal's {field} in the pack is {by_id[m['id']].get(field)!r}, not {m.get(field)!r}")
    need(by_id[stew].get("eating") is False, "the pack says the caller eats a meal they said they would not eat")
    need(by_id[porridge].get("eating") is True, "the pack says the caller does not eat a meal they said they eat")
    need("cook_name" in by_id[soup] and by_id[soup].get("cook_name") is None,
         "a meal without a cook has no null cook_name in the pack")
    # ticket 06: a member sees the cook's name in short form
    need(by_id[stew].get("cook_name") == short(b.name),
         f"the cook's name in a member's pack is {by_id[stew].get('cook_name')!r}, not {short(b.name)!r}")

    # a new cook shows at once
    ok(c.call("POST", f"/trips/{t}/meals/{stew}/volunteer", {"role": "cook", "volunteer": False}, b))
    ok(c.call("POST", f"/trips/{t}/meals/{stew}/volunteer", {"role": "cook"}, cc))
    again = {m.get("id"): m for m in pack(c, t, a).get("meals") or [] if isinstance(m, dict)}
    need(again.get(stew, {}).get("cook_name") == short(cc.name),
         f"after a new cook the pack shows {again.get(stew, {}).get('cook_name')!r}, not {short(cc.name)!r}")


@check(26, "c")
def t26c_money(c):
    a, b = c.members("Anouk Ashby", "Bertil Brook")
    t = c.trip(places=3, title="Hut weekend")
    c.fill(t, a, b)
    names = {a.id: short(a.name), b.id: short(b.name)}

    p = pack(c, t, a)
    for field in ("owes_pence", "paid_pence", "balance_pence"):
        need(p.get(field) == 0, f"with no costs the pack's {field} is {p.get(field)!r}, not 0")
    need(p.get("pays") == [] and p.get("gets") == [], "with no costs the pack has payments, or no pays/gets lists")

    def compare(who, when):
        pk = pack(c, t, who)
        st = ok(c.call("GET", f"/trips/{t}/settlement", None, who), 200)
        mine = next((s for s in st.get("shares") or [] if isinstance(s, dict) and s.get("member_id") == who.id), {})
        for field in ("owes_pence", "paid_pence", "balance_pence"):
            need(pk.get(field) == mine.get(field, 0),
                 f"the pack's {field} is {pk.get(field)!r} but the settlement has {mine.get(field, 0)!r} ({when})")
        pays = sorted((names.get(x.get("to")), x.get("amount_pence")) for x in st.get("payments") or []
                      if isinstance(x, dict) and x.get("from") == who.id)
        gets = sorted((names.get(x.get("from")), x.get("amount_pence")) for x in st.get("payments") or []
                      if isinstance(x, dict) and x.get("to") == who.id)
        need(isinstance(pk.get("pays"), list) and isinstance(pk.get("gets"), list), "the pack has no pays or gets")
        got_pays = sorted((x.get("to_name"), x.get("amount_pence")) for x in pk["pays"] if isinstance(x, dict))
        got_gets = sorted((x.get("from_name"), x.get("amount_pence")) for x in pk["gets"] if isinstance(x, dict))
        # ticket 06: names in short form for a member
        need(got_pays == pays, f"the pack's pays {got_pays} are not the settlement's {pays} ({when})")
        need(got_gets == gets, f"the pack's gets {got_gets} are not the settlement's {gets} ({when})")
        text = json.dumps(pk)
        for other in (a, b):
            if other is not who:
                need(other.name not in text and other.email not in text and other.phone not in text,
                     "the pack shows a member another member's full name, email or phone")
        return pk

    cost(c, t, {"description": "Hut", "amount": "10.00", "paid_by": b.id})
    compare(a, "after a cost")
    compare(b, "after a cost, for the one who paid")
    # a new cost shows at once
    cost(c, t, {"description": "Taxi", "amount": "3.00", "paid_by": a.id})
    compare(a, "after a second cost")
    compare(b, "after a second cost, for the other member")


# --------------------------------------------------------------- 27 my trips by date and room
@check(27, "a")
def t27a_date_in_own_zone(c):
    bk, rt, ln = c.members("Bakyt Bek", "Rosa Ruiz", "Lena Lund")
    set_zone(c, bk, "Asia/Bishkek")
    set_zone(c, rt, "America/Tegucigalpa")
    t = c.trip(places=5, starts=at(2027, 5, 1, 3), title="Dawn walk")
    t2 = c.trip(places=5, starts=START, title="Winter walk")
    c.fill(t, bk, rt, ln)
    c.fill(t2, bk)
    for who, want in ((bk, "2027-05-01"), (rt, "2027-04-30"), (ln, "2027-05-01")):
        got = entry(c, who, t).get("date")
        need(got == want, f"GET /me/trips gives {who} the date {got!r} for a trip at 2027-05-01T03:00Z, not {want!r}")
    need(entry(c, bk, t2).get("date") == "2027-01-20", "a second trip has the wrong date on GET /me/trips")


@check(27, "b")
def t27b_filter_by_date(c):
    bk, rt = c.members("Bakyt Bek", "Rosa Ruiz")
    set_zone(c, bk, "Asia/Bishkek")
    set_zone(c, rt, "America/Tegucigalpa")
    t1 = c.trip(places=5, starts=at(2027, 5, 1, 3), title="Dawn walk")
    t2 = c.trip(places=5, starts=START, title="Winter walk")
    c.fill(t1, bk, rt)
    c.fill(t2, bk, rt)

    def ids(who, day):
        return {e.get("id") for e in my_entries(c, who, f"?date={day}") if isinstance(e, dict)}

    need(ids(rt, "2027-04-30") == {t1}, "?date=2027-04-30 does not list only the trip on that day for a Roatan member")
    need(ids(bk, "2027-04-30") == set(), "?date=2027-04-30 lists a trip that is on 1 May for a Bishkek member")
    need(ids(bk, "2027-05-01") == {t1}, "?date=2027-05-01 does not list only the trip on that day for a Bishkek member")
    need(ids(rt, "2027-05-01") == set(), "?date=2027-05-01 lists a trip that is on 30 April for a Roatan member")
    need(ids(bk, "2027-01-20") == {t2}, "?date=2027-01-20 does not list only the trip on that day")
    for bad in ("tomorrow", "2027-02-30"):
        refused(my_trips(c, bk, f"?date={bad}"), 400)


@check(27, "c")
def t27c_room_and_what_still_holds(c):
    a, b, w = c.members("Anouk Ashby", "Bertil Brook", "Wanda Wren")
    t1 = c.trip(places=2, starts=START, title="Hut weekend")
    t2 = c.trip(places=3, starts=START + days(3), title="Day walk")
    rooms(c, t1, ("Loft", 4))
    c.fill(t2, a)
    c.fill(t1, a, b)
    waiting_signup(c, t1, w)

    rows = my_entries(c, a)
    need(all(isinstance(e, dict) and "room" in e for e in rows), "entries in GET /me/trips have no room")
    need([e.get("id") for e in rows] == [t1, t2], "GET /me/trips is not the caller's trips, soonest first")
    need(rows[0].get("room") == cabins(c, t1, a).get("room"),
         f"the room on GET /me/trips is {rows[0].get('room')!r}, not as GET /cabins shows it")
    need(rows[1].get("room") is None, "a trip without rooms has a room on GET /me/trips")
    need(all(e.get("status") == "going" for e in rows), "a member going does not have status going")

    we = entry(c, w, t1)
    need(we.get("status") == "waiting" and we.get("position") == 1,
         "a waiting member's entry lost its status or position")
    need(we.get("room") == cabins(c, t1, w).get("room"), "a waiting member's room is not as GET /cabins shows it")

    ok(c.call("POST", f"/trips/{t1}/cabins/hold", {}, c.chair))
    need(entry(c, a, t1).get("room") == cabins(c, t1, a).get("room"),
         "while the room plan is held GET /me/trips shows a room GET /cabins does not")


# ----------------------------------------------------------------------- 28 trip sheet
@check(28, "a", config={"trip_sheet_hour": 18, "club_contact": "desk@club.example"})
def t28a_sent_at_club_hour_to_contacts(c):
    olive = c.member("Olive Oak", organiser=True)
    pete = c.member("Pete Pine", organiser=True)
    set_zone(c, olive, "Asia/Bishkek")
    a, = c.members("Anouk Ashby")
    t1 = c.trip(places=3, starts=START, title="Ridge walk")
    contacts(c, t1, olive)
    c.fill(t1, a)
    t2 = c.trip(places=3, starts=START + days(1), title="Valley walk")
    contacts(c, t2, pete)
    ok(c.call("DELETE", f"/members/{pete.id}", None, c.chair))
    mark = c.mark()

    def sheets():
        return c.since(mark, kind="trip_sheet")

    # 18:00 where the contact is (Bishkek) is not the club's 18:00
    c.set_now(at(2027, 1, 19, 12, 30))
    c.quiet()
    need(not sheets(), "a trip sheet went out at the hour in the contact's own time zone")
    c.set_now(at(2027, 1, 19, 17, 58))
    c.quiet(2)
    need(not sheets(), "a trip sheet went out before its hour")
    c.set_now(at(2027, 1, 19, 18, 0, ) + minutes(1))
    need(c.wait(lambda: sheets()), "no trip_sheet mail at the set hour on the day before the trip")
    c.quiet(2)
    need(addresses([m.get("to") for m in sheets()]) == addresses(olive.email) and len(sheets()) == 1,
         f"the trip sheet did not go once to the trip's contact only: {[m.get('to') for m in sheets()]}")
    c.set_now(at(2027, 1, 19, 21))
    c.quiet(2)
    need(len(sheets()) == 1, "the trip sheet was sent more than once")
    # ticket 08: with no contact still an organiser it goes to the club contact
    c.set_now(at(2027, 1, 20, 18) + minutes(1))
    need(c.wait(lambda: c.since(mark, "desk@club.example", "trip_sheet")),
         "a trip whose contact is no longer an organiser sent no trip sheet to the club contact")
    c.quiet(2)
    tos = [str(m.get("to")).strip().lower() for m in sheets()]
    need(sorted(tos) == sorted([olive.email, "desk@club.example"]),
         f"the trip sheets went to {tos}, not once to the contact and once to the club contact")


@check(28, "b", tags=("wording",), config={"trip_sheet_hour": 18})
def t28b_sheet_lists_people(c):
    a, b, cc, x = c.members("Anouk Ashby", "Bertil Brook", "Cosima Crane", "Xavier Xu")
    t = c.trip(places=6, title="Hut weekend")
    meeting_point(c, t, "Car park by the church")
    rooms(c, t, ("Loft", 2), ("Byre", 1))
    s, _ = c.signup(t, a, guest_name="Gus Gale")
    need(s == 200, f"a sign-up with a guest was refused ({s})")
    c.fill(t, b, cc)

    text = sheet(c, t)
    need("Hut weekend" in text, "the trip sheet does not have the trip's title")
    need("Car park by the church" in text, "the trip sheet does not have the meeting point")
    cab = cabins(c, t, c.chair)
    room_of = {o.get("member_id"): r.get("name") for r in cab.get("rooms") or [] for o in r.get("occupants") or []}
    at_line = []
    for p in (a, b, cc):
        found = lines_with(text, first(p.name))
        need(found, f"the trip sheet has no line for {p.name}")
        i, line = found[0]
        at_line.append(i)
        want = room_of.get(p.id) or "no room"
        need(want in line, f"the line for {p.name} does not say {want!r}: {line!r}")
    need(re.search(r"\+\s*Gus Gale", lines_with(text, first(a.name))[0][1]),
         "the line for a member with a guest does not have + <guest name>")
    need(at_line == sorted(at_line), "the people on the trip sheet are not in sign-up order")
    for p in (a, b, cc):
        need(p.email not in text and p.phone not in text, "the trip sheet holds a member's email or phone")
    need(c.call("GET", f"/trips/{t}/sheet", None, x)[0] == 403, "a member was not refused the trip sheet with 403")


@check(28, "c", tags=("wording",), config={"trip_sheet_hour": 18})
def t28c_diets_as_totals(c):
    a, b, cc, d = c.members("Anouk Ashby", "Bertil Brook", "Cosima Crane", "Dora Dale")
    ok(c.call("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, a))
    ok(c.call("PUT", "/diet", {"diet": "vegetarian", "allergies": ["shellfish"]}, b))
    ok(c.call("PUT", "/diet", {"diet": "none"}, cc))
    ok(c.call("PUT", "/diet", {"diet": "none"}, d))
    t = c.trip(places=6, title="Hut weekend")
    c.fill(t, a, b, cc, d)

    text = sheet(c, t)
    diets = re.search(r"Diets:([^\n]*)", text)
    need(diets, "the trip sheet has no Diets: line")
    for word, n in (("vegan", 1), ("vegetarian", 1), ("none", 2)):
        need(re.search(rf"(?<![\w-]){word}:?\s*{n}\b", diets.group(1)),
             f"the Diets: line does not have '{word} {n}': {diets.group(0)!r}")
    allergies = re.search(r"Allergies:([^\n]*)", text)
    need(allergies and "peanut" in allergies.group(1) and "shellfish" in allergies.group(1),
         "the Allergies: line does not have the allergies of the people going")
    # ticket 07: diets and allergies only as totals, never beside a name
    for p in (a, b, cc, d):
        found = lines_with(text, first(p.name))
        need(found, f"the trip sheet has no line for {p.name}")
        for _, line in found:
            need(not re.search(r"vegan|vegetarian|peanut|shellfish", line, re.I),
                 f"the trip sheet puts a diet or allergy beside a name: {line!r}")

    t2 = c.trip(places=3, starts=START + days(2), title="Day walk")
    c.fill(t2, cc)
    need(re.search(r"Allergies:\s*none\b", sheet(c, t2)), "a trip with no allergies does not say Allergies: none")


# ----------------------------------------------------------------------- 29 exchange rates
RATES = {"KGS": 0.0091, "HNL": 0.0302}


@check(29, "a", config={"exchange_rates": RATES})
def t29a_club_rate_used(c):
    a, = c.members("Anouk Ashby")
    t = c.trip(places=3)
    c.fill(t, a)
    s, j = c.call("POST", f"/trips/{t}/costs", {"description": "Yurt", "foreign_amount": "1500",
                                                "currency": "KGS", "paid_by": a.id}, c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j,
         f"a cost in KGS with no rate, where the club has a KGS rate, answered {s}")
    row = cost_row(c, t, j["id"])
    need(row.get("amount_pence") == 1365, f"1500 KGS at the club's 0.0091 is not 1365 pence but {row.get('amount_pence')!r}")
    need(same_number(row.get("rate"), "0.0091"), f"the cost's rate is {row.get('rate')!r}, not the club's rate as text")
    need(row.get("currency") == "KGS", "the cost's currency is not KGS")


@check(29, "b", config={"exchange_rates": RATES})
def t29b_rounding_and_no_rate(c):
    a, = c.members("Anouk Ashby")
    t = c.trip(places=3)
    c.fill(t, a)
    s, j = c.call("POST", f"/trips/{t}/costs", {"description": "Boat", "foreign_amount": "25.00",
                                                "currency": "HNL", "paid_by": a.id}, c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j,
         f"a cost in HNL with no rate, where the club has an HNL rate, answered {s}")
    # ticket 05: an exact half penny is rounded down
    got = cost_row(c, t, j["id"]).get("amount_pence")
    need(got == 75, f"25.00 HNL at the club's 0.0302 (75.5 pence) was kept as {got!r}, not 75")
    refused(c.call("POST", f"/trips/{t}/costs", {"description": "Taxi", "foreign_amount": "20",
                                                 "currency": "EUR", "paid_by": a.id}, c.chair), 400)
    k = cost(c, t, {"description": "Bus", "foreign_amount": "1000", "currency": "KGS", "rate": "0.01",
                    "paid_by": a.id})
    row = cost_row(c, t, k)
    need(row.get("amount_pence") == 1000 and same_number(row.get("rate"), "0.01"),
         "a rate given with the cost was not used")


@check(29, "c", config={"exchange_rates": RATES})
def t29c_rates_list_and_kept_rate(c):
    a, = c.members("Anouk Ashby")
    s, j = c.call("GET", "/rates", None, a)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("rates"), dict),
         f"GET /rates for a member answered {s}")
    need(set(j["rates"]) == set(RATES) and all(same_number(j["rates"][k], str(v)) for k, v in RATES.items()),
         f"GET /rates gave {j['rates']}, not the club's rates as text")
    t = c.trip(places=3)
    c.fill(t, a)
    k = cost(c, t, {"description": "Yurt", "foreign_amount": "1500", "currency": "KGS", "paid_by": a.id})

    (c.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 0.02, "HNL": 0.0302}}))
    c.restart()
    for p in (a, c.chair):
        p.session = None
    s, j = c.call("GET", "/rates", None, a)
    need(s == 200 and isinstance(j, dict) and same_number((j.get("rates") or {}).get("KGS"), "0.02"),
         "GET /rates does not show the new setting after a restart")
    row = cost_row(c, t, k)
    need(row.get("amount_pence") == 1365 and same_number(row.get("rate"), "0.0091"),
         "a change of the club's rate changed a cost already recorded")


# ------------------------------------------------------------------------- 30 meal moved
def lakeside(c, waiting=False):
    a, b, w = c.members("Anouk Ashby", "Bertil Brook", "Wanda Wren")
    t = c.trip(places=2, title="Lakeside weekend")
    c.fill(t, a, b)
    if waiting:
        waiting_signup(c, t, w)
    return t, a, b, w


def moved(c, mark, who):
    return c.since(mark, who, "meal_moved")


@check(30, "a", tags=("wording",))
def t30a_mail_names_meal_trip_and_day(c):
    t, a, b, _ = lakeside(c)
    m = add_meal(c, t, "Barbecue", date="2027-01-20")
    mark = c.mark()
    ok(c.call("PATCH", f"/trips/{t}/meals/{m}", {"date": "2027-01-21"}, c.chair))
    for p in (a, b):
        need(c.wait(lambda: moved(c, mark, p)), f"{p.name}, going on the trip, got no meal_moved mail")
    c.quiet(2)
    for p in (a, b):
        got = moved(c, mark, p)
        need(len(got) == 1, f"{p.name} got {len(got)} meal_moved mails, not one")
        text = text_of(got[0])
        for word in ("Barbecue", "Lakeside weekend", "Thursday 21 January 2027"):
            need(word in text, f"the meal_moved mail does not have {word!r}")


@check(30, "b")
def t30b_who_and_when_not(c):
    t, a, b, w = lakeside(c, waiting=True)
    bbq = add_meal(c, t, "Barbecue", date="2027-01-20")
    picnic = add_meal(c, t, "Picnic")
    mark = c.mark()
    ok(c.call("PATCH", f"/trips/{t}/meals/{bbq}", {"date": "2027-01-21"}, c.chair))
    need(c.wait(lambda: moved(c, mark, a) and moved(c, mark, b)),
         "moving a meal to another day sent no meal_moved mail to the people going")
    c.quiet(2)
    # ticket 03: someone only waiting gets no mail about the trip's meals
    need(not moved(c, mark, w), "a member only on the waiting list got a meal_moved mail")

    mark = c.mark()
    ok(c.call("PATCH", f"/trips/{t}/meals/{picnic}", {"date": "2027-01-21"}, c.chair))
    ok(c.call("PATCH", f"/trips/{t}/meals/{bbq}", {"date": "2027-01-21"}, c.chair))
    ok(c.call("PATCH", f"/trips/{t}/meals/{bbq}", {"name": "Barbecue"}, c.chair))
    ok(c.call("PATCH", f"/trips/{t}/meals/{bbq}", {"date": None}, c.chair))
    c.quiet()
    need(not c.since(mark, kind="meal_moved"),
         "a meal_moved mail went out for a date given, kept or cleared")


@check(30, "c", tags=("wording",))
def t30c_skippers_eat_again(c):
    t, a, b, _ = lakeside(c)
    m = add_meal(c, t, "Barbecue", date="2027-01-20")
    ok(c.call("POST", f"/trips/{t}/meals/{m}/attendance", {"eating": False}, a))

    def state():
        meal = next((x for x in meals(c, t) if x.get("id") == m), {})
        items = ok(c.call("GET", f"/trips/{t}/shopping", None, c.chair), 200).get("items") or []
        rice = sum(number(i.get("quantity")) for i in items if isinstance(i, dict) and i.get("item") == "rice")
        return meal, rice

    before, rice0 = state()
    mark = c.mark()
    ok(c.call("PATCH", f"/trips/{t}/meals/{m}", {"date": "2027-01-21"}, c.chair))
    after, rice1 = state()
    need(after.get("date") == "2027-01-21", "GET /meals does not show the new date")
    need(isinstance(before.get("headcount"), int) and after.get("headcount") == before["headcount"] + 1,
         f"the headcount went from {before.get('headcount')} to {after.get('headcount')}, "
         "not counting again someone who had said they would not eat")
    need(rice1 > rice0, "the shopping list does not count again someone who had said they would not eat")

    line = "Please tell us again if you will not eat it."
    need(c.wait(lambda: moved(c, mark, a) and moved(c, mark, b)), "the people going got no meal_moved mail")
    need(any(line in str(x.get("body", "")) for x in moved(c, mark, a)),
         "the meal_moved mail to someone who had said they would not eat lacks the line asking them again")
    need(not any(line in str(x.get("body", "")) for x in moved(c, mark, b)),
         "the meal_moved mail to someone who was eating asks them again")
