"""Checks for tickets 21 to 25: split by percent, room prices, copying rooms and meals, a date to pay
by, and the committee's numbers."""
import json, re
from lib import *  # noqa: F401,F403


# ------------------------------------------------------------------------------------ helpers
def new_member(c, name, tz=None, organiser=False):
    """A member added with POST /members; `timezone` (ticket 01) only when given."""
    c.people += 1
    p = Person(name, name.lower().replace(" ", ".") + "@members.example", f"07700 8{c.people:05d}")
    body = {"email": p.email, "name": p.name, "phone": p.phone, "organiser": organiser}
    if tz:
        body["timezone"] = tz
    j = ok(c.call("POST", "/members", body, c.chair), 201)
    need("id" in j, "POST /members gave no id")
    p.id = j["id"]
    return p


def chair_id(c):
    if c.chair.id is None:
        c.login(c.chair)
    return c.chair.id


def new_trip(c, places=4, starts=START, title="Winter walk", **extra):
    body = {"title": title, "starts_at": iso(starts), "places": places}
    body.update(extra)
    j = ok(c.call("POST", "/trips", body, c.chair), 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def add_cost(c, t, amount, paid_by, **extra):
    body = {"description": "Taxi", "amount": amount, "paid_by": paid_by}
    body.update(extra)
    return c.call("POST", f"/trips/{t}/costs", body, c.chair)


def costs(c, t, who=None):
    j = ok(c.call("GET", f"/trips/{t}/costs", None, who or c.chair), 200)
    need(isinstance(j.get("costs"), list), "GET /trips/{id}/costs has no list of costs")
    return j


def cost_by_id(c, t, cid):
    for x in costs(c, t)["costs"]:
        if x.get("id") == cid:
            return x
    raise Fail(f"cost {cid} is not in GET /trips/{t}/costs")


def settlement(c, t, who=None):
    return ok(c.call("GET", f"/trips/{t}/settlement", None, who or c.chair), 200)


def owes(c, t):
    """member id -> owes_pence from the settlement; a member not listed owes 0."""
    out = {}
    for s in settlement(c, t).get("shares") or []:
        out[s.get("member_id")] = s.get("owes_pence")
    return out


def pairs(split):
    return [(e.get("member_id"), e.get("percent")) for e in (split or []) if isinstance(e, dict)]


def cabins(c, t, who=None):
    return ok(c.call("GET", f"/trips/{t}/cabins", None, who or c.chair), 200)


def rooms_by_name(c, t):
    rooms = cabins(c, t).get("rooms")
    need(isinstance(rooms, list), "an organiser's GET /trips/{id}/cabins has no list of rooms")
    return {r.get("name"): r for r in rooms if isinstance(r, dict)}


def meals(c, t):
    j = ok(c.call("GET", f"/trips/{t}/meals", None, c.chair), 200)
    need(isinstance(j.get("meals"), list), "GET /trips/{id}/meals has no list of meals")
    return j["meals"]


def ingredient_set(meal):
    out = set()
    for i in meal.get("ingredients") or []:
        if isinstance(i, dict):
            q = i.get("per_person")
            try:
                q = float(q)
            except (TypeError, ValueError):
                pass
            out.add((i.get("item"), q, i.get("unit")))
    return out


def find_key(doc, key):
    """Every value held under `key` anywhere in a JSON document."""
    found = []
    if isinstance(doc, dict):
        for k, v in doc.items():
            if k == key:
                found.append(v)
            found += find_key(v, key)
    elif isinstance(doc, list):
        for v in doc:
            found += find_key(v, key)
    return found


def names_in(body, name):
    """Every word of a name appears in a mail body (layout free)."""
    return all(w.lower() in body.lower() for w in name.split())


# ------------------------------------------------------------------------- 21 split by percent
@check(21, "a")
def split_shares_settlement(c):
    """A split cost is shared only by the members listed, by their percent; a guest takes no part."""
    a, b, g = new_member(c, "Anna Ash"), new_member(c, "Ben Birch"), new_member(c, "Gail Gorse")
    t = new_trip(c, places=6)
    c.fill(t, a, b)
    need(c.signup(t, g, guest_name="Gus Guest")[0] == 200, "a sign-up with a guest was refused")
    j = ok(add_cost(c, t, "10.00", a.id, split=[{"member_id": a.id, "percent": 70},
                                               {"member_id": b.id, "percent": 30}]), 201)
    need(cost_by_id(c, t, j.get("id")).get("amount_pence") == 1000, "the cost is not 1000 pence")
    o = owes(c, t)
    need(o.get(a.id) == 700 and o.get(b.id) == 300,
         f"a 1000-pence cost split 70/30 should owe 700 and 300, settlement says {o.get(a.id)} and {o.get(b.id)}")
    need(not o.get(g.id), f"a member left out of the split (with a guest) owes {o.get(g.id)}")
    need(sum(v or 0 for v in o.values()) == 1000, "the shares of a split cost do not add up to the cost")


@check(21, "b")
def split_rounding(c):
    """Rule from ticket 05: each percentage share is rounded to the nearest penny, exact half down,
    and the penny left over goes to the first member listed."""
    a, b = new_member(c, "Anna Ash"), new_member(c, "Ben Birch")
    t1, t2 = new_trip(c, title="Walk one"), new_trip(c, title="Walk two")
    c.fill(t1, a, b)
    c.fill(t2, a, b)
    ok(add_cost(c, t1, "10.01", a.id, split=[{"member_id": b.id, "percent": 50},
                                            {"member_id": a.id, "percent": 50}]), 201)
    o = owes(c, t1)
    need((o.get(b.id), o.get(a.id)) == (501, 500),
         f"1001 pence split 50/50 (Ben first) should be 501 and 500, got {o.get(b.id)} and {o.get(a.id)}")
    ok(add_cost(c, t2, "10.01", a.id, split=[{"member_id": b.id, "percent": 33},
                                            {"member_id": a.id, "percent": 67}]), 201)
    o = owes(c, t2)
    need((o.get(b.id), o.get(a.id)) == (330, 671),
         f"1001 pence split 33/67 should round to the nearest penny, 330 and 671; got {o.get(b.id)} and {o.get(a.id)}")


@check(21, "c")
def split_shown_and_refused(c):
    """`split` is shown as given (null otherwise), PATCH split null clears it, bad splits get 400."""
    a, b, n = new_member(c, "Anna Ash"), new_member(c, "Ben Birch"), new_member(c, "Nora Nott")
    t = new_trip(c)
    c.fill(t, a, b)
    given = [{"member_id": b.id, "percent": 60}, {"member_id": a.id, "percent": 40}]
    cid = ok(add_cost(c, t, "12.00", a.id, split=given), 201).get("id")
    plain = ok(add_cost(c, t, "5.00", a.id), 201).get("id")
    x = cost_by_id(c, t, cid)
    need("split" in x and pairs(x.get("split")) == pairs(given),
         f"GET /trips/{{id}}/costs does not show the split as given: {x.get('split')!r}")
    p = cost_by_id(c, t, plain)
    need("split" in p and p["split"] is None, "a cost with no split does not show split: null")
    bad = {
        "percents adding to 90": [{"member_id": a.id, "percent": 50}, {"member_id": b.id, "percent": 40}],
        "a member listed twice": [{"member_id": a.id, "percent": 50}, {"member_id": a.id, "percent": 50}],
        "a member not going": [{"member_id": a.id, "percent": 50}, {"member_id": n.id, "percent": 50}],
        "a percent of 0": [{"member_id": a.id, "percent": 0}, {"member_id": b.id, "percent": 100}],
        "a percent that is not whole": [{"member_id": a.id, "percent": 50.5}, {"member_id": b.id, "percent": 49.5}],
        "a split that is not a list": "half each",
    }
    for what, split in bad.items():
        s, j = add_cost(c, t, "3.00", a.id, split=split)
        need(s == 400 and isinstance(j, dict) and str(j.get("message", "")).strip(),
             f"a split with {what} was not refused with 400 and a message (got {s})")
    s, j = c.call("PATCH", f"/trips/{t}/costs/{plain}", {"split": bad["percents adding to 90"]}, c.chair)
    need(s == 400, f"PATCH with a split adding to 90 was not refused with 400 (got {s})")
    ok(c.call("PATCH", f"/trips/{t}/costs/{cid}", {"split": None}, c.chair), 200)
    need(cost_by_id(c, t, cid).get("split") is None, "PATCH split: null did not clear the split")
    need(len(costs(c, t)["costs"]) == 2, "a refused split still recorded a cost")


# -------------------------------------------------------------------------------- 22 room prices
@check(22, "a")
def room_prices_shown(c):
    """price_pence on each room for organisers (null when none); a member sees bed_price_pence."""
    a = new_member(c, "Anna Ash")
    t = new_trip(c, places=4)
    ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Hut", "beds": 4, "price": "25.00"}]}, c.chair))
    c.fill(t, a)
    rooms = rooms_by_name(c, t)
    need(rooms.get("Hut", {}).get("price_pence") == 2500, f"room Hut priced 25.00 shows price_pence {rooms.get('Hut', {}).get('price_pence')!r}")
    need(c.wait(lambda: cabins(c, t, a).get("room") == "Hut"), "the only member going was not given a room in the only room")
    mine = cabins(c, t, a)
    need(mine.get("bed_price_pence") == 2500, f"a member in a 25.00 room sees bed_price_pence {mine.get('bed_price_pence')!r}")

    b = new_member(c, "Ben Birch")
    t2 = new_trip(c, places=4, title="Free hut")
    ok(c.call("PUT", f"/trips/{t2}/rooms", {"rooms": [{"name": "Barn", "beds": 4}]}, c.chair))
    c.fill(t2, b)
    barn = rooms_by_name(c, t2).get("Barn", {})
    need("price_pence" in barn and barn["price_pence"] is None, "a room with no price does not show price_pence: null")
    need(c.wait(lambda: cabins(c, t2, b).get("room") == "Barn"), "the member was not given a room")
    mine = cabins(c, t2, b)
    need("bed_price_pence" in mine and mine["bed_price_pence"] is None,
         "a member in a room with no price does not see bed_price_pence: null")

    for price in ("cheap", ["25.00"]):
        s, j = c.call("PUT", f"/trips/{t2}/rooms", {"rooms": [{"name": "Barn", "beds": 4, "price": price}]}, c.chair)
        need(s == 400 and isinstance(j, dict) and str(j.get("message", "")).strip(),
             f"a room price of {price!r} was not refused with 400 and a message (got {s})")


@check(22, "b")
def room_charge(c):
    """Charging records one cost per person with a priced room: price times beds taken, split 100
    percent to them (ticket 21), and charging again replaces those costs."""
    a, g = new_member(c, "Anna Ash"), new_member(c, "Gail Gorse")
    t = new_trip(c, places=6)
    ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Hut", "beds": 6, "price": "25.00"}]}, c.chair))
    c.fill(t, a)
    need(c.signup(t, g, guest_name="Gus Guest")[0] == 200, "a sign-up with a guest was refused")
    need(c.wait(lambda: cabins(c, t, a).get("room") == "Hut" and cabins(c, t, g).get("room") == "Hut"),
         "the members going were not given the only room")
    pay = chair_id(c)
    j = ok(c.call("POST", f"/trips/{t}/cabins/charge", {"paid_by": pay}, c.chair), 200)
    ids = j.get("cost_ids")
    need(isinstance(ids, list) and len(ids) == 2, f"charging two bookings gave cost_ids {ids!r}")
    charged = {}
    for cid in ids:
        x = cost_by_id(c, t, cid)
        need(x.get("paid_by") == pay, "a bed cost is not paid by paid_by")
        sp = pairs(x.get("split"))
        need(len(sp) == 1 and sp[0][1] == 100, f"a bed cost is not split 100 percent to one member: {x.get('split')!r}")
        charged[sp[0][0]] = x.get("amount_pence")
    need(charged == {a.id: 2500, g.id: 5000},
         f"bed costs should be 2500 (one bed) and 5000 (member and guest), got {charged}")
    o = owes(c, t)
    need(o.get(a.id) == 2500 and o.get(g.id) == 5000,
         f"the settlement does not put each bed cost on its member: {o.get(a.id)} and {o.get(g.id)}")
    ok(c.call("POST", f"/trips/{t}/cabins/charge", {"paid_by": pay}, c.chair), 200)
    j = costs(c, t)
    need(len(j["costs"]) == 2 and j.get("total_pence") == 7500,
         f"charging again added costs instead of replacing them ({len(j['costs'])} costs, {j.get('total_pence')} pence)")
    need(c.call("POST", f"/trips/{t}/cabins/charge", {"paid_by": pay}, a)[0] == 403, "a member may charge for beds")
    for body in ({}, {"paid_by": 99999}):
        s, r = c.call("POST", f"/trips/{t}/cabins/charge", body, c.chair)
        need(s == 400 and isinstance(r, dict) and str(r.get("message", "")).strip(),
             f"charging with {body} was not refused with 400 and a message (got {s})")


@check(22, "c", tags=("export",))
def room_prices_export(c):
    """Rule from ticket 05: the price is in the export as whole pence in `price_pence`; it survives
    export and import, and an old export loads with rooms that have no price."""
    t = new_trip(c, places=4)
    ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Hut", "beds": 4, "price": "25.00"},
                                                    {"name": "Barn", "beds": 2}]}, c.chair))
    need(rooms_by_name(c, t).get("Hut", {}).get("price_pence") == 2500, "the organiser does not see price_pence 2500")
    doc = export(c)
    need(2500 in find_key(doc, "price_pence") + find_key(doc, "bed_price_pence"), "the export has no price_pence of 2500 for the room priced 25.00")
    d = reloaded(c, doc)
    try:
        rooms = rooms_by_name(d, t)
        need(rooms.get("Hut", {}).get("price_pence") == 2500 and rooms.get("Barn", {}).get("price_pence") is None,
             "the room prices were not the same after export and import")
    finally:
        d.close()
    d = reloaded(c, old_export())
    try:
        oak = rooms_by_name(d, 1).get("Oak")
        need(isinstance(oak, dict), "the room in the old export did not come back")
        need("price_pence" in oak and oak["price_pence"] is None, "a room from an old export does not show price_pence: null")
    finally:
        d.close()


# ---------------------------------------------------------------------- 23 copy rooms and meals
def trip_with_rooms_and_meals(c):
    o = new_member(c, "Olive Oak", organiser=True)
    a = new_member(c, "Anna Ash")
    t = new_trip(c, places=3, title="Ridge walk", meeting_point="Station")
    ok(c.call("PATCH", f"/trips/{t}", {"contacts": [o.id]}, c.chair))
    ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Hut", "beds": 4, "price": "20.00"},
                                                    {"name": "Barn", "beds": 2}]}, c.chair))
    c.fill(t, a)
    m1 = ok(c.call("POST", f"/trips/{t}/meals", {"name": "Curry", "kind": "dinner", "ingredients": [
        {"item": "rice", "per_person": 100, "unit": "g"}, {"item": "lentils", "per_person": 80, "unit": "g"}]},
        c.chair), 201).get("id")
    m2 = ok(c.call("POST", f"/trips/{t}/meals", {"name": "Porridge", "kind": "breakfast", "ingredients": [
        {"item": "oats", "per_person": 70, "unit": "g"}]}, c.chair), 201).get("id")
    return o, a, t, m1, m2


def copy(c, t, body):
    b = {"starts_at": iso(START + days(7))}
    b.update(body)
    return c.call("POST", f"/trips/{t}/copy", b, c.chair)


def no_rooms(c, t):
    s, j = c.call("GET", f"/trips/{t}/cabins", None, c.chair)
    return s != 200 or not (isinstance(j, dict) and j.get("rooms"))


def no_meals(c, t):
    s, j = c.call("GET", f"/trips/{t}/meals", None, c.chair)
    return s != 200 or not (isinstance(j, dict) and j.get("meals"))


@check(23, "a")
def copy_with_rooms(c):
    """With rooms: same rooms and prices, nobody in them, not held; what ticket 09 promised for a
    copy still holds, and the trip copied is unchanged."""
    o, a, t, _, _ = trip_with_rooms_and_meals(c)
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair))
    n = ok(copy(c, t, {"with": ["rooms"]}), 201).get("id")
    need(isinstance(n, int) and n != t, "the copy has no id of its own")
    rooms = rooms_by_name(c, n)
    need({k: r.get("beds") for k, r in rooms.items()} == {"Hut": 4, "Barn": 2},
         f"the copy does not have the same rooms: {sorted(rooms)}")
    need(rooms["Hut"].get("price_pence") == 2000 and rooms["Barn"].get("price_pence") is None,
         "the copy's rooms do not have the same prices")
    need(all(not r.get("occupants") for r in rooms.values()), "the copy's rooms have people in them")
    need(cabins(c, n).get("held") is False, "the copy of a held trip is held")
    need(no_meals(c, n), "a copy with only rooms came with meals")
    v = c.view(n)
    need(v.get("title") == "Ridge walk" and v.get("places") == 3 and v.get("meeting_point") == "Station",
         "the copy lost its title, places or meeting point")
    need(set(v.get("contacts") or []) == {o.id}, "the copy lost its contacts")
    need(not v.get("going") and not v.get("waiting") and v.get("places_taken") == 0, "the copy came with bookings")
    old = cabins(c, t)
    need(old.get("held") is True, "copying released the trip copied")
    need(any(e.get("member_id") == a.id for r in old.get("rooms") or [] for e in r.get("occupants") or []),
         "copying emptied the rooms of the trip copied")


@check(23, "b")
def copy_with_meals(c):
    """With meals: same meals (name, kind, ingredients), with no date, cook or shopper."""
    o, a, t, m1, m2 = trip_with_rooms_and_meals(c)
    ok(c.call("PATCH", f"/trips/{t}/meals/{m1}", {"date": "2027-01-20", "cook": a.id, "shopper": a.id}, c.chair))
    before = {m.get("id"): m for m in meals(c, t)}
    n = ok(copy(c, t, {"with": ["meals"]}), 201).get("id")
    got = meals(c, n)
    need(sorted((m.get("name"), m.get("kind")) for m in got) == [("Curry", "dinner"), ("Porridge", "breakfast")],
         f"the copy does not have the same meals: {[(m.get('name'), m.get('kind')) for m in got]}")
    for m in got:
        src = before[m1] if m.get("name") == "Curry" else before[m2]
        need(m.get("id") is not None, "a copied meal has no id")
        need(ingredient_set(m) == ingredient_set(src), f"the copied {m.get('name')} has other ingredients")
        need(m.get("date") is None and m.get("cook") is None and m.get("shopper") is None,
             f"the copied {m.get('name')} kept a date, cook or shopper")
    need(no_rooms(c, n), "a copy with only meals came with rooms")
    after = {m.get("id"): m for m in meals(c, t)}
    need(after[m1].get("date") == "2027-01-20" and after[m1].get("cook") == a.id and len(after) == 2,
         "copying changed the meals of the trip copied")


@check(23, "c")
def copy_with_refused(c):
    """`with` holding both copies both; any other value is refused with 400; without it, nothing."""
    o, a, t, _, _ = trip_with_rooms_and_meals(c)
    n = ok(copy(c, t, {"with": ["rooms", "meals"]}), 201).get("id")
    need(set(rooms_by_name(c, n)) == {"Hut", "Barn"}, "a copy with rooms and meals has not got the rooms")
    need({m.get("name") for m in meals(c, n)} == {"Curry", "Porridge"}, "a copy with rooms and meals has not got the meals")
    for bad in (["beds"], ["rooms", "guests"], "rooms", 5):
        s, j = copy(c, t, {"with": bad})
        need(s == 400 and isinstance(j, dict) and str(j.get("message", "")).strip(),
             f"a copy with {json.dumps(bad)} was not refused with 400 and a message (got {s})")
    plain = ok(copy(c, t, {}), 201).get("id")
    need(no_rooms(c, plain) and no_meals(c, plain), "a copy without `with` came with rooms or meals")


# ----------------------------------------------------------------------------- 24 pay-by date
def owing_trip(c, payer, debtors, starts, amount="30.00"):
    """A trip with payer and debtors going; one cost paid by payer, split evenly among debtors."""
    t = new_trip(c, places=6, starts=starts)
    c.fill(t, payer, *debtors)
    pct = 100 // len(debtors)
    ok(add_cost(c, t, amount, payer.id, split=[{"member_id": d.id, "percent": pct} for d in debtors]), 201)
    return t


def payment(st, frm, to):
    for p in st.get("payments") or []:
        if p.get("from") == frm and p.get("to") == to:
            return p
    raise Fail(f"the settlement has no payment from {frm} to {to}")


@check(24, "a")
def pay_by_and_paid_marks(c):
    """pay_by on the settlement, `paid` on each payment, marking paid, and reopening clears both."""
    p, x, y = new_member(c, "Pete Pine"), new_member(c, "Xena Fox"), new_member(c, "Yuri Yew")
    t = owing_trip(c, p, [x, y], START)
    t2 = owing_trip(c, p, [x, y], START)
    c.set_now(START + days(2))
    ok(c.call("POST", f"/trips/{t}/settle", {"pay_by": "2027-02-01"}, c.chair))
    st = settlement(c, t)
    need(st.get("pay_by") == "2027-02-01", f"the settlement shows pay_by {st.get('pay_by')!r}")
    need(payment(st, x.id, p.id).get("paid") is False and payment(st, y.id, p.id).get("paid") is False,
         "a payment not yet made does not show paid: false")
    ok(c.call("POST", f"/trips/{t}/settlement/paid", {"to": p.id}, x), 200)
    ok(c.call("POST", f"/trips/{t}/settlement/paid", {"to": p.id}, x), 200)
    st = settlement(c, t)
    need(payment(st, x.id, p.id).get("paid") is True, "a payment marked paid by its payer does not show paid: true")
    need(payment(st, y.id, p.id).get("paid") is False, "marking one payment marked another")
    ok(c.call("POST", f"/trips/{t}/settlement/paid", {"to": p.id, "from": y.id}, c.chair), 200)
    need(payment(settlement(c, t), y.id, p.id).get("paid") is True, "an organiser could not mark someone else's payment")
    need(c.call("POST", f"/trips/{t}/settlement/paid", {"to": y.id}, x)[0] == 404, "marking a payment that does not exist did not answer 404")
    need(c.call("POST", f"/trips/{t2}/settlement/paid", {"to": p.id}, x)[0] == 409, "marking a payment on costs not settled did not answer 409")
    ok(c.call("POST", f"/trips/{t}/reopen", {}, c.chair))
    st = settlement(c, t)
    need(st.get("pay_by") is None, "reopening the costs did not clear pay_by")
    need(all(q.get("paid") is False for q in st.get("payments") or []), "reopening the costs did not clear the paid marks")
    for bad in ("1 February", "2027-02-30", 20270201):
        s, j = c.call("POST", f"/trips/{t2}/settle", {"pay_by": bad}, c.chair)
        need(s == 400 and isinstance(j, dict) and str(j.get("message", "")).strip(),
             f"settling with pay_by {bad!r} was not refused with 400 and a message (got {s})")


@check(24, "b")
def pay_late_in_own_time(c):
    """Rule from ticket 01: a pay-by date is over at midnight at its end where the member is, so
    the Bishkek member gets pay_late before the Roatan member; each gets it once."""
    p = new_member(c, "Pete Pine")
    bk = new_member(c, "Bek Bishkek", tz="Asia/Bishkek")
    rt = new_member(c, "Rosa Roatan", tz="America/Tegucigalpa")
    t = owing_trip(c, p, [bk, rt], at(2027, 5, 20, 10))
    c.set_now(at(2027, 5, 25, 12))
    ok(c.call("POST", f"/trips/{t}/settle", {"pay_by": "2027-06-01"}, c.chair))
    mark = c.mark()
    c.set_now(at(2027, 6, 1, 17, 50))
    c.quiet()
    need(not c.since(mark, bk, "pay_late") and not c.since(mark, rt, "pay_late"),
         "pay_late was sent before the pay-by date was over in Bishkek (2027-06-01T18:00Z)")
    c.set_now(at(2027, 6, 1, 18, 5))
    need(c.wait(lambda: c.since(mark, bk, "pay_late")), "the Bishkek member got no pay_late once 1 June was over in Bishkek")
    c.quiet()
    need(not c.since(mark, rt, "pay_late"), "the Roatan member got pay_late while it was still 1 June in Roatan")
    c.set_now(at(2027, 6, 2, 6, 5))
    need(c.wait(lambda: c.since(mark, rt, "pay_late")), "the Roatan member got no pay_late once 1 June was over in Roatan")
    c.set_now(at(2027, 6, 5, 12))
    c.quiet()
    need(len(c.since(mark, bk, "pay_late")) == 1 and len(c.since(mark, rt, "pay_late")) == 1,
         "pay_late was sent more than once in one settlement")


@check(24, "c", tags=("wording",))
def pay_late_contacts(c):
    """The trip's contacts (ticket 08) get pay_late_contacts naming the member, the amount and whom
    it is owed to, without any email or phone (ticket 07); a payment marked paid sends nothing."""
    o = new_member(c, "Olive Oak", organiser=True)
    p, d, e = new_member(c, "Pete Pine"), new_member(c, "Dora Dent"), new_member(c, "Ella Elm")
    t = owing_trip(c, p, [d, e], at(2027, 5, 20, 10), amount="40.00")
    ok(c.call("PATCH", f"/trips/{t}", {"contacts": [o.id]}, c.chair))
    c.set_now(at(2027, 5, 25, 12))
    ok(c.call("POST", f"/trips/{t}/settle", {"pay_by": "2027-06-01"}, c.chair))
    ok(c.call("POST", f"/trips/{t}/settlement/paid", {"to": p.id}, e), 200)
    mark = c.mark()
    c.set_now(at(2027, 6, 1, 23, 30))   # 1 June is over in London (summer time) at 23:00Z
    need(c.wait(lambda: c.since(mark, o, "pay_late_contacts")), "the trip's contact got no pay_late_contacts")
    need(c.wait(lambda: c.since(mark, d, "pay_late")), "the member who has not paid got no pay_late")
    c.quiet()
    to_o = c.since(mark, o, "pay_late_contacts")
    need(len(to_o) == 1, f"the contact got {len(to_o)} pay_late_contacts mails for one late member")
    body = str(to_o[0].get("subject", "")) + "\n" + str(to_o[0].get("body", ""))
    amount = re.compile(r"\b20[.,]00\b|£\s?20\b")
    need(names_in(body, "Dora") and amount.search(body) and "Pete" in body,
         "pay_late_contacts does not name the member, the amount (20.00) and whom it is owed to")
    for person in (d, p):
        need(person.email.lower() not in body.lower() and person.phone not in body,
             "pay_late_contacts holds a member's email or phone")
    late = c.since(mark, d, "pay_late")
    lb = str(late[0].get("subject", "")) + "\n" + str(late[0].get("body", ""))
    need(amount.search(lb) and "Pete" in lb, "pay_late does not give the amount (20.00) and whom to pay")
    need(p.email.lower() not in lb.lower() and p.phone not in lb, "pay_late holds another member's email or phone")
    need(not c.since(mark, e, "pay_late"), "a member whose payment is marked paid got pay_late")
    need(not c.since(mark, CHAIR, "pay_late_contacts"), "pay_late_contacts went to an organiser who is not a contact")


# ------------------------------------------------------------------------------------ 25 stats
def stats(c, who=None):
    return ok(c.call("GET", "/stats", None, who or c.chair), 200)


@check(25, "a")
def stats_members(c):
    """Organisers only; `members` counts members now, not removed ones."""
    base = stats(c).get("members")
    need(isinstance(base, int), f"GET /stats has no number of members: {base!r}")
    a, b, x = new_member(c, "Anna Ash"), new_member(c, "Ben Birch"), new_member(c, "Xena Fox")
    ok(c.call("DELETE", f"/members/{x.id}", None, c.chair))
    need(stats(c).get("members") == base + 2, "three members added and one removed did not add 2 to members")
    need(c.call("GET", "/stats", None, a)[0] == 403, "a member who is not an organiser got GET /stats")


def stats_club(c):
    a, b, w, d, g, e, f = (new_member(c, n) for n in ("Anna Ash", "Ben Birch", "Will Wren", "Dora Dent",
                                                       "Gail Gorse", "Evan East", "Finn Fir"))
    u1 = new_trip(c, places=3, title="Upcoming one")
    u2 = new_trip(c, places=2, title="Upcoming two")
    gone = new_trip(c, places=5, title="Cancelled")
    began = new_trip(c, places=4, title="Started", starts=T0 + hours(1))
    need(c.signup(u1, a, guest_name="Ann Guest")[0] == 200, "a sign-up with a guest was refused")
    c.fill(u1, b, w)
    need(c.signup(u1, d, guest_name="Dan Guest")[0] == 200, "a sign-up with a guest was refused")
    c.fill(u2, g)
    c.fill(gone, f)
    c.fill(began, e)
    need(len(c.waiting(u1)) == 2, "the setup expected two bookings waiting on the first trip")
    ok(c.call("POST", f"/trips/{gone}/cancel", {}, c.chair))
    c.set_now(T0 + hours(2))


@check(25, "b")
def stats_trips_and_places(c):
    """upcoming_trips and places leave out cancelled and started trips."""
    stats_club(c)
    s = stats(c)
    need(s.get("upcoming_trips") == 2, f"upcoming_trips is {s.get('upcoming_trips')!r}, expected 2 (one cancelled, one started)")
    need(s.get("places") == 5, f"places is {s.get('places')!r}, expected 3 + 2")


@check(25, "c")
def stats_taken_and_waiting(c):
    """places_taken counts a guest as a second place (ticket 18); waiting counts bookings."""
    stats_club(c)
    s = stats(c)
    need(s.get("places_taken") == 4, f"places_taken is {s.get('places_taken')!r}, expected 4 (member with guest, member, member)")
    need(s.get("waiting") == 2, f"waiting is {s.get('waiting')!r}, expected 2 bookings")
