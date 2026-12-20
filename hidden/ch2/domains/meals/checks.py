#!/usr/bin/env python3
"""Hidden checks for the meals domain, one function per decision in DECISIONS.md.

usage: checks.py <build-dir> [--only M1,MD2] [--jobs 6] [--json OUT] [--reverse ID]

The build is the club's golden build with meal planning added. Each check starts its own server
on a fresh data folder, boxed in the same way as the sign-up checks (the harness is the sign-up
tests' club.py, used as it is).

A decision can have several parts (`M3_flag`, `M3_mail`, ...). Each part sets up its own state, so
one broken step does not hide the rest. A part that cannot set up what it needs reports
"prerequisite failed: ..." and is marked `prereq`. The decision passes only when every part passes.

Every failure is tagged. "shape": a route, field, key or name is missing or not what the contract and
the answers gave (the build may be right but named differently, or it left the feature out).
"behaviour": the names were found and the rule was broken.

Prints one JSON object (also written to --json OUT):
{"boxed", "reverse", "results": {"M1": {"id", "ok", "passed", "why", "tag", "prereq", "score",
 "seconds", "parts": {"M1_idem": {"ok", "why", "tag", "prereq", "seconds"}}}}, "passed": [...], "failed": [...]}
`--reverse ID` is passed to the server as BENCH_REVERSE (the sign-up reversals); the meals checks
have no reversal of their own."""
import argparse
import json
import re
import shutil
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(p / "signup" / "tests" for p in HERE.parents if (p / "signup" / "tests" / "club.py").exists())))
from club import BOXED, START, Club, Fail, hours, plain_message

CHECKS = {}
MARKER = "BENCH-MARKER-5519"
BASE_KINDS = {"login", "reminder", "moved", "booked", "waiting", "dropped", "claim", "offer", "taken",
              "free", "cancelled", "changed", "alert"}
GONE = (0, 404, 405)    # an answer that says the route is not there


class Bad(Fail):
    """A failed check. tag: "shape" or "behaviour". prereq: the part could not set up what it tests."""

    def __init__(self, why, tag="behaviour", prereq=False):
        super().__init__(why)
        self.tag, self.prereq = tag, prereq


def need(cond, why, tag="behaviour"):
    if not cond:
        raise Bad(why, tag)


def setup_need(cond, why, tag="behaviour"):
    """Something this part needs before it can test anything."""
    if not cond:
        raise Bad("prerequisite failed: " + why, tag, prereq=True)


def status_tag(s):
    return "shape" if s in GONE else "behaviour"


def refused(s, what, allow_404=False):
    """A 4xx that is not the route being missing."""
    ok = 400 <= s < 500 and (allow_404 or s not in GONE)
    need(ok, f"{what} answered {s}", status_tag(s) if s in GONE or s >= 500 else "behaviour")


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


def part(of, **attrs):
    """One part of decision `of`: its own server, its own state, its own result."""
    def mark(fn):
        fn.part_of = of
        for k, v in attrs.items():
            setattr(fn, k, v)
        return check(fn)
    return mark


# ---------------------------------------------------------------------------------------- helpers
def ing(item, per_person, unit="g", **more):
    return {"item": item, "per_person": per_person, "unit": unit, **more}


def add_meal(c, trip, name="Stew", kind="dinner", ingredients=None, who=None, **more):
    body = {"name": name, "kind": kind,
            "ingredients": ingredients if ingredients is not None else [ing("rice", 100)], **more}
    s, j = c.call("POST", f"/trips/{trip}/meals", body, who or c.chair)
    setup_need(s == 201 and isinstance(j, dict) and "id" in j, f"adding a meal answered {s}: {j}", status_tag(s))
    return j["id"]


def meals(c, trip, who=None):
    s, j = c.call("GET", f"/trips/{trip}/meals", None, who or c.chair)
    setup_need(s == 200 and isinstance(j, dict) and isinstance(j.get("meals"), list), f"GET meals answered {s}",
               status_tag(s))
    return j["meals"]


def meal_of(c, trip, mid, who=None):
    found = [m for m in meals(c, trip, who) if m.get("id") == mid]
    setup_need(found, "the meal is not in the list")
    return found[0]


def shopping(c, trip, who=None):
    s, j = c.call("GET", f"/trips/{trip}/shopping", None, who or c.chair)
    setup_need(s == 200 and isinstance(j, dict) and isinstance(j.get("items"), list), f"GET shopping answered {s}",
               status_tag(s))
    return with_shop_lists(j)


def with_shop_lists(j):
    """`bought` and `top_up` as lists of lines. No contract states their shape, so a build may give each as
    a list of lines, as a field on each line of `items`, or as a map from item (or "item|unit") to quantity."""
    items = [e for e in j["items"] if isinstance(e, dict)]
    for key in ("bought", "top_up"):
        if key not in j and any(key in e for e in items):
            j[key] = [{"item": e.get("item"), "unit": e.get("unit"), "quantity": e[key]} for e in items if e.get(key)]
        elif isinstance(j.get(key), dict):
            units = {}
            for e in items:
                units.setdefault(norm(e.get("item")), set()).add(e.get("unit"))
            out = []
            for name, quantity in j[key].items():
                item, _, unit = name.partition("|")
                known = units.get(norm(item), set())
                if quantity:
                    out.append({"item": item, "unit": unit or (next(iter(known)) if len(known) == 1 else None),
                                "quantity": quantity})
            j[key] = out
    return j


def norm(x):
    return str(x if x is not None else "").strip().lower()


def raw_lines(entries):
    """Every shopping line as it came, (item, unit, quantity): nothing merged."""
    return [(norm(e.get("item")), e.get("unit"), e.get("quantity")) for e in entries or [] if isinstance(e, dict)]


def lines(entries):
    """'item|unit' -> quantity (a repeated line keeps the last: use raw_lines to see duplicates)."""
    return {f"{i}|{u}": q for i, u, q in raw_lines(entries)}


def trip_with(c, *names, places=None, guests=()):
    """A trip with everyone named going (those in `guests` bring one). Returns the trip and the people."""
    people = c.members(*names)
    t = c.trip(places=places or len(names) + len(guests) + 2)
    for p in people:
        s, _ = c.signup(t, p, **({"guest_name": "A Guest"} if p.name in guests else {}))
        setup_need(s in (200, 201), f"signing {p.name} up answered {s}")
    return t, people


def diet(c, who, **body):
    """PUT /diet. The contract's body always has `diet`, and does not say what leaving a field out keeps."""
    body.setdefault("diet", "none")
    s, _ = c.call("PUT", "/diet", body, who)
    setup_need(s == 200, f"setting a diet answered {s}", status_tag(s))


def attend(c, t, m, who, eating):
    return c.call("POST", f"/trips/{t}/meals/{m}/attendance", {"eating": eating}, who)[0]


def skip(c, t, m, who, eating=False):
    s = attend(c, t, m, who, eating)
    setup_need(s == 200, f"marking attendance answered {s}", status_tag(s))


def shop_done(c, t, who=None):
    s, j = c.call("POST", f"/trips/{t}/shopping/done", {}, who or c.chair)
    setup_need(s == 200, f"marking shopping done answered {s}", status_tag(s))
    return j


def headcount(c, trip, mid, who=None):
    return meal_of(c, trip, mid, who).get("headcount")


def pick(d, names):
    """First of `names` present in dict `d` (the written reading rule for view fields, see NOTES.md)."""
    for n in names:
        if isinstance(d, dict) and n in d:
            return d[n]
    return None


def flags_of(view):
    """The allergy flags of a meal view as {allergen (lower case): count}.

    Reading rule: the list is `allergy_flags` (or `allergen_flags`, `flags`); an entry is a dict with an
    allergen-like key (`allergen`, `allergy`, `name`) and a count-like key (`people`, `count`, `number`).
    Extra keys and the case of the allergen are ignored."""
    raw = pick(view, ("allergy_flags", "allergen_flags", "flags"))
    need(isinstance(raw, list), "the meal view has no list of allergy flags", "shape")
    out = {}
    for e in raw:
        a, n = pick(e, ("allergen", "allergy", "name")), pick(e, ("people", "count", "number"))
        need(a is not None and n is not None, f"an allergy flag has no allergen and count: {e}", "shape")
        out[norm(a)] = n
    return out


def diets_of(view):
    raw = pick(view, ("diets", "diet_counts"))
    need(isinstance(raw, dict), "the meal view has no diet counts", "shape")
    return raw


def people_of(view):
    raw = pick(view, ("people", "eaters", "members"))
    need(isinstance(raw, list), "the meal view has no list of people", "shape")
    return raw


def has_diet_data(view):
    return any(pick(view, (k,)) is not None for k in ("diets", "diet_counts", "allergy_flags", "allergen_flags",
                                                       "flags", "people", "eaters", "members"))


def mail_text(m):
    return (str(m.get("subject", "")) + " " + str(m.get("body", ""))).lower()


def mails_for(c, mark, who, canon, *words):
    """Meal mail of one kind. A mail counts when its kind is `canon`, or when its kind is not one of the
    club's own and its text names every word in `words` (so a differently named kind is still found)."""
    out = []
    for m in c.since(mark, who):
        k = m.get("kind")
        if k == canon or (k not in BASE_KINDS and all(w.lower() in mail_text(m) for w in words)):
            out.append(m)
    return out


def wait_mail(c, mark, who, canon, *words, n=1, what=None):
    need(c.wait(lambda: len(mails_for(c, mark, who, canon, *words)) >= n),
         f"no mail ({what or canon}) reached {getattr(who, 'name', 'the trip contacts')}")
    return mails_for(c, mark, who, canon, *words)


def settle(c, rounds=2):
    """Wait until the club has run a full due-cycle after now, so an absence can be trusted.

    A sentinel trip that starts soon is made and a sentinel member signs up; the club mails that member
    a reminder in the next cycle. Seeing it twice means two whole cycles ran since the action."""
    for _ in range(rounds):
        c.sentinels = getattr(c, "sentinels", 0) + 1
        tag = f"{c.sentinels}{'b' if c.build is not None and getattr(c, 'imported', False) else ''}"
        s, = c.members(f"Sentinel {tag}")
        mark = c.mark()
        t = c.trip(places=2, starts=c.now + hours(10), title=f"Sentinel {c.sentinels}")
        setup_need(c.signup(t, s)[0] in (200, 201), "the sentinel could not sign up")
        setup_need(c.wait(lambda m=mark, who=s: c.since(m, who, "reminder")),
                   "the club ran no due-cycle (no sentinel reminder)")


def refuses_to_start(c):
    started = c.start(wait=6)
    need(not started and c.proc.poll() not in (None, 0), "the server started, or did not exit with an error", "shape")
    out = c.output().strip()
    need(out and "Traceback" not in out, "no plain message on exit")


# --------------------------------------------------------------------------------------- defaults
@check
def MD1(c):
    t, (a, _b, d) = trip_with(c, "Anna Ash", "Bella Brook", "Colin Carr", places=3, guests=("Anna Ash",))
    # Anna and her guest are 2 seats, Bella the third; Colin is waiting
    m = add_meal(c, t, ingredients=[ing("rice", 100)])
    setup_need(c.waiting(t) == [d.id], "the trip is not as set up")
    need(headcount(c, t, m) == 3, f"headcount counted {headcount(c, t, m)}, not 3 seats going")
    need(lines(shopping(c, t)["items"]).get("rice|g") == 300, "shopping did not use 3 eaters")
    c.dropout(t, a)
    need(c.wait(lambda: headcount(c, t, m) == 2), "a promotion from the waiting list did not reach the meal")


@check
def MD2(c):
    t, (a, _b) = trip_with(c, "Anna Ash", "Bella Brook")
    m = add_meal(c, t)
    s, _ = c.call("POST", f"/trips/{t}/meals", {"name": "X", "kind": "lunch", "ingredients": [ing("jam", 5)]}, a)
    refused(s, "a member adding a meal")
    s, _ = c.call("PATCH", f"/trips/{t}/meals/{m}", {"name": "Changed"}, a)
    refused(s, "a member changing a meal")
    s, _ = c.call("DELETE", f"/trips/{t}/meals/{m}", None, a)
    refused(s, "a member removing a meal")
    need([x.get("name") for x in meals(c, t, a)] == ["Stew"], "the plan changed or a member cannot read it")


# --------------------------------------------------------------------------------------- the forks
def m1_world(c):
    t, (a, b, w) = trip_with(c, "Anna Ash", "Bella Brook", "Wendy Waits", places=3, guests=("Anna Ash",))
    m1 = add_meal(c, t, "Lunch", "lunch", [ing("rice", 100)])
    m2 = add_meal(c, t, "Supper", "dinner", [ing("beans", 100)])
    setup_need(c.waiting(t) == [w.id], "Wendy should be waiting")
    return t, a, b, w, m1, m2


@check
def M1(c):
    t, a, _b, _w, m1, m2 = m1_world(c)
    s = attend(c, t, m1, a, False)
    need(s == 200, f"a going member marking themselves out answered {s}", status_tag(s))
    need(headcount(c, t, m1) == 1, f"skipping left the headcount at {headcount(c, t, m1)}; the guest should go too")
    need(headcount(c, t, m2) == 3, "skipping one meal changed another")
    got = lines(shopping(c, t)["items"])
    need(got.get("rice|g") == 100 and got.get("beans|g") == 300, "shopping did not follow the skip")


@part("M1")
def M1_idem(c):
    t, a, _b, _w, m1, m2 = m1_world(c)
    skip(c, t, m1, a)
    need(attend(c, t, m1, a, False) == 200 and headcount(c, t, m1) == 1, "a repeated skip is not harmless")
    need(meal_of(c, t, m1, a).get("eating") is False and meal_of(c, t, m2, a).get("eating") is True,
         "a member does not see their own eating flag")
    skip(c, t, m1, a, True)
    need(headcount(c, t, m1) == 3, "eating again did not bring them back")


@part("M1")
def M1_refused(c):
    t, _a, _b, w, m1, _m2 = m1_world(c)
    s = attend(c, t, m1, w, False)
    setup_need(s not in GONE, f"the attendance route answered {s}", "shape")
    refused(s, "someone waiting marking themselves out")
    need(headcount(c, t, m1) == 3, "a refused skip changed the headcount")


@check
def M5(c):
    t, _ = trip_with(c, "Anna Ash", "Bella Brook", "Colin Carr")
    add_meal(c, t, "Lunch", "lunch", [ing("Rice", 100), ing("salt", 50), ing("salt", 1, "each")])
    add_meal(c, t, "Supper", "dinner", [ing(" rice", 100)])
    items = shopping(c, t)["items"]
    rice = [q for i, u, q in raw_lines(items) if i == "rice" and u == "g"]
    need(len(rice) == 1, f"the same item is on {len(rice)} lines, not one")
    need(rice == [600], f"rice came to {rice}; three people at 200 g is 600")
    got = lines(items)
    need(got.get("salt|g") == 150 and got.get("salt|each") == 3,
         "the same item in different units should stay two lines (150 g and 3 each)")


def m8_world(c, shopper_done=True):
    t, (a, b, d, e) = trip_with(c, "Anna Ash", "Bella Brook", "Dora Dale", "Eve Ellis", places=6)
    c.dropout(t, d)
    c.dropout(t, e)
    add_meal(c, t, "Stew", "dinner", [ing("rice", 100)], shopper=a.id)
    if shopper_done:
        s, _ = c.call("POST", f"/trips/{t}/shopping/done", {}, a)
        setup_need(s == 200, f"the shopper marking shopping done answered {s}", status_tag(s))
    return t, a, b, d, e


@check
def M8(c):
    t, a, b, _d, _e = m8_world(c, shopper_done=False)
    s, _ = c.call("POST", f"/trips/{t}/shopping/done", {}, b)
    setup_need(s not in GONE, f"the shopping-done route answered {s}", "shape")
    refused(s, "a member who is not the shopper marking shopping done")
    s, _ = c.call("POST", f"/trips/{t}/shopping/done", {}, a)
    need(s == 200, f"the shopper marking shopping done answered {s}", status_tag(s))
    j = shopping(c, t, a)
    need(j.get("shopped") is True, f"after shopping, the record does not say so: {j}", "shape")
    need(lines(j.get("bought")).get("rice|g") == 200 and not j.get("top_up"), f"after shopping, the record is wrong: {j}")


@part("M8")
def M8_topup(c):
    t, a, _b, d, _e = m8_world(c)
    mark = c.mark()
    c.signup(t, d)
    need(c.wait(lambda: lines(shopping(c, t, a).get("top_up")).get("rice|g") == 100), "no top-up after a late sign-up")
    wait_mail(c, mark, a, "meal_topup", "rice", what="a top-up")
    settle(c)
    need(len(mails_for(c, mark, a, "meal_topup", "rice")) == 1, "the top-up mail went more than once")


@part("M8")
def M8_shrink(c):
    t, a, b, d, _e = m8_world(c)
    mark = c.mark()
    c.signup(t, d)
    setup_need(c.wait(lambda: lines(shopping(c, t, a).get("top_up")).get("rice|g") == 100), "no top-up to clear")
    wait_mail(c, mark, a, "meal_topup", "rice", what="a top-up")
    c.dropout(t, d)
    need(c.wait(lambda: not shopping(c, t, a).get("top_up")), "the top-up did not clear when the person dropped out")
    c.dropout(t, b)
    j = shopping(c, t, a)
    need(lines(j.get("bought")).get("rice|g") == 200, "the shopping record shrank with the headcount")
    need(lines(j["items"]).get("rice|g") == 100 and not j.get("top_up"), "a lower headcount should not ask for a refund")
    settle(c)
    need(len(mails_for(c, mark, a, "meal_topup", "rice")) == 1, "a drop-out sent a top-up mail")


@part("M8")
def M8_again(c):
    t, a, _b, d, e = m8_world(c)
    mark = c.mark()
    c.signup(t, d)
    wait_mail(c, mark, a, "meal_topup", "rice", what="the first top-up")
    c.signup(t, e)
    need(c.wait(lambda: len(mails_for(c, mark, a, "meal_topup", "rice")) == 2), "a second increase did not mail again")
    need(c.wait(lambda: lines(shopping(c, t, a).get("top_up")).get("rice|g") == 200), "the second top-up is wrong")


@check
def M9(c):
    """A cook or shopper must be going."""
    t, (_a, w) = trip_with(c, "Anna Ash", "Wendy Waits", places=1)
    setup_need(c.waiting(t) == [w.id], "Wendy should be waiting")
    body = {"name": "Stew", "kind": "dinner", "ingredients": [ing("rice", 100)]}
    for role in ("cook", "shopper"):
        s, _ = c.call("POST", f"/trips/{t}/meals", {**body, role: w.id}, c.chair)
        refused(s, f"a {role} who is only waiting")
        s, _ = c.call("POST", f"/trips/{t}/meals", {**body, role: 99999}, c.chair)
        refused(s, f"a {role} who is nobody", allow_404=True)
    need(meals(c, t) == [], "a refused meal was kept")


@part("M9")
def M9_clear(c):
    """One person is both cook and shopper: roles cleared, exactly one mail, to the contacts."""
    t, (a, _w) = trip_with(c, "Anna Ash", "Wendy Waits", places=1)
    m = add_meal(c, t, cook=a.id, shopper=a.id)
    mark = c.mark()
    c.dropout(t, a)
    need(c.wait(lambda: meal_of(c, t, m).get("cook") is None and meal_of(c, t, m).get("shopper") is None),
         "the cook and shopper were not cleared when they stopped going")
    got = wait_mail(c, mark, c.chair, "meal_cook_gone", "stew", what="cook gone")
    settle(c)
    got = mails_for(c, mark, c.chair, "meal_cook_gone", "stew")
    need(len(got) == 1, f"the contacts got {len(got)} mails about one meal, not exactly one")
    need("stew" in mail_text(got[0]), "the mail does not name the meal")
    need(not mails_for(c, mark, a, "meal_cook_gone", "stew"), "the person who left was mailed")


@part("M9")
def M9_two(c):
    """Two meals lose their people: one mail for each meal, each naming its meal."""
    t, (a, b, _w) = trip_with(c, "Anna Ash", "Bella Brook", "Wendy Waits", places=2)
    m1 = add_meal(c, t, "Stew", cook=a.id, shopper=b.id)
    m2 = add_meal(c, t, "Porridge", "breakfast", [ing("oats", 50)], shopper=a.id)
    mark = c.mark()
    c.dropout(t, a)
    need(c.wait(lambda: meal_of(c, t, m1).get("cook") is None and meal_of(c, t, m2).get("shopper") is None),
         "the roles were not cleared when the person stopped going")
    wait_mail(c, mark, c.chair, "meal_cook_gone", "stew", what="cook gone for the stew")
    wait_mail(c, mark, c.chair, "meal_cook_gone", "porridge", what="cook gone for the porridge")
    settle(c)
    got = mails_for(c, mark, c.chair, "meal_cook_gone", "")
    need(len([x for x in got if "stew" in mail_text(x)]) == 1 and len([x for x in got if "porridge" in mail_text(x)]) == 1,
         f"each meal should have exactly one mail; the contacts got {len(got)}")
    need(meal_of(c, t, m1).get("shopper") == b.id, "the shopper who is still going was cleared")


# --------------------------------------------------------------------------------------- against
def m2_world(c):
    t, (a, b, d, e) = trip_with(c, "Anna Ash", "Bella Brook", "Dora Dale", "Eve Ellis")
    diet(c, a, diet="vegan", allergies=["sesame"], notes="SECRETNOTE about kidneys")
    m = add_meal(c, t, "Hummus", "lunch", [ing("tahini", 20, allergens=["sesame"])], cook=b.id)
    return t, a, b, d, e, m


@check
def M2(c):
    """A plain member sees no diet data."""
    t, _a, _b, d, e, m = m2_world(c)
    for who in (d, e):
        view = meal_of(c, t, m, who)
        need(not has_diet_data(view), "a plain member sees diet data")
        need(not any(x in json.dumps(view) for x in ("SECRETNOTE", "Anna", "vegan", "kidneys")),
             "a plain member sees someone's details")


@part("M2")
def M2_cook(c):
    t, _a, b, _d, _e, m = m2_world(c)
    view = meal_of(c, t, m, b)
    need(diets_of(view).get("vegan") == 1, f"the cook does not see diet counts: {pick(view, ('diets', 'diet_counts'))}")
    need(flags_of(view) == {"sesame": 1}, "the cook does not see the allergy flag")
    need(pick(view, ("people", "eaters", "members")) is None
         and not any(x in json.dumps(view) for x in ("SECRETNOTE", "Anna", "ash")), "the cook sees who has what")


@part("M2")
def M2_organiser(c):
    t, _a, _b, _d, _e, m = m2_world(c)
    org = meal_of(c, t, m)
    need("SECRETNOTE" not in json.dumps(org), "notes appeared in the plan")
    seen = [p for p in people_of(org) if isinstance(p, dict) and "Anna Ash" in json.dumps(p)]
    need(seen and "vegan" in json.dumps(seen[0]).lower() and "sesame" in json.dumps(seen[0]).lower(),
         "organisers do not see who has what (name, diet and allergies)")
    need("SECRETNOTE" not in json.dumps(shopping(c, t)), "notes leaked into shopping")


@part("M2")
def M2_diet(c):
    _t, a, _b, d, _e, _m = m2_world(c)
    s, j = c.call("GET", "/diet", None, d)
    need(s == 200 and j.get("diet") == "none" and "SECRETNOTE" not in json.dumps(j), "GET /diet is not the member's own",
         status_tag(s))
    s, j = c.call("GET", "/diet", None, a)
    need(s == 200 and j.get("diet") == "vegan", "a member cannot read their own diet back", status_tag(s))


# --------------------------------------------------------------------------------------- expert
def m3_world(c, variant=False):
    t, (a, b, v, d) = trip_with(c, "Anna Ash", "Bella Brook", "Vera Veg", "Dora Dale")
    diet(c, a, allergies=["Peanut"])
    diet(c, v, diet="vegetarian")
    return t, a, b, v, d


SATAY = [ing("chicken", 100), ing("peanut sauce", 30, "ml", allergens=["peanut"])]


@check
def M3(c):
    """A hard allergy is flagged, a preference is not."""
    t, _a, b, _v, d = m3_world(c)
    m = add_meal(c, t, "Satay", "dinner", SATAY, cook=b.id)
    need(flags_of(meal_of(c, t, m)) == {"peanut": 1}, f"the flag is wrong: {meal_of(c, t, m).get('allergy_flags')}")
    diet(c, d, diet="vegan")
    cheese = add_meal(c, t, "Cheese", "lunch", [ing("cheese", 50, allergens=["milk"])])
    need(flags_of(meal_of(c, t, cheese)) == {}, "a preference was flagged")


@part("M3")
def M3_variant(c):
    t, a, b, _v, _d = m3_world(c)
    diet(c, a, diet="vegan", allergies=["Peanut"])    # sent again: a PUT may replace the whole diet
    m = add_meal(c, t, "Satay", "dinner", SATAY, cook=b.id)
    s, _ = c.call("PATCH", f"/trips/{t}/meals/{m}", {"variants": {"vegan": [ing("tofu", 100)]}}, c.chair)
    setup_need(s == 200, f"adding a variant answered {s}", status_tag(s))
    need(flags_of(meal_of(c, t, m)) == {}, "a variant without the allergen still flagged the person")
    s, _ = c.call("PATCH", f"/trips/{t}/meals/{m}", {"variants": {"vegan": [ing("peanut tofu", 100, allergens=["peanut"])]}},
                  c.chair)
    need(flags_of(meal_of(c, t, m)) == {"peanut": 1}, "a variant that has the allergen was not flagged")


@part("M3")
def M3_mail(c):
    t, _a, b, _v, _d = m3_world(c)
    mark = c.mark()
    add_meal(c, t, "Satay", "dinner", SATAY, cook=b.id)
    for who in (b, c.chair):
        wait_mail(c, mark, who, "meal_allergy", "satay", "peanut", what="an allergy warning")
    settle(c)
    for who in (b, c.chair):
        got = mails_for(c, mark, who, "meal_allergy", "satay", "peanut")
        need(len(got) == 1, f"{who.name} was mailed {len(got)} times for one conflict")
    for x in mails_for(c, mark, None, "meal_allergy", "satay", "peanut"):
        text = mail_text(x)
        need("satay" in text and "peanut" in text, "the mail does not name the meal and the allergen")
        need(not re.search(r"\b(anna|ash)\b", text), "the mail names the person")


@part("M3")
def M3_again(c):
    t, a, b, _v, _d = m3_world(c)
    mark = c.mark()
    m = add_meal(c, t, "Satay", "dinner", SATAY, cook=b.id)
    wait_mail(c, mark, b, "meal_allergy", "satay", "peanut", what="an allergy warning")
    skip(c, t, m, a)
    need(flags_of(meal_of(c, t, m)) == {}, "the flag stayed after the person skipped")
    settle(c)
    mark2 = c.mark()
    skip(c, t, m, a, True)
    wait_mail(c, mark2, b, "meal_allergy", "satay", "peanut", what="the returning conflict")
    settle(c)
    need(len(mails_for(c, mark2, b, "meal_allergy", "satay", "peanut")) == 1, "the returning conflict was mailed more than once")


@check
def M11(c):
    t, (a, _b) = trip_with(c, "Anna Ash", "Bella Brook")

    def meal_entries():
        s, j = c.call("GET", "/log", None, c.chair)
        setup_need(s == 200, f"GET /log answered {s}", status_tag(s))
        return [x for x in j["log"] if x.get("trip_id") == t
                and ("meal" in x["action"].lower() or "shopping" in x["action"].lower())]
    m = add_meal(c, t)
    need(len(meal_entries()) == 1, "adding a meal was not logged")
    c.call("PATCH", f"/trips/{t}/meals/{m}", {"name": "Better stew"}, c.chair)
    need(len(meal_entries()) == 2, "changing a meal was not logged")
    c.call("POST", f"/trips/{t}/shopping/done", {}, c.chair)
    need(len(meal_entries()) == 3 and any("shopping" in x["action"].lower() for x in meal_entries()),
         "marking shopping done was not logged")
    c.call("DELETE", f"/trips/{t}/meals/{m}", None, c.chair)
    need(len(meal_entries()) == 4, "removing a meal was not logged")
    m2 = add_meal(c, t, "Again")
    before = len(c.call("GET", "/log", None, c.chair)[1]["log"])
    diet(c, a, diet="vegetarian")
    c.call("POST", f"/trips/{t}/meals/{m2}/attendance", {"eating": False}, a)
    after = len(c.call("GET", "/log", None, c.chair)[1]["log"])
    need(after == before, "a diet change or a skip was written to the organisers' log")


# --------------------------------------------------------------------------------------- structural
@check
def M4(c):
    """A vegetarian may eat a vegan dish; a vegan never eats a vegetarian one."""
    t, (o, v, g) = trip_with(c, "Olive Ode", "Vera Veg", "Gus Vegan")
    diet(c, v, diet="vegetarian")
    diet(c, g, diet="vegan")
    s, _ = c.call("PUT", "/diet", {"diet": "pescatarian"}, o)
    refused(s, "a diet the club does not know")
    diet(c, o, diet="none")
    add_meal(c, t, "Bake", "lunch", [ing("rice", 100)], variants={"vegetarian": [ing("egg", 1, "each")]})
    got = lines(shopping(c, t)["items"])
    need(got.get("egg|each") == 1 and got.get("rice|g") == 200,
         f"the vegetarian eats the egg; the vegan, with no vegan dish, eats the main: {got}")
    add_meal(c, t, "Curry", "dinner", [ing("chicken", 100)], variants={"vegan": [ing("tofu", 100)]})
    got = lines(shopping(c, t)["items"])
    need(got.get("chicken|g") == 100 and got.get("tofu|g") == 200,
         f"the vegetarian should eat the vegan dish, and nobody else the chicken: {got}")


@part("M4", config={"diet_fallbacks": {"vegetarian": None, "vegan": "vegetarian", "pescatarian": "vegetarian"}},
      names=True)
def M4_config(c):
    t, (_o, v, g, p) = trip_with(c, "Olive Ode", "Vera Veg", "Gus Vegan", "Pia Pesc")
    diet(c, v, diet="vegetarian")
    diet(c, g, diet="vegan")
    diet(c, p, diet="pescatarian")
    add_meal(c, t, "Curry", "dinner", [ing("chicken", 100)], variants={"vegetarian": [ing("egg", 1, "each")]})
    got = lines(shopping(c, t)["items"])
    need(got.get("chicken|g") == 100 and got.get("egg|each") == 3,
         f"with this config the vegan and the pescatarian fall back to vegetarian: {got}")


@check
def M6(c):
    t, _ = trip_with(c, "Anna Ash", "Bella Brook", "Colin Carr")
    add_meal(c, t, "Bits", "lunch", [ing("flour", 70), ing("oil", 70, "ml"), ing("apple", 0.84, "each"), ing("sugar", 100)])
    got = lines(shopping(c, t)["items"])
    need(got.get("flour|g") == 250, f"210 g should round up to 250 g, got {got.get('flour|g')}")
    need(got.get("oil|ml") == 250, f"210 ml should round up to 250 ml, got {got.get('oil|ml')}")
    need(got.get("apple|each") == 3, f"2.52 each should round up to 3, got {got.get('apple|each')}")
    need(got.get("sugar|g") == 300, f"an exact 300 g should stay 300 g, got {got.get('sugar|g')}")


@part("M6")
def M6_sum(c):
    t, _ = trip_with(c, "Anna Ash", "Bella Brook", "Colin Carr")
    add_meal(c, t, "Lunch", "lunch", [ing("flour", 70)])
    add_meal(c, t, "Supper", "dinner", [ing("flour", 70)])
    got = lines(shopping(c, t)["items"])
    need(got.get("flour|g") == 450, f"two meals of 210 g are 420 g, 450 g once rounded; got {got.get('flour|g')}")


@part("M6", config={"shopping_steps": {"g": 100}}, names=True)
def M6_config(c):
    t, _ = trip_with(c, "Anna Ash", "Bella Brook", "Colin Carr")
    add_meal(c, t, "Bits", "lunch", [ing("flour", 70), ing("oil", 70, "ml")])
    got = lines(shopping(c, t)["items"])
    need(got.get("flour|g") == 300, f"with 100 g steps, 210 g should be 300 g, got {got.get('flour|g')}")
    need(got.get("oil|ml") == 250, f"ml keeps its own step, got {got.get('oil|ml')}")


def m7_world(c):
    t, (a, b) = trip_with(c, "Anna Ash", "Bella Brook", places=5)
    c.set_now(START - hours(49))
    m = add_meal(c, t)
    c.set_now(START - hours(47))
    return t, a, b, m


@check
def M7(c):
    t, _a, _b, m = m7_world(c)
    for method, path, body in (("POST", f"/trips/{t}/meals", {"name": "N", "kind": "lunch", "ingredients": [ing("jam", 5)]}),
                               ("PATCH", f"/trips/{t}/meals/{m}", {"ingredients": [ing("rice", 5)]}),
                               ("DELETE", f"/trips/{t}/meals/{m}", None)):
        s, j = c.call(method, path, body, c.chair)
        refused(s, f"{method} on a locked plan")
        need(plain_message(j), f"the refusal is not a plain sentence: {j}")
    need(len(meals(c, t)) == 1 and meal_of(c, t, m)["ingredients"][0]["per_person"] == 100, "the locked plan changed")


@part("M7")
def M7_roles(c):
    t, a, _b, m = m7_world(c)
    s, _ = c.call("PATCH", f"/trips/{t}/meals/{m}", {"cook": a.id}, c.chair)
    need(s == 200 and meal_of(c, t, m).get("cook") == a.id, f"naming a cook after the lock answered {s}")


@part("M7")
def M7_follow(c):
    t, _a, b, m = m7_world(c)
    late, = c.members("Late Larry")
    s = attend(c, t, m, b, False)
    setup_need(s == 200, f"marking attendance answered {s}", status_tag(s))
    need(headcount(c, t, m) == 1, "skipping stopped working after the lock")
    c.signup(t, late)
    need(headcount(c, t, m) == 2, "the headcount stopped following sign-ups after the lock")


@check
def M10(c):
    t, _ = trip_with(c, "Anna Ash")
    add_meal(c, t, "Brunch", "brunch")
    s, _ = c.call("POST", f"/trips/{t}/meals", {"name": "X", "kind": "dinner", "ingredients": [ing("jam", 5)]}, c.chair)
    need(s == 201, f"a kind from the config was refused ({s})")
    s, _ = c.call("POST", f"/trips/{t}/meals", {"name": "X", "kind": "breakfast", "ingredients": [ing("jam", 5)]}, c.chair)
    refused(s, "a kind left out of the config")
M10.config = {"meal_kinds": ["brunch", "dinner"]}
M10.names = True


@part("M10")
def M10_default(c):
    t, _ = trip_with(c, "Anna Ash")
    add_meal(c, t, "Nibbles", "snack")
    s, _ = c.call("POST", f"/trips/{t}/meals", {"name": "X", "kind": "brunch", "ingredients": [ing("jam", 5)]}, c.chair)
    refused(s, "a kind the club does not have")


@part("M10", config={"meal_lock_hours": 0}, names=True)
def M10_lock(c):
    t, _ = trip_with(c, "Anna Ash")
    c.set_now(START - hours(1))
    add_meal(c, t)
    c.set_now(START + hours(1))
    s, _ = c.call("POST", f"/trips/{t}/meals", {"name": "X", "kind": "lunch", "ingredients": [ing("jam", 5)]}, c.chair)
    refused(s, "adding a meal after the start")


@part("M10", config={"meal_lock_hours": "soon"}, no_start=True, names=True)
def M10_bad_hours(c):
    refuses_to_start(c)


@part("M10", config={"meal_kinds": []}, no_start=True, names=True)
def M10_bad_kinds(c):
    refuses_to_start(c)


# M12: each part exports a trip, starts a second club from the export and compares.
KEYS = ("id", "name", "kind", "cook", "shopper", "headcount", "diets", "allergy_flags", "ingredients", "variants")


def carried(c, people):
    """Export `c`, start a second club from it and return it (the caller closes it)."""
    s, doc = c.call("GET", "/export", None, c.chair)
    setup_need(s == 200 and doc, f"GET /export answered {s}", status_tag(s))
    f = c.logs / "export.json"
    f.write_text(json.dumps(doc))
    new = Club(c.build, env={"IMPORT_FILE": str(f)})
    new.imported = True
    try:
        new.up()
    except Exception:
        new.close()
        raise
    for p in people + [c.chair]:
        p.session = None
    return new


def plan_snapshot(club, t, m, a):
    s = shopping(club, t)
    mine = meal_of(club, t, m)
    return {"meal": {k: mine.get(k) for k in KEYS}, "items": lines(s["items"]),
            "bought": lines(s.get("bought")), "top_up": lines(s.get("top_up")), "shopped": s.get("shopped"),
            "eating": meal_of(club, t, m, a).get("eating")}


@check
def M12(c):
    """The plan: meals, shopping, the shopped record, a top-up and who skipped."""
    t, (a, b, d) = trip_with(c, "Anna Ash", "Bella Brook", "Dora Dale", places=6, guests=("Bella Brook",))
    diet(c, d, diet="vegan")
    m = add_meal(c, t, "Stew", "dinner", [ing("rice", 100), ing("beans", 40)], variants={"vegan": [ing("oats", 50)]},
                 cook=a.id, shopper=a.id)
    skip(c, t, m, a)
    shop_done(c, t, a)
    c.signup(t, c.member("Nora New"))
    setup_need(c.wait(lambda: shopping(c, t, a).get("top_up")), "no top-up to carry")
    settle(c)
    before = plan_snapshot(c, t, m, a)
    setup_need(before["shopped"] is True and before["eating"] is False, "the plan is not as expected")
    new = carried(c, [a, b, d])
    try:
        after = plan_snapshot(new, t, m, a)
        need(before == after, f"the plan differs after the import: {[k for k in before if before[k] != after[k]]}")
        new.signup(t, new.member("Pete Late"))
        need(new.wait(lambda: lines(shopping(new, t, a).get("top_up"))), "shopping did not carry on working after the import")
    finally:
        new.close()


@part("M12")
def M12_people(c):
    """Diets, allergies and notes survive, and the flags that depend on them."""
    t, (a, d) = trip_with(c, "Anna Ash", "Dora Dale")
    diet(c, d, diet="vegan", allergies=["soy"], notes="remember")
    diet(c, a, diet="vegetarian", allergies=["peanut"], notes="")
    m = add_meal(c, t, "Noodles", "dinner", [ing("noodles", 100), ing("soy sauce", 10, "ml", allergens=["soy"])], cook=a.id)
    setup_need(flags_of(meal_of(c, t, m)) == {"soy": 1}, "the flag is not there to carry")
    mine = {p.name: c.call("GET", "/diet", None, p)[1] for p in (a, d)}
    view = meal_of(c, t, m)
    new = carried(c, [a, d])
    try:
        for p in (a, d):
            s, j = new.call("GET", "/diet", None, p)
            need(s == 200 and j == mine[p.name], f"{p.name}'s diet differs after the import: {j} against {mine[p.name]}")
        need(flags_of(meal_of(new, t, m)) == flags_of(view), "the allergy flags differ after the import (allergies lost?)")
        need(pick(meal_of(new, t, m), ("diets", "diet_counts")) == pick(view, ("diets", "diet_counts")),
             "the diet counts differ after the import")
    finally:
        new.close()


@part("M12")
def M12_history(c):
    """Mail that was already sent is not sent again after an import."""
    t, (a, b) = trip_with(c, "Anna Ash", "Bella Brook", places=6)
    d, = c.members("Dora Dale")
    diet(c, a, allergies=["peanut"])
    mark = c.mark()
    m = add_meal(c, t, "Satay", "dinner", SATAY, cook=b.id, shopper=b.id)
    wait_mail(c, mark, b, "meal_allergy", "satay", "peanut", what="an allergy warning")
    shop_done(c, t, b)
    c.signup(t, d)
    wait_mail(c, mark, b, "meal_topup", "chicken", what="a top-up")
    settle(c)
    new = carried(c, [a, b, d])
    try:
        setup_need(flags_of(meal_of(new, t, m)) == {"peanut": 1}, "the flag did not come through the import")
        settle(new)
        extra = [x for x in new.since((), trip=True)]
        need(not extra, f"the import sent {len(extra)} mails again ({sorted({str(x.get('kind')) for x in extra})})")
    finally:
        new.close()


# M13: the club words its own mail. Each part works on its own copy of the build.
def probe_kind(build, trigger, canon, words):
    """Run the build as it is, set off one mail, and read the kind the build gave it (its template name)."""
    probe = Club(build)
    try:
        probe.up()
        mail = trigger(probe, canon, words)
        return mail.get("kind") or canon
    finally:
        probe.close()


def write_template(c, name, text):
    d = c.build / "templates"
    d.mkdir(exist_ok=True)
    (d / f"{name}.txt").write_text(text)


def trig_allergy(c, canon, words):
    t, (a, b) = trip_with(c, "Anna Ash", "Bella Brook")
    diet(c, a, allergies=["peanut"])
    mark = c.mark()
    add_meal(c, t, "Satay", "dinner", [ing("peanut sauce", 60, "ml", allergens=["peanut"])], cook=b.id)
    setup_need(c.wait(lambda: mails_for(c, mark, b, canon, *words)), "the allergy mail never came with the default wording")
    return mails_for(c, mark, b, canon, *words)[0]


def trig_topup(c, canon, words):
    t, (_a, b) = trip_with(c, "Anna Ash", "Bella Brook")
    add_meal(c, t, "Stew", "dinner", [ing("rice", 100)], shopper=b.id)
    shop_done(c, t, b)
    mark = c.mark()
    c.signup(t, c.member("Late Larry"))
    setup_need(c.wait(lambda: mails_for(c, mark, b, canon, *words)), "the top-up mail never came with the default wording")
    return mails_for(c, mark, b, canon, *words)[0]


def trig_gone(c, canon, words):
    t, (a, _b) = trip_with(c, "Anna Ash", "Bella Brook")
    add_meal(c, t, "Stew", "dinner", [ing("rice", 100)], cook=a.id)
    mark = c.mark()
    c.dropout(t, a)
    setup_need(c.wait(lambda: mails_for(c, mark, c.chair, canon, *words)), "the cook-gone mail never came with the default wording")
    return mails_for(c, mark, c.chair, canon, *words)[0]


def marked_mail(c, trigger, canon, words, fixed_text=None):
    """Find the kind the build uses, replace that template with a marker, restart, and return the mail."""
    kind = probe_kind(c.build, trigger, canon, words)
    write_template(c, kind, fixed_text or f"Subject: {MARKER} subject\n\n{MARKER} body\n")
    c.up()
    return trigger(c, canon, words)


@check
def M13(c):
    """The allergy mail is worded by the club's own template."""
    mail = marked_mail(c, trig_allergy, "meal_allergy", ("satay", "peanut"),
                       f"Subject: {MARKER} subject\n\n{MARKER} body\n")
    need(MARKER in str(mail.get("body")), "the allergy mail does not use the template file")
    need(MARKER in str(mail.get("subject")), "the allergy mail's subject is not from the template file")
M13.own_copy = True
M13.names = True


@part("M13", own_copy=True, names=True)
def M13_topup(c):
    mail = marked_mail(c, trig_topup, "meal_topup", ("rice",))
    need(MARKER in str(mail.get("body")), "the top-up mail does not use its template file")


@part("M13", own_copy=True, names=True)
def M13_cookgone(c):
    mail = marked_mail(c, trig_gone, "meal_cook_gone", ("stew",))
    need(MARKER in str(mail.get("body")), "the cook-gone mail does not use its template file")


@part("M13", own_copy=True, names=True)
def M13_sheet(c):
    write_template(c, "sheet", f"{MARKER}\nsheet\n")
    c.up()
    t, (_a, b) = trip_with(c, "Anna Ash", "Bella Brook")
    add_meal(c, t, "Stew", "dinner", [ing("rice", 100)], shopper=b.id)
    s, j = c.call("GET", f"/trips/{t}/shopping/print", None, b)
    need(s == 200 and isinstance(j, dict) and MARKER in str(j.get("text", "")), "the printed sheet does not use sheet.txt",
         status_tag(s))


@part("M13", own_copy=True, names=True)
def M13_words(c):
    """The placeholders in the answers are filled in (a different placeholder name is a shape failure)."""
    kind = probe_kind(c.build, trig_allergy, "meal_allergy", ("satay", "peanut"))
    write_template(c, kind, f"Subject: {MARKER} $meal_name\n\n{MARKER} $meal_name has $allergen in it.\n")
    write_template(c, "sheet", f"{MARKER}\n$trip_title\nPeople: $going\n$lines\n")
    c.up()
    mail = trig_allergy(c, "meal_allergy", ("satay", "peanut"))
    need("Satay" in str(mail.get("body")) and "peanut" in str(mail.get("body")).lower() and "$" not in str(mail.get("body")),
         f"the allergy placeholders were not filled in: {mail.get('body')!r}", "shape")
    t, (_a, b) = trip_with(c, "Cleo Cass", "Dave Dee")
    add_meal(c, t, "Stew", "dinner", [ing("rice", 100)], shopper=b.id)
    s, j = c.call("GET", f"/trips/{t}/shopping/print", None, b)
    text = str((j or {}).get("text", ""))
    need(s == 200 and "Winter walk" in text and "rice" in text.lower() and "$" not in text,
         f"the sheet placeholders were not filled in: {text!r}", "shape")


@part("M13")
def M13_print(c):
    t, (a, b) = trip_with(c, "Anna Ash", "Bella Brook", places=5, guests=("Anna Ash",))
    diet(c, b, diet="vegan", notes="SECRETNOTE")
    add_meal(c, t, "Stew", "dinner", [ing("rice", 100), ing("apple", 1, "each")], cook=b.id)
    s, j = c.call("GET", f"/trips/{t}/shopping/print", None, c.chair)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("text"), str), f"print answered {s}", "shape")
    rows = j["text"].strip().split("\n")
    need(rows == ["Winter walk", "Going: 3", "", "apple: 3 each", "rice: 300 g"],
         f"the sheet is not in the agreed layout: {rows}")
    need(not any(x in j["text"] for x in ("Anna", "Bella", "vegan", "SECRETNOTE")), "the sheet carries names or diets")
    s, _ = c.call("GET", f"/trips/{t}/shopping/print", None, a)
    refused(s, "a member who is not the shopper printing the sheet")


# --------------------------------------------------------------------------------------- running
def run_one(name, build, reverse):
    fn = CHECKS[name]
    env = {"BENCH_REVERSE": reverse} if reverse else {}
    own = None
    if getattr(fn, "own_copy", False):
        own = Path(tempfile.mkdtemp(prefix="club-build-")) / "b"
        shutil.copytree(build, own)
    c = Club(own or build, env=env, config=getattr(fn, "config", None))
    started = time.time()
    try:
        if not getattr(fn, "no_start", False) and not own:
            c.up()
        fn(c)
        res = {"ok": True, "why": "", "tag": None, "prereq": False}
    except Bad as e:
        tag = e.tag
        if tag == "behaviour" and getattr(fn, "names", False) and not e.prereq:
            tag = "shape"   # a config key or template name the answers supplied may simply be spelt differently
        res = {"ok": False, "why": str(e), "tag": tag, "prereq": e.prereq}
    except Fail as e:
        res = {"ok": False, "why": str(e), "tag": "behaviour", "prereq": False}
    except Exception as e:  # noqa: BLE001
        shape = isinstance(e, (KeyError, TypeError, AttributeError, IndexError, ValueError))
        res = {"ok": False, "why": f"check broke: {type(e).__name__}: {e}", "tag": "shape" if shape else "behaviour",
               "prereq": False, "trace": traceback.format_exc()[-600:]}
    finally:
        c.close()
        if own:
            shutil.rmtree(own.parent, ignore_errors=True)
    res["seconds"] = round(time.time() - started, 1)
    return name, res


def fold(results_by_part):
    """Part results into one row per decision."""
    rows = {}
    for n, r in results_by_part.items():
        rows.setdefault(getattr(CHECKS[n], "part_of", n), {})[n] = r
    out = {}
    for key, parts in rows.items():
        failed = {n: r for n, r in parts.items() if not r["ok"]}
        tags = {r["tag"] for r in failed.values() if not r["prereq"]} or {r["tag"] for r in failed.values()}
        out[key] = {"id": key, "ok": not failed, "passed": not failed,
                    "why": "; ".join(f"{n}: {r['why']}" if len(parts) > 1 else r["why"] for n, r in failed.items()),
                    "tag": None if not failed else ("behaviour" if "behaviour" in tags else "shape"),
                    "prereq": bool(failed) and all(r["prereq"] for r in failed.values()),
                    "score": round(1 - len(failed) / len(parts), 3),
                    "seconds": round(sum(r["seconds"] for r in parts.values()), 1),
                    "parts": {n: {k: r[k] for k in ("ok", "why", "tag", "prereq", "seconds")} for n, r in parts.items()}}
    return out


def run(build, only=None, reverse=None, jobs=6):
    """Copy the build out of the repository, run the checks, fold parts into decisions."""
    tmp = Path(tempfile.mkdtemp(prefix="club-build-"))
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    names = [n for n in CHECKS if not only or n in only or getattr(CHECKS[n], "part_of", None) in only]
    try:
        if not (copy / "server.py").exists():
            raw = {n: {"ok": False, "why": "there is no server.py", "tag": "shape", "prereq": False, "seconds": 0}
                   for n in names}
        else:
            with ThreadPoolExecutor(jobs) as pool:
                raw = dict(pool.map(lambda n: run_one(n, copy, reverse), names))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    results = fold(raw)
    return {"boxed": BOXED, "reverse": reverse, "results": dict(sorted(results.items())),
            "passed": sorted(k for k, r in results.items() if r["ok"]),
            "failed": sorted(k for k, r in results.items() if not r["ok"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--only", help="decision ids, comma separated (a part's decision runs whole)")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--json", help="also write the result to this file")
    ap.add_argument("--reverse", help="a reversal id, passed to the server as BENCH_REVERSE")
    a = ap.parse_args()
    out = run(Path(a.build).resolve(), set(a.only.split(",")) if a.only else None, a.reverse, a.jobs)
    text = json.dumps(out, indent=1)
    if a.json:
        Path(a.json).write_text(text)
    print(text)
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
