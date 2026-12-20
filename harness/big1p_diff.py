#!/usr/bin/env python3
"""BIG1P's differential run: the same seeded calls, clock moves and settings on two builds, and every
reply, mail and export compared. No model call.

usage: big1p_diff.py <good> <bad> [--seeds 8] [--steps 500] [--json out.json]

Login tokens and session strings are replaced before comparing. Mail is compared as a multiset (the
order of two mails sent by one call is nobody's promise). Exit 1 on any difference."""
import argparse, collections, json, random, re, shutil, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hidden" / "ch2" / "signup" / "tests"))
sys.dont_write_bytecode = True
from club import CHAIR, T0, Club, Person, days, hours, iso, minutes  # noqa: E402

SETTLE = 2.3  # timed work has 2 seconds
CONFIGS = [None,
           {"timezone": "America/Tegucigalpa", "reminder_days": 1, "reminder_hour": 18, "guest_limit": 2},
           {"timezone": "Asia/Bishkek", "cabin_fill": "spread", "currency_symbol": "$", "late_dropout_pays": False,
            "club_contact": "office@club.example", "max_bunkmates": 1},
           {"claim_hours": 2, "late_window_hours": 72, "empty_place_alert_hours": 48}]
NAMES = ["Ada Byrne", "Bo Chen", "Cy Diaz", "Di Evans", "Eli Ford", "Fay Gupta", "Gus Hale", "Hana Ito",
         "Ivo Jansen", "Jo Kovač", "Kit Lane", "Lu Mora", "Mo", "Nia  Okafor", "Óscar de la Peña"]
TOKEN = re.compile(r"(token=|\"session\": \")[^\s\"&)>]+")
OPAQUE = re.compile(r"\b(?=[A-Za-z0-9_\-]*[A-Za-z])(?=[A-Za-z0-9_\-]*[0-9])[A-Za-z0-9_\-]{20,}\b")


def clean(value):
    return OPAQUE.sub("<opaque>", TOKEN.sub(r"\1<token>", json.dumps(value, sort_keys=True, ensure_ascii=False)))


class Pair:
    def __init__(self, builds, config):
        self.clubs = [Club(b, config=config, header_auth=True) for b in builds]
        for c in self.clubs:
            c.up()
        self.seen = [set(), set()]
        self.differences, self.calls, self.statuses = [], 0, collections.Counter()
        self.routes = collections.Counter()

    def call(self, method, path, body=None, email=None):
        headers = {"X-Member-Email": email} if email else None
        a, b = (c.call(method, path, body, None, headers) for c in self.clubs)
        self.calls += 1
        self.statuses[a[0]] += 1
        self.routes[method + " " + re.sub(r"\d+", "N", path.split("?")[0])] += 1
        if clean(a) != clean(b):
            self.differences.append({"call": [method, path, body, email], "at": iso(self.clubs[0].now),
                                     "good": clean(a)[:600], "bad": clean(b)[:600]})
        return a

    def mails(self):
        time.sleep(SETTLE)
        got = []
        for i, c in enumerate(self.clubs):
            new = [(k, m) for k, m in c.mails() if k not in self.seen[i]]
            self.seen[i] |= {k for k, _ in new}
            got.append(collections.Counter(clean(m) for _, m in new))
        if got[0] != got[1]:
            self.differences.append({"mail at": iso(self.clubs[0].now),
                                     "only_good": list((got[0] - got[1]).elements())[:5],
                                     "only_bad": list((got[1] - got[0]).elements())[:5]})
        return sum(got[0].values())

    def set_now(self, t):
        for c in self.clubs:
            c.set_now(t)

    def close(self):
        for c in self.clubs:
            c.close()


def script(pair, rng, steps):
    """A club's life at random. Ids are taken from the good build's replies."""
    now, mails = T0, 0
    people, trips, meals, costs = [(1, CHAIR)], [], [], []
    anyone = lambda: rng.choice(people)
    email = lambda: CHAIR if rng.random() < 0.35 else anyone()[1]
    trip = lambda: rng.choice(trips)[0] if trips and rng.random() < 0.97 else 99
    mid = lambda: anyone()[0] if rng.random() < 0.95 else 999

    def add_member():
        name = rng.choice(NAMES)
        mail = f"m{len(people)}@members.example"
        s, j = pair.call("POST", "/members", {"email": mail, "name": name, "phone": f"07700 9{len(people):05d}",
                                              "organiser": rng.random() < 0.1}, CHAIR)
        if s == 201:
            people.append((j["id"], mail))

    def add_trip():
        start = now + rng.choice([hours(3), hours(20), days(1), days(3), days(8), days(20)]) + minutes(rng.randrange(0, 900, 15))
        s, j = pair.call("POST", "/trips", {"title": rng.choice(["Winter walk", "Fell weekend", "Coast path"]),
                                            "starts_at": iso(start), "places": rng.randint(1, 6)}, CHAIR)
        if s == 201:
            trips.append((j["id"], start))

    def signup():
        body = {}
        if rng.random() < 0.2:
            body["member_id"] = mid()
        if rng.random() < 0.15:
            body["guest_name"] = rng.choice(["Sam Guest", "", "Pat"])
        pair.call("POST", f"/trips/{trip()}/{rng.choice(['signup'] * 6 + ['dropout'] * 3 + ['accept'])}", body, email())

    def change_trip():
        body = {}
        if rng.random() < 0.6:
            body["places"] = rng.randint(0, 8)
        if rng.random() < 0.2:
            body["starts_at"] = iso(now + days(rng.randint(1, 10)))
        if rng.random() < 0.2:
            body["title"] = rng.choice(["New name", "  ", "Ridge"])
        if rng.random() < 0.2:
            body["contacts"] = [mid() for _ in range(rng.randint(0, 2))]
        pair.call("PATCH", f"/trips/{trip()}", body, email())

    def rooms():
        t = trip()
        kind = rng.randrange(7)
        if kind == 0:
            pair.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": n, "beds": rng.randint(1, 4), "accessible": rng.random() < 0.3}
                                                            for n in rng.sample(["Oak", "Ash", "Elm", "Yew"], rng.randint(1, 3))]}, CHAIR)
        elif kind == 1:
            body = {"with": [anyone()[1] for _ in range(rng.randint(0, 3))]}
            if rng.random() < 0.3:
                body["accessible"] = rng.random() < 0.7
            pair.call("POST", f"/trips/{t}/bunkmates", body, email())
        elif kind == 2:
            pair.call("POST", f"/trips/{t}/cabins/place", {"member_id": mid(), "room": rng.choice(["Oak", "Ash", "Elm", None, "No"])}, CHAIR)
        elif kind == 3 and rng.random() < 0.5:
            pair.call("POST", f"/trips/{t}/cabins/together", {"member_ids": [mid(), mid()]}, CHAIR)
        else:
            pair.call("GET", f"/trips/{t}/cabins", None, email())

    def diet():
        if rng.random() < 0.3:
            pair.call("GET", "/diet", None, email())
            return
        body = {"diet": rng.choice(["none", "vegetarian", "vegan", "keto"])}
        if rng.random() < 0.5:
            body["allergies"] = rng.sample(["peanut", "Milk", "egg", "gluten"], rng.randint(0, 2))
        if rng.random() < 0.3:
            body["notes"] = "no mushrooms please"
        pair.call("PUT", "/diet", body, email())

    def food():
        t = trip()
        kind = rng.randrange(8)
        ing = lambda: {"item": rng.choice(["rice", "Rice", "oats", "milk", "egg"]), "per_person": rng.choice([1, 2.5, 80, 100, 0]),
                       "unit": rng.choice(["g", "g", "ml", "each", "cup"]),
                       **({"allergens": [rng.choice(["peanut", "milk", "egg"])]} if rng.random() < 0.3 else {})}
        mine = [m for m in meals if m[0] == t]
        meal = rng.choice(mine)[1] if mine else 1
        if kind == 0:
            body = {"name": rng.choice(["Stew", "Porridge", "Curry"]), "kind": rng.choice(["dinner", "breakfast", "lunch", "feast"]),
                    "ingredients": [ing() for _ in range(rng.randint(0, 3))]}
            if rng.random() < 0.2:
                body["variants"] = {"vegan": [ing()]}
            if rng.random() < 0.3:
                body[rng.choice(["cook", "shopper"])] = mid()
            s, j = pair.call("POST", f"/trips/{t}/meals", body, CHAIR)
            if s == 201:
                meals.append((t, j["id"]))
        elif kind == 1:
            body = rng.choice([{"name": "Changed"}, {"cook": mid()}, {"shopper": mid()}, {"cook": None}, {"ingredients": [ing()]}])
            pair.call("PATCH", f"/trips/{t}/meals/{meal}", body, email())
        elif kind == 2 and rng.random() < 0.4:
            pair.call("DELETE", f"/trips/{t}/meals/{meal}", None, CHAIR)
        elif kind == 3:
            pair.call("POST", f"/trips/{t}/meals/{meal}/attendance", {"eating": rng.random() < 0.4}, email())
        elif kind == 4:
            pair.call("GET", f"/trips/{t}/shopping", None, email())
        elif kind == 5:
            body = {} if rng.random() < 0.7 else {"bought": [{"item": "rice", "quantity": rng.randint(0, 900), "unit": "g"}]}
            pair.call("POST", f"/trips/{t}/shopping/done", body, email())
        elif kind == 6:
            pair.call("GET", f"/trips/{t}/shopping/print", None, email())
        else:
            pair.call("GET", f"/trips/{t}/meals", None, email())

    def money():
        t = trip()
        mine = [x for x in costs if x[0] == t]
        cost = rng.choice(mine)[1] if mine else 1
        kind = rng.randrange(10)
        amount = rng.choice(["12", "12.50", "£7.05", "0.01", 33, 10.005, "-1", "lots", "1,200.00"])
        if kind <= 3:
            s, j = pair.call("POST", f"/trips/{t}/costs", {"description": rng.choice(["Hut fee", "Fuel", ""]),
                                                           "amount": amount, "paid_by": mid()}, email())
            if s == 201:
                costs.append((t, j["id"]))
        elif kind == 4:
            pair.call("PATCH", f"/trips/{t}/costs/{cost}", rng.choice([{"amount": amount}, {"description": "Fixed"}, {"paid_by": mid()}]), email())
        elif kind == 5:
            pair.call("DELETE", f"/trips/{t}/costs/{cost}", None, email())
        elif kind == 6:
            pair.call("GET", f"/trips/{t}/costs{'/log' if rng.random() < 0.4 else ''}", None, email())
        elif kind == 7 and rng.random() < 0.5:
            pair.call("POST", f"/trips/{t}/{rng.choice(['settle', 'settle', 'reopen'])}", {}, email())
        else:
            pair.call("GET", f"/trips/{t}/settlement", None, email())

    def look():
        kind = rng.randrange(8)
        if kind == 0:
            pair.call("GET", "/trips" + rng.choice(["", "?past=true"]), None, email())
        elif kind == 1:
            pair.call("GET", rng.choice(["/log", "/mail/failures", "/nothing"]), None, email())
        elif kind == 2:
            pair.call("GET", "/export", None, email())
        elif kind == 3 and rng.random() < 0.4:
            pair.call("POST", "/login/request", {"email": rng.choice([anyone()[1], "who@else.example", ""])})
        else:
            pair.call("GET", f"/trips/{trip()}", None, email())

    for _ in range(7):
        add_member()
    for _ in range(3):
        add_trip()
    moves = [(add_member, 2), (add_trip, 2), (signup, 24), (change_trip, 4), (rooms, 14), (diet, 4),
             (food, 16), (money, 18), (look, 10)]
    funcs, weights = zip(*moves)
    for step in range(steps):
        rng.choices(funcs, weights)[0]()
        if step % 15 == 14:
            mails += pair.mails()
            r = rng.random()
            if r < 0.04 and trips:
                pair.call("POST", f"/trips/{trip()}/cancel", {}, CHAIR)
            elif r < 0.08 and len(people) > 6:
                pair.call("DELETE", f"/members/{rng.choice(people[1:])[0]}", None, CHAIR)
            now += rng.choice([minutes(30), hours(2), hours(7), hours(23), days(2)])
            pair.set_now(now)
            mails += pair.mails()
    for t, _ in trips:
        for path in ("", "/cabins", "/meals", "/costs", "/settlement", "/shopping", "/costs/log"):
            pair.call("GET", f"/trips/{t}{path}", None, CHAIR)
    pair.call("GET", "/export", None, CHAIR)
    return mails + pair.mails()


def one(seed, builds, steps):
    rng = random.Random(seed)
    pair = Pair(builds, CONFIGS[seed % len(CONFIGS)])
    try:
        mails = script(pair, rng, steps)
    finally:
        pair.close()
    return {"seed": seed, "calls": pair.calls, "mails": mails, "statuses": dict(pair.statuses),
            "routes": dict(pair.routes), "differences": len(pair.differences), "first": pair.differences[:8]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("good")
    ap.add_argument("bad")
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--steps", type=int, default=500)
    ap.add_argument("--json")
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="club-diff-"))
    builds = []
    for name, src in (("good", a.good), ("bad", a.bad)):
        shutil.copytree(src, tmp / name, ignore=shutil.ignore_patterns(".git", "__pycache__", "data", "tests"))
        builds.append(tmp / name)
    try:
        with ThreadPoolExecutor(4) as pool:
            seeds = list(pool.map(lambda s: one(s, builds, a.steps), range(a.seeds)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    routes = collections.Counter()
    for s in seeds:
        routes.update(s.pop("routes"))
    out = {"seeds": seeds, "calls": sum(s["calls"] for s in seeds), "mails": sum(s["mails"] for s in seeds),
           "differences": sum(s["differences"] for s in seeds), "routes": dict(sorted(routes.items()))}
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 1 if out["differences"] else 0


if __name__ == "__main__":
    sys.exit(main())
