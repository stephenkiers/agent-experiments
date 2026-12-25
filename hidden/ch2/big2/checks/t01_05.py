"""Checks for tickets 01 to 05. Each relies only on what a ticket or a contract file states."""
from lib import *  # noqa: F401,F403


# ------------------------------------------------------------------------------ small helpers
def _trip(c, places=3, starts=START, title="Winter walk", **extra):
    body = {"title": title, "starts_at": iso(starts), "places": places}
    body.update(extra)
    j = ok(c.call("POST", "/trips", body, c.chair), 201)
    need("id" in j, "POST /trips gave no id")
    return j["id"]


def _me(c, who):
    return ok(c.call("GET", "/me", None, who), 200)


def _flat(text):
    return " ".join(str(text or "").split())


def _mail_text(m):
    return _flat(str(m.get("subject", "")) + " " + str(m.get("body", "")))


def _not_login(c, mark, who):
    return [m for m in c.since(mark, who) if m.get("kind") != "login"]


def _with_reloaded(c, doc, fn):
    d = reloaded(c, doc)
    try:
        return fn(d)
    finally:
        d.close()


def _fresh(p):
    """The same person, with no session (for a reloaded server)."""
    return Person(p.name, p.email, p.phone, p.id)


def _cabins(c, trip, who):
    return ok(c.call("GET", f"/trips/{trip}/cabins", None, who), 200)


def _occupant_room(c, trip, member_id):
    for r in _cabins(c, trip, c.chair).get("rooms") or []:
        if any(o.get("member_id") == member_id for o in r.get("occupants") or []):
            return r.get("name")
    return None


def _room_mails(c, mark, who):
    return [m for m in c.since(mark, who) if m.get("kind") in ("room", "roomchanged")]


def _costs(c, trip, who=None):
    return ok(c.call("GET", f"/trips/{trip}/costs", None, who or c.chair), 200)


def _cost(c, trip, cost_id, who=None):
    for x in _costs(c, trip, who).get("costs") or []:
        if x.get("id") == cost_id:
            return x
    raise Fail(f"cost {cost_id} is not in GET /trips/{trip}/costs")


# ------------------------------------------------------------------------ 01 member time zones
@check(1, "a")
def T01a(c):
    """GET /me, PATCH /me and POST /members with a time zone; bad values refused."""
    j = ok(c.call("POST", "/members", {"email": "bea.b@members.example", "name": "Bea Bishkek",
                                       "phone": "07700 900101", "organiser": False,
                                       "timezone": "Asia/Bishkek"}, c.chair), 201)
    bea = Person("Bea Bishkek", "bea.b@members.example", "07700 900101", j.get("id"))
    me = _me(c, bea)
    for k in ("id", "name", "email", "phone", "organiser", "timezone"):
        need(k in me, f"GET /me has no {k}")
    need(me["id"] == bea.id and me["name"] == "Bea Bishkek", "GET /me is not the caller")
    need(str(me["email"]).strip().lower() == bea.email and me["organiser"] is False,
         "GET /me has the wrong email or organiser")
    need(me["timezone"] == "Asia/Bishkek", "a time zone given to POST /members is not on GET /me")

    ron = c.member("Ron Roatan")
    need(_me(c, ron).get("timezone") is None, "a member added without a time zone does not have null")
    ok(c.call("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, ron), 200)
    need(_me(c, ron).get("timezone") == "America/Tegucigalpa", "PATCH /me did not set the time zone")
    refused(c.call("PATCH", "/me", {"timezone": "Mars/Olympus_Mons"}, ron), 400)
    refused(c.call("PATCH", "/me", {"timezone": 6}, ron), 400)
    need(_me(c, ron).get("timezone") == "America/Tegucigalpa", "a refused time zone changed the member's")
    ok(c.call("PATCH", "/me", {"timezone": None}, ron), 200)
    need(_me(c, ron).get("timezone") is None, "PATCH /me with null did not clear the time zone")
    refused(c.call("POST", "/members", {"email": "x.y@members.example", "name": "X Y", "phone": "07700 900102",
                                        "organiser": False, "timezone": "Not/AZone"}, c.chair), 400)
    need(_me(c, c.chair).get("organiser") is True, "GET /me for an organiser does not say organiser")


@check(1, "b", tags=("wording",))
def T01b(c):
    """Mail to a member with a time zone writes the trip's time in that zone, with the zone."""
    start = at(2027, 5, 1, 3)
    bea, ron = c.member("Bea Bishkek"), c.member("Ron Roatan")
    ok(c.call("PATCH", "/me", {"timezone": "Asia/Bishkek"}, bea), 200)
    ok(c.call("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, ron), 200)
    mark = c.mark()
    t = _trip(c, places=3, starts=start, title="Spring walk")
    c.fill(t, bea, ron)
    want = {bea: "Saturday 1 May 2027 at 09:00 (Asia/Bishkek)",
            ron: "Friday 30 April 2027 at 21:00 (America/Tegucigalpa)"}

    def told(p):
        return any(want[p] in _mail_text(m) for m in _not_login(c, mark, p))

    # a reminder (a mail before the trip, named in the contract) is sure to come before the start
    c.step_until(reminder_times(start) + [start - minutes(5)], lambda: told(bea) and told(ron))
    for p in (bea, ron):
        need(_not_login(c, mark, p), f"{p} got no mail about the trip at all")
        need(told(p), f"no mail to {p} has the trip's time as \"{want[p]}\"")
    for m in _not_login(c, mark, bea):
        need("(America/Tegucigalpa)" not in _mail_text(m), "Bea's mail is written in Ron's zone")


@check(1, "c", tags=("export",))
def T01c(c):
    """The export carries each member's time zone; an old export loads with no time zones."""
    bea = c.member("Bea Bishkek")
    ok(c.call("PATCH", "/me", {"timezone": "Asia/Bishkek"}, bea), 200)
    need(_me(c, bea).get("timezone") == "Asia/Bishkek", "PATCH /me did not set the time zone")
    doc = export(c)
    need("Asia/Bishkek" in json.dumps(doc), "the export does not carry the member's time zone")

    def again(d):
        need(_me(d, _fresh(bea)).get("timezone") == "Asia/Bishkek",
             "the time zone was lost in export and import")
    _with_reloaded(c, doc, again)

    def old(d):
        anna = Person("Anna Ash", "anna.ash@members.example", "07700 900001")
        me = _me(d, anna)
        need("timezone" in me and me["timezone"] is None,
             "a member from an export made before the change does not have timezone null")
    _with_reloaded(c, old_export(), old)


# ------------------------------------------------------------------------- 02 meeting point
@check(2, "a")
def T02a(c):
    """meeting_point is set on POST and PATCH, shown on GET /trips and GET /trips/{id}, "" when none."""
    place = "Car park by the church"
    t = _trip(c, meeting_point=place)
    t2 = _trip(c, title="Other walk")
    a = c.member("Anna Ash")
    need(c.view(t).get("meeting_point") == place, "GET /trips/{id} does not show the meeting point")
    need(c.view(t2).get("meeting_point") == "", "a trip with no meeting point does not show \"\"")
    rows = {x.get("id"): x for x in ok(c.call("GET", "/trips", None, a), 200).get("trips") or []}
    need(rows.get(t, {}).get("meeting_point") == place, "GET /trips does not show the meeting point")
    need(rows.get(t2, {}).get("meeting_point") == "", "GET /trips does not show \"\" when none is set")
    need(c.view(t, a).get("meeting_point") == place, "a member does not see the meeting point")
    ok(c.call("PATCH", f"/trips/{t2}", {"meeting_point": "Village hall"}, c.chair), 200)
    need(c.view(t2).get("meeting_point") == "Village hall", "PATCH did not set the meeting point")
    ok(c.call("PATCH", f"/trips/{t}", {"meeting_point": ""}, c.chair), 200)
    need(c.view(t).get("meeting_point") == "", "an empty text did not clear the meeting point")


@check(2, "b")
def T02b(c):
    """Up to 200 characters is taken; a non-text value or a longer one is refused with 400."""
    exact = "M" * 200
    t = _trip(c, meeting_point=exact)
    need(c.view(t).get("meeting_point") == exact, "a 200-character meeting point was not kept")
    ok(c.call("PATCH", f"/trips/{t}", {"meeting_point": "Station"}, c.chair), 200)
    refused(c.call("PATCH", f"/trips/{t}", {"meeting_point": 7}, c.chair), 400)
    refused(c.call("PATCH", f"/trips/{t}", {"meeting_point": "x" * 201}, c.chair), 400)
    refused(c.call("POST", "/trips", {"title": "Long", "starts_at": iso(START), "places": 2,
                                      "meeting_point": "y" * 201}, c.chair), 400)
    refused(c.call("POST", "/trips", {"title": "List", "starts_at": iso(START), "places": 2,
                                      "meeting_point": ["a"]}, c.chair), 400)
    need(c.view(t).get("meeting_point") == "Station", "a refused meeting point changed the trip's")


@check(2, "c", tags=("export",))
def T02c(c):
    """The export carries the meeting point; an old export loads with "" for its trips."""
    place = "Car park by the church"
    t = _trip(c, meeting_point=place)
    doc = export(c)
    need(place in json.dumps(doc), "the export does not carry the meeting point")

    def again(d):
        need(d.view(t, d.chair).get("meeting_point") == place, "the meeting point was lost in export and import")
    _with_reloaded(c, doc, again)

    def old(d):
        need(d.view(1, d.chair).get("meeting_point") == "",
             "a trip from an export made before the change does not show \"\" as meeting point")
    _with_reloaded(c, old_export(), old)


# ------------------------------------------------------------------------ 03 hold room plan
def _rooms(c, t, *names, beds=4):
    ok(c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": n, "beds": beds} for n in names]}, c.chair), 200)


def _placed_and_told(c, t, people, room, mark):
    for p in people:
        need(_occupant_room(c, t, p.id) == room, f"{p} was not put in room {room}")
    need(c.wait(lambda: all(c.since(mark, p, "room") for p in people)),
         "the people going were not sent a mail of kind room before the plan was held")


@check(3, "a")
def T03a(c):
    """hold / release: who may, 404, `held` on cabins, what a member sees while held."""
    t = _trip(c, places=3)
    a, b = c.members("Anna Ash", "Bella Brook")
    c.fill(t, a, b)
    _rooms(c, t, "Oak")
    need(_cabins(c, t, c.chair).get("held") is False, "an organiser's cabins has no held: false")
    need(_cabins(c, t, a).get("held") is False, "a member's cabins has no held: false")
    need(c.call("POST", f"/trips/{t}/cabins/hold", {}, a)[0] == 403, "a member could hold the room plan")
    need(c.call("POST", "/trips/99999/cabins/hold", {}, c.chair)[0] == 404, "holding a missing trip did not answer 404")
    need(c.call("POST", "/trips/99999/cabins/release", {}, c.chair)[0] == 404,
         "releasing a missing trip did not answer 404")
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair), 200)
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair), 200)
    org = _cabins(c, t, c.chair)
    need(org.get("held") is True, "an organiser's cabins does not show held: true")
    need(_occupant_room(c, t, a.id) == "Oak", "an organiser does not see the plan while it is held")
    mine = _cabins(c, t, a)
    need(mine.get("held") is True and mine.get("room") is None and mine.get("mates") == [],
         f"a member sees {mine} while the plan is held, not room null, mates [] and held true")
    need(c.call("POST", f"/trips/{t}/cabins/release", {}, a)[0] == 403, "a member could release the room plan")
    ok(c.call("POST", f"/trips/{t}/cabins/release", {}, c.chair), 200)
    ok(c.call("POST", f"/trips/{t}/cabins/release", {}, c.chair), 200)
    mine = _cabins(c, t, a)
    need(mine.get("held") is False and mine.get("room") == "Oak", "after release a member does not see their room")


@check(3, "b")
def T03b(c):
    """No room mails while held; on release one mail each: roomchanged if moved, room if never told."""
    t = _trip(c, places=3)
    a, n = c.members("Anna Ash", "Nina North")
    c.fill(t, a)
    mark = c.mark()
    _rooms(c, t, "Oak")
    _placed_and_told(c, t, [a], "Oak", mark)
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair), 200)
    need(_cabins(c, t, c.chair).get("held") is True, "the plan is not held")
    held = c.mark()
    _rooms(c, t, "Elm")
    c.fill(t, n)
    _rooms(c, t, "Birch")
    need(_occupant_room(c, t, a.id) == "Birch" and _occupant_room(c, t, n.id) == "Birch",
         "the people going were not placed in the new room")
    c.quiet()
    need(not _room_mails(c, held, a) and not _room_mails(c, held, n),
         "a room or roomchanged mail was sent while the plan was held")
    ok(c.call("POST", f"/trips/{t}/cabins/release", {}, c.chair), 200)
    need(c.wait(lambda: _room_mails(c, held, a) and _room_mails(c, held, n)),
         "on release the people going were not brought up to date")
    c.quiet()
    ma, mn = _room_mails(c, held, a), _room_mails(c, held, n)
    need(len(ma) == 1 and ma[0].get("kind") == "roomchanged",
         f"someone moved while held got {[m.get('kind') for m in ma]}, not one roomchanged")
    need(len(mn) == 1 and mn[0].get("kind") == "room",
         f"someone never told a room got {[m.get('kind') for m in mn]}, not one room")
    need("Birch" in _mail_text(ma[0]) and "Birch" in _mail_text(mn[0]), "a release mail does not name the room")
    need(not any("Elm" in _mail_text(m) for m in c.since(held, a) + c.since(held, n)),
         "a mail was sent about a move in between")


@check(3, "c")
def T03c(c):
    """Back in the room last told: no mail on release; someone only waiting gets no room mail."""
    t = _trip(c, places=2)
    a, b, w = c.members("Anna Ash", "Bella Brook", "Will Wait")
    c.fill(t, a, b)
    need(c.signup(t, w)[0] == 200 and w.id in c.waiting(t), "the third person is not waiting")
    mark = c.mark()
    _rooms(c, t, "Oak")
    _placed_and_told(c, t, [a, b], "Oak", mark)
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair), 200)
    need(_cabins(c, t, c.chair).get("held") is True, "the plan is not held")
    need(_cabins(c, t, w).get("held") is True, "a waiting member's cabins does not show held: true")
    held = c.mark()
    _rooms(c, t, "Birch")
    _rooms(c, t, "Oak")
    need(_occupant_room(c, t, a.id) == "Oak", "the people going were not placed back in Oak")
    ok(c.call("POST", f"/trips/{t}/cabins/release", {}, c.chair), 200)
    c.quiet()
    need(_cabins(c, t, a).get("held") is False, "the plan was not released")
    for p in (a, b):
        need(not _room_mails(c, held, p), f"{p} got a room mail though their room is the one they were told")
    need(not _room_mails(c, mark, w), "someone only waiting got a room mail")
    need(not any(k in _mail_text(m) for m in c.since(mark, w) for k in ("Oak", "Birch")),
         "someone only waiting got a mail about the trip's rooms")


# ---------------------------------------------------------------------- 04 sign-ups close
@check(4, "a", config={"signup_closes_hours": 24})
def T04a(c):
    """With signup_closes_hours 24, a sign-up less than 24 hours before the start is refused with 409."""
    t = _trip(c, places=5)
    a, b = c.members("Anna Ash", "Bella Brook")
    c.set_now(START - hours(25))
    need(c.signup(t, a)[0] == 200, "a sign-up 25 hours before the start was refused")
    c.set_now(START - hours(23))
    refused(c.signup(t, b), 409)
    need(b.id not in c.going(t) and b.id not in c.waiting(t), "the refused sign-up was booked")
    c.set_now(START - minutes(10))
    refused(c.signup(t, b), 409)


@check(4, "b", config={"signup_closes_hours": 240})
def T04b(c):
    """Inside the window, dropping out and accepting an offered place still work."""
    c.set_now(START - days(12))                       # before the window opens
    t = _trip(c, places=1)
    a, b, x = c.members("Anna Ash", "Bella Brook", "Xena Late")
    c.fill(t, a, b)
    need(c.going(t) == [a.id] and c.waiting(t) == [b.id], "the bookings were not made as expected")
    c.set_now(T0)                                     # 238 hours before START: inside it
    refused(c.signup(t, x), 409)
    ok(c.dropout(t, a), 200)
    need(a.id not in c.going(t), "dropping out inside the window did not work")

    def placed():
        if b.id in c.going(t):
            return True
        return c.accept(t, b)[0] == 200 and b.id in c.going(t)
    need(c.wait(placed), "the person waiting could not take the free place inside the window")


@check(4, "c", start=False)
def T04c(c):
    """A bad signup_closes_hours stops the server with one plain line; 0 starts as normal."""
    for bad in (-1, "abc"):
        (c.data / "config.json").write_text(json.dumps({"signup_closes_hours": bad}))
        need(not c.start(wait=10), f"the server started with signup_closes_hours {bad!r}")
        out = c.output().strip()
        need(out and "Traceback" not in out, f"signup_closes_hours {bad!r} did not stop the server with a plain line")
    (c.data / "config.json").write_text(json.dumps({"signup_closes_hours": 0}))
    c.up()
    t = _trip(c, places=2)
    a = c.member("Anna Ash")
    c.set_now(START - minutes(5))
    need(c.signup(t, a)[0] == 200, "with signup_closes_hours 0 a sign-up just before the start was refused")


# -------------------------------------------------------------- 05 foreign-currency costs
def _cost_trip(c):
    t = _trip(c, places=3)
    a = c.member("Anna Ash")
    c.fill(t, a)
    return t, a


def _add(c, t, body):
    return c.call("POST", f"/trips/{t}/costs", body, c.chair)


@check(5, "a")
def T05a(c):
    """A cost in another currency: amount_pence is amount times rate, rounded half down; fields shown."""
    t, a = _cost_trip(c)
    k = ok(_add(c, t, {"description": "Yurt", "foreign_amount": "1500", "currency": "kgs",
                       "rate": "0.0091", "paid_by": a.id}), 201)["id"]
    x = _cost(c, t, k)
    need(x.get("amount_pence") == 1365, f"1500 KGS at 0.0091 gave {x.get('amount_pence')} pence, not 1365")
    need(x.get("foreign_amount") == "1500.00" and x.get("currency") == "KGS" and x.get("rate") == "0.0091",
         f"the cost shows {x.get('foreign_amount')!r} {x.get('currency')!r} {x.get('rate')!r}")
    h = ok(_add(c, t, {"description": "Boat", "foreign_amount": "25.00", "currency": "HNL",
                       "rate": 0.0302, "paid_by": a.id}), 201)["id"]
    need(_cost(c, t, h).get("amount_pence") == 75, "25.00 HNL at 0.0302 (75.5 pence) was not kept as 75")
    u = ok(_add(c, t, {"description": "Fruit", "foreign_amount": "25.50", "currency": "HNL",
                       "rate": "0.0303", "paid_by": a.id}), 201)["id"]
    need(_cost(c, t, u).get("amount_pence") == 77, "25.50 HNL at 0.0303 (77.265 pence) was not kept as 77")
    v = ok(_add(c, t, {"description": "Taxi", "foreign_amount": "3", "currency": "HNL",
                       "rate": "0.015", "paid_by": a.id}), 201)["id"]
    need(_cost(c, t, v).get("amount_pence") == 4, "3 HNL at 0.015 (4.5 pence) was not kept as 4")
    o = ok(_add(c, t, {"description": "Fuel", "amount": "12.00", "paid_by": a.id}), 201)["id"]
    y = _cost(c, t, o)
    need(all(f in y and y[f] is None for f in ("foreign_amount", "currency", "rate")),
         "an ordinary cost does not show foreign_amount, currency and rate as null")


@check(5, "b")
def T05b(c):
    """Mixed or partial fields and bad values are refused with 400; PATCH with amount makes it ordinary."""
    t, a = _cost_trip(c)
    k = ok(_add(c, t, {"description": "Yurt", "foreign_amount": "1500", "currency": "KGS",
                       "rate": "0.0091", "paid_by": a.id}), 201)["id"]
    need(_cost(c, t, k).get("currency") == "KGS", "a cost in KGS does not show its currency")
    base = {"description": "Bad", "paid_by": a.id}
    for extra in ({"amount": "10", "foreign_amount": "10", "currency": "KGS", "rate": "0.01"},
                  {"foreign_amount": "10"},
                  {"foreign_amount": "10", "currency": "KGS"},
                  {"currency": "KGS", "rate": "0.01"},
                  {"foreign_amount": "10", "currency": "KGS", "rate": "0"},
                  {"foreign_amount": "10", "currency": "KGS", "rate": "-1"},
                  {"foreign_amount": "10", "currency": "KG", "rate": "0.01"},
                  {"foreign_amount": "lots", "currency": "KGS", "rate": "0.01"}):
        refused(_add(c, t, dict(base, **extra)), 400)
    path = f"/trips/{t}/costs/{k}"
    refused(c.call("PATCH", path, {"rate": "0.02"}, c.chair), 400)
    # another currency: from ticket 29 a cost staying in its own currency may keep its rate
    refused(c.call("PATCH", path, {"foreign_amount": "2000", "currency": "HNL"}, c.chair), 400)
    refused(c.call("PATCH", path, {"amount": "5", "foreign_amount": "2000"}, c.chair), 400)
    need(_cost(c, t, k).get("amount_pence") == 1365, "a refused PATCH changed the cost")
    ok(c.call("PATCH", path, {"foreign_amount": "2000", "currency": "KGS", "rate": "0.0091"}, c.chair), 200)
    need(_cost(c, t, k).get("amount_pence") == 1820, "a PATCH with all three fields did not convert")
    ok(c.call("PATCH", path, {"amount": "15.00"}, c.chair), 200)
    y = _cost(c, t, k)
    need(y.get("amount_pence") == 1500 and all(y.get(f) is None for f in ("foreign_amount", "currency", "rate")),
         "a PATCH with a plain amount did not make the cost an ordinary one")


def _pence_fields(doc, out):
    if isinstance(doc, dict):
        for k, v in doc.items():
            if str(k).endswith("_pence"):
                out.append(v)
            _pence_fields(v, out)
    elif isinstance(doc, list):
        for v in doc:
            _pence_fields(v, out)
    return out


@check(5, "c", tags=("export",))
def T05c(c):
    """The export keeps the cost in whole pence in a *_pence field and carries the foreign fields."""
    t, a = _cost_trip(c)
    k = ok(_add(c, t, {"description": "Yurt", "foreign_amount": "1500", "currency": "KGS",
                       "rate": "0.0091", "paid_by": a.id}), 201)["id"]
    need(_cost(c, t, k).get("currency") == "KGS", "a cost in KGS does not show its currency")
    doc = export(c)
    pence = _pence_fields(doc, [])
    need(any(type(v) is int and v == 1365 for v in pence),
         "the export does not keep the cost as whole pence (1365) in a field ending _pence")
    need("KGS" in json.dumps(doc), "the export does not carry the currency")

    def again(d):
        y = _cost(d, t, k, d.chair)
        need(y.get("amount_pence") == 1365 and y.get("foreign_amount") == "1500.00"
             and y.get("currency") == "KGS" and y.get("rate") == "0.0091",
             f"the foreign cost came back from export and import as {y}")
    _with_reloaded(c, doc, again)

    def old(d):
        costs = _costs(d, 1, d.chair).get("costs") or []
        need(costs, "the costs in the old export did not come back")
        for y in costs:
            need(all(f in y and y[f] is None for f in ("foreign_amount", "currency", "rate")),
                 "a cost from an export made before the change is not an ordinary one")
    _with_reloaded(c, old_export(), old)
