"""Checks for tickets 06 to 10: who is cooking, the cook's brief, the no-bed alert, copying a
trip, and the shopping receipt as a cost."""
from datetime import datetime

from lib import *  # noqa: F401,F403

STEW = {"name": "Lentil stew", "kind": "dinner",
        "ingredients": [{"item": "lentils", "per_person": 100, "unit": "g"}]}


# ------------------------------------------------------------------------------ helpers
def add_meal(c, trip, name="Lentil stew"):
    j = ok(c.call("POST", f"/trips/{trip}/meals", dict(STEW, name=name), c.chair), 201)
    need(isinstance(j.get("id"), int), "adding a meal gave no id")
    return j["id"]


def meals(c, trip, who):
    j = ok(c.call("GET", f"/trips/{trip}/meals", None, who), 200)
    need(isinstance(j.get("meals"), list), "GET /trips/{id}/meals has no list of meals")
    return {m.get("id"): m for m in j["meals"] if isinstance(m, dict)}


def volunteer(c, trip, meal, who, role, **extra):
    return c.call("POST", f"/trips/{trip}/meals/{meal}/volunteer", dict(role=role, **extra), who)


def text_of(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


def same_time(value, t):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")) == t
    except ValueError:
        return False


def short(name):
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0]}."


def line(body, label, value):
    """A line `label: value` anywhere in the body, allowing a bullet in front and a full stop after."""
    return re.search(rf"(?mi)^[ \t\-*•]*{re.escape(label)}[ \t]*:[ \t]*{re.escape(str(value))}[ \t]*\.?[ \t]*$",
                     body) is not None


def allergies(body):
    m = re.search(r"(?mi)^[ \t\-*•]*Allergies[ \t]*:[ \t]*(.*?)[ \t]*\.?[ \t]*$", body)
    need(m, "the cook's mail has no `Allergies:` line")
    return [w.strip() for w in m.group(1).split(",") if w.strip()]


def costs(c, trip, who=None):
    j = ok(c.call("GET", f"/trips/{trip}/costs", None, who or c.chair), 200)
    need(isinstance(j.get("costs"), list), "GET /trips/{id}/costs has no list of costs")
    return j


def shopping_costs(c, trip):
    return [x for x in costs(c, trip)["costs"] if isinstance(x, dict) and x.get("description") == "Shopping"]


def shopping_done(c, trip, who, **body):
    return c.call("POST", f"/trips/{trip}/shopping/done", body, who)


def cost_id_of(reply):
    j = ok(reply)
    need(isinstance(j.get("cost_id"), int) and not isinstance(j.get("cost_id"), bool),
         "marking the shopping done with an amount did not answer with a cost_id")
    return j["cost_id"]


def unplaced(c, trip):
    j = ok(c.call("GET", f"/trips/{trip}/cabins", None, c.chair), 200)
    need(isinstance(j.get("unplaced"), list), "an organiser's GET /trips/{id}/cabins has no `unplaced` list")
    return {e.get("member_id") for e in j["unplaced"] if isinstance(e, dict)}


def names(m, person):
    t = text_of(m)
    return person.name in t or short(person.name) in t


def put_rooms(c, trip, *rooms):
    return c.call("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": n, "beds": b} for n, b in rooms]}, c.chair)


def no_bed(c, mark=(), to=None):
    return c.since(mark, to, "no_bed")


# ------------------------------------------------------------------------- 06 who is cooking
@check(6, "a")
def volunteer_takes_and_gives_up(c):
    c.set_now(T0)
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=3)
    c.fill(t, a, b)
    m = add_meal(c, t)
    ok(volunteer(c, t, m, a, "cook"), 200)
    meal = meals(c, t, c.chair).get(m) or {}
    need(meal.get("cook") == a.id, "taking the cook's job did not make them the cook")
    need(meal.get("cook_name") == "Anna Ash", "an organiser does not see the cook's full name in cook_name")
    need("shopper_name" in meal and meal.get("shopper_name") is None and meal.get("shopper") is None,
         "a meal with nobody shopping does not show shopper_name as null")
    ok(volunteer(c, t, m, a, "cook"), 200)
    need((meals(c, t, c.chair).get(m) or {}).get("cook") == a.id, "taking a job again changed it")
    ok(volunteer(c, t, m, b, "shopper"), 200)
    meal = meals(c, t, c.chair).get(m) or {}
    need(meal.get("shopper") == b.id and meal.get("shopper_name") == "Bella Brook",
         "taking the shopper's job did not show in shopper and shopper_name")
    ok(volunteer(c, t, m, a, "cook", volunteer=False), 200)
    meal = meals(c, t, c.chair).get(m) or {}
    need(meal.get("cook") is None and "cook_name" in meal and meal.get("cook_name") is None,
         "giving the cook's job up did not leave cook and cook_name null")
    need(meal.get("shopper") == b.id, "giving up the cook's job changed the shopper")
    ok(c.call("PATCH", f"/trips/{t}/meals/{m}", {"shopper": None}, c.chair), 200)
    need((meals(c, t, c.chair).get(m) or {}).get("shopper_name") is None,
         "an organiser clearing the shopper did not clear shopper_name")


@check(6, "b")
def volunteer_refusals(c):
    c.set_now(T0)
    a, b, w = c.members("Anna Ash", "Bella Brook", "Will Wade")
    t = c.trip(places=2)
    c.fill(t, a, b)
    need(c.signup(t, w)[0] == 200 and w.id in c.waiting(t), "could not put someone on the waiting list")
    m = add_meal(c, t)
    m2 = add_meal(c, t, "Porridge")
    ok(volunteer(c, t, m, a, "cook"), 200)
    refused(volunteer(c, t, m2, b, "chef"), 400)
    refused(volunteer(c, t, m, b, "cook"), 409)
    need((meals(c, t, c.chair).get(m) or {}).get("cook") == a.id, "a refused volunteer took the job anyway")
    refused(volunteer(c, t, m2, w, "cook"), 409)
    need(volunteer(c, t, 99999, a, "cook")[0] == 404, "a meal that does not exist did not answer 404")
    need(volunteer(c, 99999, m, a, "cook")[0] == 404, "a trip that does not exist did not answer 404")
    t2 = c.trip(places=2, starts=START + days(3), title="Later walk")
    c.fill(t2, a)
    m3 = add_meal(c, t2)
    ok(c.call("POST", f"/trips/{t2}/cancel", None, c.chair), 200)
    refused(volunteer(c, t2, m3, a, "cook"), 409)
    c.set_now(START + hours(1))
    refused(volunteer(c, t, m2, b, "shopper"), 409)
    need((meals(c, t, c.chair).get(m2) or {}).get("shopper") is None, "a job was taken on a trip that had started")


@check(6, "c")
def members_see_short_names_only(c):
    c.set_now(T0)
    a = c.member("Anna Ash")
    b = c.member("Mary Ann O'Brien", email="mary.obrien@members.example")
    z = c.member("Zed")
    t = c.trip(places=4)
    ok(put_rooms(c, t, ("Oak", 4)), 200)
    c.fill(t, a, b, z)
    m = add_meal(c, t)
    ok(c.call("PATCH", f"/trips/{t}/meals/{m}", {"cook": b.id, "shopper": z.id}, c.chair), 200)
    seen = meals(c, t, a).get(m) or {}
    need(seen.get("cook_name") == "Mary O.", f"a member sees the cook as {seen.get('cook_name')!r}, not \"Mary O.\"")
    need(seen.get("shopper_name") == "Zed", "a member does not see a one-word name in full")
    full = meals(c, t, c.chair).get(m) or {}
    need(full.get("cook_name") == "Mary Ann O'Brien" and full.get("shopper_name") == "Zed",
         "an organiser does not see full names in cook_name and shopper_name")
    cab = ok(c.call("GET", f"/trips/{t}/cabins", None, a), 200)
    mates = {x.get("name") for x in cab.get("mates") or [] if isinstance(x, dict)}
    need(mates <= {"Mary O.", "Zed", "Anna Ash"}, f"a member sees room-mates as {sorted(map(str, mates))}")
    views = [c.call("GET", p, None, a)[1] for p in
             ("/trips", f"/trips/{t}", f"/trips/{t}/meals", f"/trips/{t}/cabins")]
    dump = json.dumps(views, ensure_ascii=False)
    for bad in (b.email, z.email, CHAIR, b.phone, z.phone, b.phone.replace(" ", ""), z.phone.replace(" ", ""),
                "Mary Ann", "O'Brien"):
        need(bad not in dump, f"a member can see another member's details ({bad!r})")


# --------------------------------------------------------------------------- 07 cook brief
def brief_trip(c, places=4):
    a, b, cc = c.members("Anna Ash", "Bella Brook", "Cara Cole")
    for p in (a, b, cc):
        ok(c.call("PUT", "/diet", {"diet": "none"}, p), 200)
    t = c.trip(places=places, title="Winter walk")
    c.fill(t, a, b, cc)
    m = add_meal(c, t)
    return t, m, a, b, cc


@check(7, "a", tags=("wording",))
def volunteering_cook_gets_brief(c):
    c.set_now(T0)
    t, m, a, b, cc = brief_trip(c)
    mark = c.mark()
    ok(volunteer(c, t, m, b, "cook"), 200)
    need(c.wait(lambda: c.since(mark, b, "meal_cook")), "taking the cook's job sent no meal_cook mail")
    mail = c.since(mark, b, "meal_cook")[-1]
    subject, body = str(mail.get("subject", "")), str(mail.get("body", ""))
    need("Lentil stew" in subject and "Winter walk" in subject, "the meal_cook subject does not name the meal and the trip")
    head = (meals(c, t, c.chair).get(m) or {}).get("headcount")
    need(isinstance(head, int) and head == 3, f"the meal's headcount is {head!r}, expected 3")
    need(line(body, "Eating", head), "the meal_cook mail has no line `Eating: N` with the headcount")
    need(line(body, "none", 3), "the meal_cook mail has no line `none: 3`")
    need(allergies(body) == ["none"], "with no allergies the mail does not say `Allergies: none`")


@check(7, "b")
def brief_on_request(c):
    c.set_now(T0)
    t, m, a, b, cc = brief_trip(c)
    m2 = add_meal(c, t, "Porridge")
    mark = c.mark()
    ok(c.call("PATCH", f"/trips/{t}/meals/{m}", {"cook": b.id}, c.chair), 200)
    ok(c.call("POST", f"/trips/{t}/meals/{m}/brief", {}, c.chair), 200)
    need(c.wait(lambda: c.since(mark, b, "meal_cook")), "an organiser asking for the brief sent the cook no meal_cook mail")
    c.quiet()
    need(len(c.since(mark, kind="meal_cook")) == 1,
         "naming a cook with PATCH sent a meal_cook mail, or the brief went to more than the cook")
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/meals/{m}/brief", {}, b), 200)
    need(c.wait(lambda: c.since(mark, b, "meal_cook")), "the cook asking for the brief got no meal_cook mail")
    refused(c.call("POST", f"/trips/{t}/meals/{m}/brief", {}, a), 403)
    refused(c.call("POST", f"/trips/{t}/meals/{m2}/brief", {}, c.chair), 409)
    need(c.call("POST", f"/trips/{t}/meals/99999/brief", {}, c.chair)[0] == 404, "a meal that does not exist did not answer 404")
    need(c.call("POST", f"/trips/99999/meals/{m}/brief", {}, c.chair)[0] == 404, "a trip that does not exist did not answer 404")


@check(7, "c", tags=("wording",))
def brief_counts_diets_never_who(c):
    c.set_now(T0)
    a, b, cc, w = c.members("Anna Ash", "Bella Brook", "Cara Cole", "Wanda Wade")
    ok(c.call("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, a), 200)
    ok(c.call("PUT", "/diet", {"diet": "vegetarian", "allergies": ["sesame", "celery"]}, cc), 200)
    ok(c.call("PUT", "/diet", {"diet": "vegan", "allergies": ["mustard"]}, w), 200)
    ok(c.call("PUT", "/diet", {"diet": "none"}, b), 200)
    t = c.trip(places=4)
    c.fill(t, a)
    need(c.signup(t, b, guest_name="Gus Gray")[0] == 200, "could not sign up with a guest")
    c.fill(t, cc)
    c.signup(t, w)
    need(w.id in c.waiting(t), "the fifth person is not waiting")
    m = add_meal(c, t)
    mark = c.mark()
    ok(volunteer(c, t, m, b, "cook"), 200)
    need(c.wait(lambda: c.since(mark, b, "meal_cook")), "taking the cook's job sent no meal_cook mail")
    body = str(c.since(mark, b, "meal_cook")[-1].get("body", ""))
    need(line(body, "Eating", 4), "the brief does not say `Eating: 4` (three members and a guest)")
    for diet, n in (("none", 2), ("vegan", 1), ("vegetarian", 1)):
        need(line(body, diet, n), f"the brief has no line `{diet}: {n}` (a guest eats as none; waiting people do not eat)")
    need(allergies(body) == ["celery", "peanut", "sesame"],
         f"the brief's allergies are {allergies(body)}, not celery, peanut, sesame in that order")
    for p in (a, cc, w):
        for bad in (p.name, p.name.split()[0], p.email, p.phone, p.phone.replace(" ", "")):
            need(bad not in body, f"the brief says who someone is ({bad!r})")
    need("Gus" not in body, "the brief names the guest")


# ------------------------------------------------------------------------- 08 no-bed alert
@check(8, "a", tags=("wording",), config={"no_bed_alert": True})
def no_bed_named_once(c):
    c.set_now(T0)
    a, b, d = c.members("Anna Ash", "Bella Brook", "Dora Dale")
    people = {p.id: p for p in (a, b, d)}
    t = c.trip(places=3, title="Ridge hut weekend")
    ok(put_rooms(c, t, ("Oak", 1)), 200)
    c.fill(t, a, b, d)
    out = unplaced(c, t)
    need(len(out) == 2 and out <= set(people), "with one bed for three, two people are not listed in unplaced")
    need(c.wait(lambda: all(any(names(m, people[i]) for m in no_bed(c, to=CHAIR)) for i in out)),
         "the trip's contact got no no_bed mail naming each person without a bed")
    for m in no_bed(c):
        need("Ridge hut weekend" in text_of(m), "a no_bed mail does not name the trip")
    c.quiet()
    first = no_bed(c, to=CHAIR)
    for i in out:
        need(sum(names(m, people[i]) for m in first) == 1, f"{people[i]} was told about more than once")
    (placed,) = set(people) - out
    need(not any(names(m, people[placed]) for m in first), "someone with a bed was named in a no_bed mail")
    mark = c.mark()
    ok(put_rooms(c, t, ("Oak", 3)), 200)
    bedded = out - unplaced(c, t)
    ok(put_rooms(c, t, ("Oak", 1)), 200)
    now_out = unplaced(c, t)
    told_again = {i for i in now_out if i not in out or i in bedded}
    need(c.wait(lambda: all(any(names(m, people[i]) for m in no_bed(c, mark, CHAIR)) for i in told_again)),
         "someone who lost their bed again was not told about")
    c.quiet()
    for i in now_out - told_again:
        need(not any(names(m, people[i]) for m in no_bed(c, mark)), f"{people[i]}, never given a bed, was told about twice")


@check(8, "b", config={"no_bed_alert": True, "club_contact": "desk@club.example"})
def no_bed_goes_to_contacts_still_organisers(c):
    c.set_now(T0)
    o1, o2, o3, o4 = (c.member(n, organiser=True) for n in ("Olive Oak", "Owen Orr", "Ola Ode", "Otto Ash"))
    a, b, d, e = c.members("Anna Ash", "Bella Brook", "Dora Dale", "Evan East")
    t = c.trip(places=2)
    ok(c.call("PATCH", f"/trips/{t}", {"contacts": [o1.id, o2.id, o3.id]}, c.chair), 200)
    ok(c.call("DELETE", f"/members/{o3.id}", None, c.chair), 200)
    ok(put_rooms(c, t, ("Oak", 1)), 200)
    c.fill(t, a, b)
    need(c.wait(lambda: no_bed(c, to=o1) and no_bed(c, to=o2)), "the trip's contacts did not each get a no_bed mail")
    c.quiet()
    need(len(no_bed(c, to=o1)) == 1 and len(no_bed(c, to=o2)) == 1, "a contact got more than one no_bed mail")
    need(addresses([m.get("to") for m in no_bed(c)]) == addresses([o1.email, o2.email]),
         "a no_bed mail went to someone who is not a contact still an organiser")
    mark = c.mark()
    t2 = c.trip(places=2, starts=START + days(7), title="Second walk")
    ok(c.call("PATCH", f"/trips/{t2}", {"contacts": [o4.id]}, c.chair), 200)
    ok(c.call("DELETE", f"/members/{o4.id}", None, c.chair), 200)
    ok(put_rooms(c, t2, ("Oak", 1)), 200)
    c.fill(t2, d, e)
    need(c.wait(lambda: no_bed(c, mark, "desk@club.example")),
         "with no contact left an organiser, the no_bed mail did not go to club_contact")
    c.quiet()
    need(addresses([m.get("to") for m in no_bed(c, mark)]) == {"desk@club.example"},
         "with no contact left, a no_bed mail went somewhere other than club_contact, or twice")


@check(8, "c", config={"no_bed_alert": True})
def no_bed_not_for_cancelled_started_or_roomless(c):
    c.set_now(T0)
    a, b, d = c.members("Anna Ash", "Bella Brook", "Dora Dale")
    t = c.trip(places=2)
    ok(put_rooms(c, t, ("Oak", 1)), 200)
    c.fill(t, a, b)
    need(c.wait(lambda: no_bed(c, to=CHAIR)), "someone left without a bed gave the contacts no no_bed mail")
    c.quiet()
    mark = c.mark()
    bare = c.trip(places=3, starts=START + days(2), title="No hut")
    c.fill(bare, a, b, d)
    gone = c.trip(places=2, starts=START + days(4), title="Called off")
    ok(put_rooms(c, gone, ("Oak", 2)), 200)
    c.fill(gone, a, b)
    ok(c.call("POST", f"/trips/{gone}/cancel", None, c.chair), 200)
    put_rooms(c, gone, ("Oak", 1))
    early = c.trip(places=2, starts=T0 + days(2), title="Short notice")
    ok(put_rooms(c, early, ("Oak", 2)), 200)
    c.fill(early, a, d)
    c.set_now(T0 + days(2) + hours(1))
    put_rooms(c, early, ("Oak", 1))
    c.quiet()
    need(not no_bed(c, mark), "a no_bed mail came for a trip with no rooms, a cancelled trip or one that had started")
    bad = Club(c.build, config={"no_bed_alert": "yes"})
    try:
        need(not bad.start(wait=8), "the server started with no_bed_alert set to \"yes\"")
    finally:
        bad.close()


# --------------------------------------------------------------------------- 09 copy a trip
def copy_source(c):
    s, j = c.call("POST", "/trips", {"title": "Ridge walk", "starts_at": iso(START), "places": 3,
                                     "meeting_point": "Station car park"}, c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j, f"could not create a trip ({s})")
    return j["id"]


@check(9, "a")
def copy_keeps_the_trip(c):
    c.set_now(T0)
    t = copy_source(c)
    o = c.member("Olive Oak", organiser=True)
    a = c.member("Anna Ash")
    ok(c.call("PATCH", f"/trips/{t}", {"contacts": [o.id]}, c.chair), 200)
    j = ok(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, c.chair), 201)
    need(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, a)[0] == 403,
         "a member was not refused a copy with 403")
    n = j.get("id")
    need(isinstance(n, int) and n != t, "the copy has no id of its own")
    v = c.view(n)
    need(v.get("title") == "Ridge walk" and v.get("places") == 3, "the copy lost the title or the places")
    need(v.get("meeting_point") == "Station car park", "the copy lost the meeting point")
    need(set(v.get("contacts") or []) == {o.id}, "the copy lost the contacts")
    need(same_time(v.get("starts_at"), START + days(7)), "the copy does not start at the time given")


@check(9, "b")
def copy_has_nobody_and_is_not_cancelled(c):
    c.set_now(T0)
    t = copy_source(c)
    a, b = c.members("Anna Ash", "Bella Brook")
    c.fill(t, a, b)
    n = ok(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(7))}, c.chair), 201).get("id")
    v = c.view(n)
    need(v.get("places_taken") == 0 and not v.get("going") and not v.get("waiting"), "the copy came with bookings")
    need(len(c.going(t)) == 2, "copying changed the bookings of the trip copied")
    ok(c.call("POST", f"/trips/{t}/cancel", None, c.chair), 200)
    n2 = ok(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(START + days(14))}, c.chair), 201).get("id")
    need(c.view(n2).get("cancelled") is not True, "a copy of a cancelled trip is cancelled")
    s, j = c.signup(n2, a)
    need(s == 200 and isinstance(j, dict) and j.get("status") == "going", "nobody can sign up to a copy of a cancelled trip")


@check(9, "c")
def copy_refusals(c):
    c.set_now(T0)
    t = copy_source(c)
    ok(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(T0 + hours(1))}, c.chair), 201)
    count = len(ok(c.call("GET", "/trips", None, c.chair), 200).get("trips") or [])
    refused(c.call("POST", f"/trips/{t}/copy", {}, c.chair), 400)
    refused(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(T0 - days(1))}, c.chair), 400)
    refused(c.call("POST", f"/trips/{t}/copy", {"starts_at": iso(T0)}, c.chair), 400)
    need(c.call("POST", "/trips/99999/copy", {"starts_at": iso(START)}, c.chair)[0] == 404,
         "copying a trip that does not exist did not answer 404")
    trips = ok(c.call("GET", "/trips", None, c.chair), 200).get("trips") or []
    need(len(trips) == count, "a refused copy still made a trip")


# -------------------------------------------------------------------- 10 shopping into costs
def shop_trip(c, title="Winter walk", starts=START):
    a, b = c.members("Anna Ash", "Bella Brook") if not hasattr(c, "_shop_people") else c._shop_people
    c._shop_people = (a, b)
    t = c.trip(places=3, starts=starts, title=title)
    c.fill(t, a, b)
    m = add_meal(c, t)
    ok(c.call("PATCH", f"/trips/{t}/meals/{m}", {"shopper": a.id}, c.chair), 200)
    return t, a, b


def pence_values(doc, key=""):
    if isinstance(doc, dict):
        for k, v in doc.items():
            yield from pence_values(v, k)
    elif isinstance(doc, list):
        for v in doc:
            yield from pence_values(v, key)
    elif key.endswith("_pence") and isinstance(doc, int):
        yield doc


@check(10, "a", tags=("export",))
def shopping_amount_becomes_a_cost(c):
    c.set_now(T0)
    t, a, b = shop_trip(c)
    cid = cost_id_of(shopping_done(c, t, c.chair, amount="23.40"))
    found = [x for x in costs(c, t)["costs"] if x.get("id") == cid]
    need(found, "the cost_id given is not in GET /trips/{id}/costs")
    x = found[0]
    need(x.get("description") == "Shopping" and x.get("amount_pence") == 2340 and x.get("paid_by") == c.chair.id,
         "the shopping cost is not `Shopping`, 2340 pence, paid by the caller")
    st = ok(c.call("GET", f"/trips/{t}/settlement", None, c.chair), 200)
    need(st.get("total_pence") == 2340, "the shopping cost is not in the settlement")
    t2, _, _ = shop_trip(c, "Second walk", START + days(7))
    cid2 = cost_id_of(shopping_done(c, t2, a, amount=12))
    x = [y for y in costs(c, t2, a)["costs"] if y.get("id") == cid2]
    need(x and x[0].get("paid_by") == a.id and x[0].get("amount_pence") == 1200,
         "a shopper's receipt is not a cost paid by the shopper")
    t3, _, _ = shop_trip(c, "Third walk", START + days(14))
    need(200 <= shopping_done(c, t3, c.chair)[0] < 300, "marking the shopping done without an amount failed")
    need(costs(c, t3)["costs"] == [], "marking the shopping done without an amount recorded a cost")
    found = list(pence_values(export(c)))
    need(2340 in found and 1200 in found, "the shopping costs are not in the export as whole pence in a *_pence field")


@check(10, "b")
def shopping_again_changes_the_same_cost(c):
    c.set_now(T0)
    t, a, b = shop_trip(c)
    hut = ok(c.call("POST", f"/trips/{t}/costs", {"description": "Hut", "amount": "40.00", "paid_by": b.id}, b), 201)
    cid = cost_id_of(shopping_done(c, t, c.chair, amount="10.00"))
    again = cost_id_of(shopping_done(c, t, c.chair, amount="12.50"))
    need(again == cid, "marking the shopping done again gave a different cost_id")
    shop = shopping_costs(c, t)
    need(len(shop) == 1 and shop[0].get("id") == cid and shop[0].get("amount_pence") == 1250,
         "marking the shopping done again did not change the amount of that one cost")
    need(any(x.get("id") == hut.get("id") and x.get("amount_pence") == 4000 for x in costs(c, t)["costs"]),
         "the shopping changed another cost")
    ok(c.call("DELETE", f"/trips/{t}/costs/{cid}", None, c.chair), 200)
    new = cost_id_of(shopping_done(c, t, c.chair, amount="8"))
    shop = shopping_costs(c, t)
    need(len(shop) == 1 and shop[0].get("id") == new and shop[0].get("amount_pence") == 800,
         "after the shopping cost was deleted, marking the shopping done did not make a new one")


@check(10, "c")
def shopping_refusals(c):
    c.set_now(T0)
    t, a, b = shop_trip(c)
    cid = cost_id_of(shopping_done(c, t, c.chair, amount="5.00"))
    refused(shopping_done(c, t, c.chair, amount="five pounds"), 400)
    shop = shopping_costs(c, t)
    need(len(shop) == 1 and shop[0].get("id") == cid and shop[0].get("amount_pence") == 500,
         "a refused amount changed the shopping cost")
    c.set_now(START + days(1))  # accounts can be settled only once the trip has started
    ok(c.call("POST", f"/trips/{t}/settle", {}, c.chair))
    refused(shopping_done(c, t, a, amount="7.00"), 409)
    shop = shopping_costs(c, t)
    need(len(shop) == 1 and shop[0].get("amount_pence") == 500, "shopping after settling changed the costs")
