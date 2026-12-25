"""Checks for tickets 11 to 15: edit a member, reminders in own time, meal dates, my trips,
cost categories."""
from datetime import datetime

from lib import *  # noqa: F401,F403


# ------------------------------------------------------------------------------------ helpers
def when(value):
    """A time written like other times, as an aware datetime, or None."""
    try:
        return datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def zoned_member(c, name, zone):
    """Add a member with a time zone (ticket 01: POST /members accepts `timezone`)."""
    c.people += 1
    p = Person(name, name.lower().replace(" ", ".") + "@members.example", f"07700 8{c.people:05d}")
    j = ok(c.call("POST", "/members", {"email": p.email, "name": p.name, "phone": p.phone,
                                       "organiser": False, "timezone": zone}, c.chair), 201)
    need("id" in j, "adding a member gave no id")
    p.id = j["id"]
    return p


def me(c, who):
    return ok(c.call("GET", "/me", None, who), 200)


def going_entry(c, trip, member):
    for e in c.view(trip).get("going") or []:
        if e.get("member_id") == member.id:
            return e
    raise Fail(f"{member} is not in `going` on the organiser's view of the trip")


# ---------------------------------------------------------------------- 11 edit a member
@check(11, "a")
def edit_member_details(c):
    """Name, phone and time zone are changed by an organiser; members may not; a bad zone is refused."""
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=2)
    c.fill(t, a)
    path = f"/members/{a.id}"
    ok(c.call("PATCH", path, {"name": "Anna Birch", "phone": "07700 911111"}, c.chair), 200)
    e = going_entry(c, t, a)
    need(e.get("name") == "Anna Birch" and e.get("phone") == "07700 911111",
         "after PATCH /members/{id} the trip does not show the new name and phone")
    ok(c.call("PATCH", path, {"timezone": "Asia/Bishkek"}, c.chair), 200)
    mine = me(c, a)
    need(mine.get("timezone") == "Asia/Bishkek" and mine.get("name") == "Anna Birch",
         "GET /me does not show the time zone and name an organiser set")
    # checked as when a member is added (ticket 01): an unknown zone or a non-text value is 400
    refused(c.call("PATCH", path, {"timezone": "Mars/Olympus_Mons"}, c.chair), 400)
    refused(c.call("PATCH", path, {"timezone": 5}, c.chair), 400)
    need(me(c, a).get("timezone") == "Asia/Bishkek", "a refused time zone changed the member")
    ok(c.call("PATCH", path, {"timezone": None}, c.chair), 200)
    need(me(c, a).get("timezone") is None, "null did not clear the member's time zone")
    need(c.call("PATCH", path, {"name": "Someone Else"}, b)[0] == 403,
         "a member who is not an organiser could edit a member")
    need(going_entry(c, t, a).get("name") == "Anna Birch", "a member's refused edit changed the name")


@check(11, "b")
def edit_member_email_clash_and_missing(c):
    """Another member's address (any case, spaces) is 409; one's own written differently is fine;
    a member who does not exist or was removed is 404."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    path = f"/members/{a.id}"
    ok(c.call("PATCH", path, {"email": "Anna.ASH@Members.example"}, c.chair), 200)
    refused(c.call("PATCH", path, {"email": " BELLA.Brook@Members.example  "}, c.chair), 409)
    refused(c.call("PATCH", path, {"email": "bella.brook@members.example"}, c.chair), 409)
    need(c.call("PATCH", "/members/99999", {"name": "No One"}, c.chair)[0] == 404,
         "editing a member who does not exist did not answer 404")
    ok(c.call("DELETE", f"/members/{k.id}", None, c.chair), 200)
    need(c.call("PATCH", f"/members/{k.id}", {"name": "Gone"}, c.chair)[0] == 404,
         "editing a removed member did not answer 404")


@check(11, "c")
def edit_member_new_address_logs_in(c):
    """After a change of address the login link goes to the new one, the old one cannot log in,
    and the bookings stay."""
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=1)
    c.fill(t, a, b)
    old, new = a.email, "anna.birch@elsewhere.example"
    ok(c.call("PATCH", f"/members/{a.id}", {"email": new}, c.chair), 200)
    a.email, a.session = new, None
    c.login(a)   # needs a login mail to the new address
    need(c.going(t) == [a.id] and c.waiting(t) == [b.id], "a change of address changed the bookings")
    need((c.view(t, a).get("me") or {}).get("status") == "going",
         "after logging in with the new address the member's booking is not theirs")
    mark = c.mark()
    s, _ = c.call("POST", "/login/request", {"email": old})
    c.quiet(2)
    need(not c.since(mark, old, "login"), "the old address was still sent a login link")


# ---------------------------------------------------------------- 12 reminders in own time
MAY3 = at(2027, 5, 3, 3)          # Bishkek 3 May 09:00, Roatan 2 May 21:00, London 3 May 04:00
BISHKEK_DUE = at(2027, 5, 1, 3)   # 1 May 09:00 in Bishkek
ROATAN_DUE = at(2027, 4, 30, 15)  # 30 April 09:00 in Roatan (trip date there: 2 May)
LONDON_DUE = at(2027, 5, 1, 8)    # 1 May 09:00 London summer time


@check(12, "a")
def reminder_at_nine_in_own_zone(c):
    """A member with a zone is reminded at 09:00 there; one without, at 09:00 London as before;
    a change of zone after the reminder does not remind again."""
    k = zoned_member(c, "Kanat Bek", "Asia/Bishkek")
    l, = c.members("Lena London")
    t = c.trip(places=4, starts=MAY3)
    c.fill(t, k, l)
    c.set_now(BISHKEK_DUE - minutes(10))
    c.quiet(2.5)
    need(not c.reminders(k), "the Bishkek member was reminded before 09:00 Bishkek time")
    c.set_now(BISHKEK_DUE + minutes(1))
    need(c.wait(lambda: c.reminders(k)),
         "the Bishkek member was not reminded at 09:00 Bishkek time two days before the trip")
    need(not c.reminders(l), "the member with no time zone was reminded before 09:00 London time")
    # the Bishkek member now clears their zone: their London time is still ahead, but no second mail
    ok(c.call("PATCH", "/me", {"timezone": None}, k), 200)
    c.set_now(LONDON_DUE + minutes(1))
    need(c.wait(lambda: c.reminders(l)), "the member with no time zone was not reminded at 09:00 London")
    c.quiet(2.5)
    need(len(c.reminders(k)) == 1, "a member was reminded twice for one trip after changing time zone")
    need(len(c.reminders(l)) == 1, "a member was reminded twice for one trip")


@check(12, "b")
def reminder_counts_days_from_own_date(c):
    """R1: the trip's date is the date where the member is, so a Roatan member, for whom the trip
    is on 2 May, is reminded at 09:00 on 30 April Roatan time."""
    r = zoned_member(c, "Rosa Roatan", "America/Tegucigalpa")
    l, = c.members("Lena London")
    t = c.trip(places=4, starts=MAY3)
    c.fill(t, r, l)
    c.set_now(ROATAN_DUE - minutes(10))
    c.quiet(2.5)
    need(not c.reminders(r), "the Roatan member was reminded before 09:00 on 30 April Roatan time")
    c.set_now(ROATAN_DUE + minutes(1))
    need(c.wait(lambda: c.reminders(r)),
         "the Roatan member was not reminded at 09:00 Roatan time two days before their trip date (30 April)")
    need(not c.reminders(l), "the member with no time zone was reminded on 30 April")
    c.set_now(at(2027, 5, 1, 15, 1))   # 09:00 on 1 May in Roatan: the date of a London calendar
    c.quiet(2.5)
    need(len(c.reminders(r)) == 1, "the Roatan member was reminded twice")


@check(12, "c")
def reminder_at_on_going_entries(c):
    """Each `going` entry on an organiser's GET /trips/{id} has `reminder_at`, worked out per member."""
    k = zoned_member(c, "Kanat Bek", "Asia/Bishkek")
    r = zoned_member(c, "Rosa Roatan", "America/Tegucigalpa")
    l, = c.members("Lena London")
    t = c.trip(places=4, starts=MAY3)
    c.fill(t, k, r, l)
    want = {k.id: BISHKEK_DUE, r.id: ROATAN_DUE, l.id: LONDON_DUE}
    got = {e.get("member_id"): e.get("reminder_at") for e in c.view(t).get("going") or []}
    need(all(m in got and got[m] is not None for m in want), "`going` entries have no `reminder_at`")
    for m, due in want.items():
        need(when(got[m]) == due, f"reminder_at for member {m} is {got[m]}, not {iso(due)}")
    need(all(str(v).endswith("Z") for v in got.values()), "reminder_at is not written in UTC like other times")


# ------------------------------------------------------------------------------ 13 meal dates
def meal_body(name, **extra):
    b = {"name": name, "kind": "dinner", "ingredients": [{"item": "rice", "per_person": 100, "unit": "g"}]}
    b.update(extra)
    return b


def add_meal(c, t, name, **extra):
    j = ok(c.call("POST", f"/trips/{t}/meals", meal_body(name, **extra), c.chair), 201)
    need("id" in j, "adding a meal gave no id")
    return j["id"]


def meals(c, t, query="", who=None):
    j = ok(c.call("GET", f"/trips/{t}/meals{query}", None, who or c.chair), 200)
    need(isinstance(j.get("meals"), list), "GET /trips/{id}/meals has no `meals` list")
    return j["meals"]


@check(13, "a")
def meal_date_set_cleared_refused(c):
    """`date` is taken on POST and PATCH, shown on each meal, null clears it, a non-date is 400."""
    t = c.trip(places=3)
    m1 = add_meal(c, t, "Curry", date="2027-01-20")
    m2 = add_meal(c, t, "Stew")
    rows = {m.get("id"): m for m in meals(c, t)}
    need(rows.get(m1, {}).get("date") == "2027-01-20", "a meal added with a date does not show it")
    need("date" in rows.get(m2, {}) and rows[m2]["date"] is None, "a meal added without a date does not show null")
    ok(c.call("PATCH", f"/trips/{t}/meals/{m2}", {"date": "2027-01-21"}, c.chair), 200)
    ok(c.call("PATCH", f"/trips/{t}/meals/{m1}", {"date": None}, c.chair), 200)
    rows = {m.get("id"): m for m in meals(c, t)}
    need(rows[m2].get("date") == "2027-01-21", "PATCH did not set a meal's date")
    need(rows[m1].get("date", "missing") is None, "PATCH with null did not clear a meal's date")
    for bad in ("2027-02-30", "tomorrow", "20270121", 20270121):
        refused(c.call("PATCH", f"/trips/{t}/meals/{m2}", {"date": bad}, c.chair), 400)
    refused(c.call("POST", f"/trips/{t}/meals", meal_body("Soup", date="2027-13-01"), c.chair), 400)
    need({m.get("id"): m for m in meals(c, t)}[m2].get("date") == "2027-01-21",
         "a refused date changed the meal")
    need(len(meals(c, t)) == 2, "a meal with a refused date was added")


@check(13, "b")
def meal_order_and_date_filter(c):
    """Dated meals first, earliest first, then undated, each in order added; ?date= lists one day."""
    t = c.trip(places=3)
    m1 = add_meal(c, t, "Lunch")
    m2 = add_meal(c, t, "Dinner two", date="2027-01-21")
    m3 = add_meal(c, t, "Breakfast", date="2027-01-20")
    m4 = add_meal(c, t, "Snack")
    m5 = add_meal(c, t, "Dinner one", date="2027-01-20")
    order = [m.get("id") for m in meals(c, t)]
    need(order == [m3, m5, m2, m1, m4],
         f"meals are listed as {order}, not dated first by date, then undated, each in order added")
    on20 = {m.get("id") for m in meals(c, t, "?date=2027-01-20")}
    need(on20 == {m3, m5}, f"?date=2027-01-20 listed meals {sorted(on20)}, not only the two on that day")
    need(meals(c, t, "?date=2027-01-22") == [], "?date= for a day with no meals listed some")
    need(c.call("GET", f"/trips/{t}/meals?date=Saturday", None, c.chair)[0] == 400,
         "?date= that is not a date was not refused with 400")
    need(c.call("GET", f"/trips/{t}/meals?date=2027-02-30", None, c.chair)[0] == 400,
         "?date=2027-02-30 was not refused with 400")


@check(13, "c", tags=("export",))
def meal_date_in_export(c):
    """The export carries each meal's date; an export made before the change loads, meals undated."""
    t = c.trip(places=3)
    m1 = add_meal(c, t, "Curry", date="2027-01-21")
    m2 = add_meal(c, t, "Stew")
    d = reloaded(c, export(c))
    try:
        rows = {m.get("id"): m for m in meals(d, t)}
        need(rows.get(m1, {}).get("date") == "2027-01-21", "a meal's date was lost in export and import")
        need(m2 in rows and rows[m2].get("date", "missing") is None, "an undated meal came back with a date")
    finally:
        d.close()
    d = reloaded(c, old_export())
    try:
        old = meals(d, 1)
        need(old and all("date" in m and m["date"] is None for m in old),
             "the meals of an export made before the change do not show a null date")
    finally:
        d.close()


# --------------------------------------------------------------------------------- 14 my trips
def my_trips(c, who):
    j = ok(c.call("GET", "/me/trips", None, who), 200)
    need(isinstance(j.get("trips"), list), "GET /me/trips has no `trips` list")
    return j["trips"]


def new_trip(c, starts, title, places=1, meeting_point=None):
    body = {"title": title, "starts_at": iso(starts), "places": places}
    if meeting_point is not None:
        body["meeting_point"] = meeting_point
    j = ok(c.call("POST", "/trips", body, c.chair), 201)
    return j["id"]


@check(14, "a")
def my_trips_which_and_order(c):
    """Booked trips not started and not cancelled, soonest first; nobody else's."""
    a, b = c.members("Anna Ash", "Bella Brook")
    later = c.trip(places=1, starts=START + days(5), title="Later")
    sooner = c.trip(places=1, starts=START, title="Sooner")
    off = c.trip(places=2, starts=START + days(2), title="Off")
    c.trip(places=2, starts=START + days(3), title="Not mine")
    c.fill(later, b, a)
    c.fill(sooner, a)
    c.fill(off, a)
    ok(c.call("POST", f"/trips/{off}/cancel", None, c.chair), 200)
    ids = [r.get("id") for r in my_trips(c, a)]
    need(ids == [sooner, later], f"my trips are {ids}, not the booked, uncancelled trips soonest first")
    need([r.get("id") for r in my_trips(c, b)] == [later], "another member's trips are wrong")
    need(my_trips(c, c.chair) == [], "someone with no bookings has trips listed")
    c.set_now(START + hours(1))
    need([r.get("id") for r in my_trips(c, a)] == [later], "a trip that has started is still listed")


@check(14, "b")
def my_trips_entry_fields(c):
    """Each entry has id, title, starts_at, meeting_point (ticket 02) and status; a waiting entry
    has its position; status is the same as me.status on GET /trips/{id}."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    full = new_trip(c, START + days(1), "Ridge walk", places=1, meeting_point="Bridge")
    open_ = new_trip(c, START, "Valley walk", places=3, meeting_point="Car park by the church")
    c.fill(full, b, k, a)
    c.fill(open_, a)
    rows = {r.get("id"): r for r in my_trips(c, a)}
    need(set(rows) == {full, open_}, "my trips do not list both trips I am booked on")
    g, w = rows[open_], rows[full]
    need(g.get("title") == "Valley walk" and when(g.get("starts_at")) == START
         and g.get("meeting_point") == "Car park by the church" and g.get("status") == "going",
         f"the entry for a trip I am going on is wrong: {g}")
    need(w.get("title") == "Ridge walk" and when(w.get("starts_at")) == START + days(1)
         and w.get("meeting_point") == "Bridge" and w.get("status") == "waiting",
         f"the entry for a trip I am waiting for is wrong: {w}")
    need(w.get("position") == 2, f"my place in the waiting list shows as {w.get('position')}, not 2")
    for tid, row in rows.items():
        st = (c.view(tid, a).get("me") or {}).get("status")
        need(st == row.get("status"), f"status {row.get('status')} is not me.status {st} on GET /trips/{tid}")
    need(my_trips(c, k)[0].get("position") == 1, "the first person waiting does not have position 1")


@check(14, "c")
def my_trips_follow_the_booking(c):
    """When a place frees up, the entries move: going, or offered (then accepted), and the next
    person's position counts from 1; a member who dropped out no longer has the trip."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = c.trip(places=1)
    c.fill(t, b, k, a)
    need([r.get("status") for r in my_trips(c, k)] == ["waiting"], "a waiting member's entry is not `waiting`")
    ok(c.dropout(t, b), 200)
    need(my_trips(c, b) == [], "a member who dropped out still has the trip listed")
    row = my_trips(c, k)[0]
    st = row.get("status")
    need(st in ("going", "offered"), f"the first person waiting shows {st} once a place is free")
    need(st == (c.view(t, k).get("me") or {}).get("status"), "my trips and me.status disagree")
    if st == "offered":
        need(isinstance(row.get("position"), int) and row["position"] >= 1,
             "an offered entry has no position counted from 1")
        ok(c.accept(t, k), 200)
        need(my_trips(c, k)[0].get("status") == "going", "after accepting, the entry is not `going`")
    row = my_trips(c, a)[0]
    need(row.get("status") == "waiting" and row.get("position") == 1,
         f"the next person waiting shows {row.get('status')} at {row.get('position')}, not waiting at 1")


# --------------------------------------------------------------------------- 15 cost categories
def costs(c, t, query=""):
    j = ok(c.call("GET", f"/trips/{t}/costs{query}", None, c.chair), 200)
    need(isinstance(j.get("costs"), list), "GET /trips/{id}/costs has no `costs` list")
    return j


def add_cost(c, t, paid_by, **body):
    j = ok(c.call("POST", f"/trips/{t}/costs", dict(body, paid_by=paid_by), c.chair), 201)
    need("id" in j, "adding a cost gave no id")
    return j["id"]


def costed_trip(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=3)
    c.fill(t, a)
    return t, a


@check(15, "a")
def cost_category_set_cleared_refused(c):
    """`category` is taken on POST and PATCH, shown on each cost, null by default and clears it;
    anything else is 400."""
    t, a = costed_trip(c)
    x = add_cost(c, t, a.id, description="Bread", amount="4.20", category="food")
    y = add_cost(c, t, a.id, description="Map", amount="3.00")
    rows = {r.get("id"): r for r in costs(c, t)["costs"]}
    need(rows.get(x, {}).get("category") == "food", "a cost added with a category does not show it")
    need("category" in rows.get(y, {}) and rows[y]["category"] is None, "a cost without a category does not show null")
    for cat in ("travel", "beds", "other"):
        ok(c.call("PATCH", f"/trips/{t}/costs/{y}", {"category": cat}, c.chair), 200)
        need({r.get("id"): r for r in costs(c, t)["costs"]}[y].get("category") == cat,
             f"PATCH did not set the category {cat}")
    ok(c.call("PATCH", f"/trips/{t}/costs/{x}", {"category": None}, c.chair), 200)
    need({r.get("id"): r for r in costs(c, t)["costs"]}[x].get("category", "missing") is None,
         "PATCH with null did not clear the category")
    refused(c.call("PATCH", f"/trips/{t}/costs/{y}", {"category": "drink"}, c.chair), 400)
    refused(c.call("PATCH", f"/trips/{t}/costs/{y}", {"category": 3}, c.chair), 400)
    refused(c.call("POST", f"/trips/{t}/costs", {"description": "Wine", "amount": "9.00",
                                                 "paid_by": a.id, "category": "drink"}, c.chair), 400)
    after = costs(c, t)["costs"]
    need(len(after) == 2 and {r.get("id"): r for r in after}[y].get("category") == "other",
         "a refused category changed or added a cost")


@check(15, "b")
def cost_category_totals_and_filter(c):
    """category_totals_pence adds up each category (none under `uncategorised`), a converted cost
    (ticket 05) by its pence; ?category= lists one category with its own total; unknown is 400."""
    t, a = costed_trip(c)
    f1 = add_cost(c, t, a.id, description="Food shop", amount="10.00", category="food")
    f2 = add_cost(c, t, a.id, description="Milk", amount=2.5, category="food")
    add_cost(c, t, a.id, description="Map", amount="7.00")
    need(isinstance(costs(c, t).get("category_totals_pence"), dict),
         "GET /trips/{id}/costs has no `category_totals_pence`")
    add_cost(c, t, a.id, description="Bus", foreign_amount="1500", currency="KGS", rate="0.0091",
             category="travel")
    want = {"food": 1250, "travel": 1365, "uncategorised": 700}
    j = costs(c, t)
    totals = j.get("category_totals_pence")
    need(all(totals.get(k) == v for k, v in want.items())
         and all(v == 0 for k, v in totals.items() if k not in want),
         f"category_totals_pence is {totals}, not {want}")
    need(j.get("total_pence") == 3315, "the total of all costs is wrong")
    food = costs(c, t, "?category=food")
    need({r.get("id") for r in food["costs"]} == {f1, f2}, "?category=food does not list only the food costs")
    need(food.get("total_pence") == 1250, f"?category=food has total_pence {food.get('total_pence')}, not 1250")
    ft = food.get("category_totals_pence") or {}
    need(all(ft.get(k) == v for k, v in want.items()), "with ?category=, category_totals_pence no longer covers every cost")
    beds = costs(c, t, "?category=beds")
    need(beds["costs"] == [] and beds.get("total_pence") == 0, "?category=beds lists costs or a total")
    need(c.call("GET", f"/trips/{t}/costs?category=drink", None, c.chair)[0] == 400,
         "an unknown ?category= was not refused with 400")


@check(15, "c", tags=("export",))
def cost_category_in_export(c):
    """The export carries each cost's category; an export made before the change loads, its costs
    without one."""
    t, a = costed_trip(c)
    x = add_cost(c, t, a.id, description="Hut", amount="40.00", category="beds")
    y = add_cost(c, t, a.id, description="Map", amount="3.00")
    d = reloaded(c, export(c))
    try:
        rows = {r.get("id"): r for r in costs(d, t)["costs"]}
        need(rows.get(x, {}).get("category") == "beds", "a cost's category was lost in export and import")
        need(y in rows and rows[y].get("category", "missing") is None, "a cost without a category came back with one")
    finally:
        d.close()
    d = reloaded(c, old_export())
    try:
        j = costs(d, 1)
        need(j["costs"] and all("category" in r and r["category"] is None for r in j["costs"]),
             "the costs of an export made before the change do not show a null category")
        need((j.get("category_totals_pence") or {}).get("uncategorised") == j.get("total_pence"),
             "the old costs are not totalled under `uncategorised`")
    finally:
        d.close()
