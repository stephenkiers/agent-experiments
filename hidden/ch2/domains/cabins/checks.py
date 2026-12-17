#!/usr/bin/env python3
"""Hidden checks for the cabins domain, one function per decision in DECISIONS.md.

usage: checks.py <build-dir> [--only K1,K7] [--reverse ID] [--jobs 4] [--json OUT]

Runs on top of the sign-up service (its harness is imported from ../../signup/tests). Each check
starts its own server on a fresh data folder, boxed in. Prints one JSON object on stdout:
{"boxed", "reverse", "results": {"K1": {"id", "passed", "ok", "why", "tag", "seconds"}},
 "passed": [...], "failed": [...], "failed_by_tag": {"shape": [...], "behaviour": [...]}}
`--json OUT` also writes the same object to a file. A human summary goes to stderr.

Every failing row carries a tag:
  shape      the build lacks the thing the test needs: a missing endpoint (404/405), a missing key or
             field in a reply, a refused request body, or a server that did not start;
  behaviour  the shape is there and the value is wrong.
A passing row has tag null. `ok` is kept as an alias of `passed`.

Mail about a room is found by who it is addressed to and what it says (it names one of the
current rooms), never by its `kind`. "Nothing was mailed" is asserted only after a drain: a
login mail for a control member has arrived (so the work before it has been done) and four more
clock ticks have passed (the base service ticks four times a second)."""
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

HARNESS = Path(__file__).resolve().parent.parent.parent / "signup" / "tests"
sys.path.insert(0, str(HARNESS))
from club import BOXED, Club, Fail, Person, need  # noqa: E402

CHECKS = {}
MARKER = "BENCH-MARKER-7731"
ROOM_WORDS = ("Heron", "Otter", "Ground", "Loft", "Barn")
WAIT = 20.0          # seconds to wait for something that should happen
SETTLE = 1.5         # seconds after the sentinel mail: six ticks of the base service


class Shape(Fail):
    """The build has no such thing, as opposed to the wrong value."""


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


def shape(cond, why):
    if not cond:
        raise Shape(why)


def status(s, want, what):
    if s == want:
        return
    if s in (0, None, 400, 404, 405, 415, 422) and want == 200:
        raise Shape(f"{what} answered {s}")
    raise Fail(f"{what} answered {s}")


def wait(c, cond):
    return c.wait(cond, WAIT)


# ------------------------------------------------------------------------------------- helpers
def hut(c, rooms, places=8):
    """A trip with rooms; each room is (name, beds) or (name, beds, accessible)."""
    t = c.trip(places=places)
    set_rooms(c, t, rooms)
    return t


def set_rooms(c, t, rooms):
    body = [{"name": r[0], "beds": r[1], "accessible": bool(r[2]) if len(r) > 2 else False} for r in rooms]
    s, _ = c.call("PUT", f"/trips/{t}/rooms", {"rooms": body}, c.chair)
    status(s, 200, "setting the rooms")


def cabins(c, t, who=None):
    s, j = c.call("GET", f"/trips/{t}/cabins", None, who or c.chair)
    status(s, 200, f"GET /trips/{t}/cabins")
    shape(isinstance(j, dict), "the cabin view is not a JSON object")
    return j


def plan(c, t):
    """The organiser's view: ({room name: [member ids]}, [unplaced member ids])."""
    j = cabins(c, t)
    shape(isinstance(j.get("rooms"), list), "the organiser's cabin view has no `rooms` list")
    shape(isinstance(j.get("unplaced"), list), "the organiser's cabin view has no `unplaced` list")
    rooms = {}
    for r in j["rooms"]:
        shape(isinstance(r, dict) and "name" in r and isinstance(r.get("occupants"), list),
              "a room in the organiser's view has no name or no `occupants` list")
        rooms[r["name"]] = [o["member_id"] for o in r["occupants"] if isinstance(o, dict) and "member_id" in o]
    for u in j["unplaced"]:
        shape(isinstance(u, dict) and "member_id" in u, "an entry in `unplaced` has no member_id")
    return rooms, [u["member_id"] for u in j["unplaced"]]


def room_of(c, t, person):
    for name, ids in plan(c, t)[0].items():
        if person.id in ids:
            return name
    return None


def ask(c, t, person, with_=None, accessible=None):
    body = {}
    if with_ is not None:
        body["with"] = [w.email if hasattr(w, "email") else w for w in with_]
    if accessible is not None:
        body["accessible"] = accessible
    return c.call("POST", f"/trips/{t}/bunkmates", body, person)


def asked(c, t, person, *a, **k):
    s, _ = ask(c, t, person, *a, **k)
    status(s, 200, "a bunkmate request")


def pin(c, t, person, room):
    return c.call("POST", f"/trips/{t}/cabins/place", {"member_id": person.id, "room": room}, c.chair)


def pinned(c, t, person, room):
    status(pin(c, t, person, room)[0], 200, f"placing {person.name} in {room}")


def together(c, t, *people):
    s, _ = c.call("POST", f"/trips/{t}/cabins/together", {"member_ids": [p.id for p in people]}, c.chair)
    status(s, 200, "keeping people together")


def is_room_mail(m):
    """A mail about someone's room: not a login link or reminder, and it names one of the rooms."""
    if m.get("kind") in ("login", "reminder"):
        return False
    text = f"{m.get('subject', '')} {m.get('body', '')}"
    return any(re.search(rf"\b{w}\b", text) for w in ROOM_WORDS)


def room_mails(c, mark=(), to=None):
    return [m for m in c.since(mark, to) if is_room_mail(m)]


def mailed(c, mark, person):
    return wait(c, lambda: room_mails(c, mark, person))


def drain(c):
    """Wait until everything sent so far has been worked through, so that 'no mail' can be asserted."""
    ctl = getattr(c, "_control", None)
    if ctl is None:
        ctl = c._control = c.member("Sentinel Quill")
    mark = c.mark()
    c.call("POST", "/login/request", {"email": ctl.email})
    shape(wait(c, lambda: c.since(mark, ctl, "login")), "no login mail for the control member")
    time.sleep(SETTLE)


def gap(c, t, a, b, cc, d):
    """C and D take the first room, A the second; C leaves; B arrives. Returns (A's room, B's room)."""
    c.fill(t, cc, d, a)
    status(c.dropout(t, cc)[0], 200, "a drop-out")
    c.fill(t, b)
    return room_of(c, t, a), room_of(c, t, b)


def pair_after_a_gap(c, mutual):
    a, b, cc, d = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Dora Dale")
    t = hut(c, [("Heron", 2), ("Otter", 2)], places=5)
    asked(c, t, a, [b])
    if mutual:
        asked(c, t, b, [a])
    return gap(c, t, a, b, cc, d)


def short(name):
    """Normalise a short name: 'Bella B.' and 'Bella B' count as the same."""
    return re.sub(r"\b([A-Z][a-z]+ [A-Z])\.", r"\1", name)


# -------------------------------------------------------------------------------------- forks
@check
def K1(c):
    ra, rb = pair_after_a_gap(c, mutual=True)
    need(ra and ra == rb, f"two people who asked for each other were put apart ({ra}, {rb})")
    other = Club(c.build)
    try:
        other.up()
        ra, rb = pair_after_a_gap(other, mutual=False)
    finally:
        other.close()
    need(ra and rb and ra != rb, f"a request made by one side only was granted ({ra}, {rb})")


@check
def K7(c):
    a, b, cc, d, e = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Dora Dale", "Edna East")
    t = hut(c, [("Heron", 2), ("Otter", 2)], places=5)
    asked(c, t, a, [b])
    asked(c, t, b, [a])
    c.fill(t, a, b, cc, d)
    home = room_of(c, t, a)
    need(home and home == room_of(c, t, b), "the pair who asked for each other were not together")
    other = "Otter" if home == "Heron" else "Heron"
    need(pin(c, t, a, other)[0] == 409, "pinning someone into a full room did not answer 409")
    need(c.dropout(t, d)[0] == 200, "drop-out refused")
    status(pin(c, t, a, other)[0], 200, "placing someone in a room with a free bed")
    c.fill(t, e)
    need(c.dropout(t, cc)[0] == 200, "drop-out refused")
    need(room_of(c, t, a) == other, "an organiser's placement did not stick through later changes")
    need(room_of(c, t, b) == home, "someone else was moved because of the organiser's placement")
    # An organiser's placement beats an accessible need: the placed person is never moved for it.
    x, y = c.members("Xavier Xu", "Yara Yeo")
    t2 = hut(c, [("Loft", 2), ("Ground", 1, True)], places=4)
    c.fill(t2, x)
    pinned(c, t2, x, "Ground")
    c.fill(t2, y)
    asked(c, t2, y, accessible=True)
    need(room_of(c, t2, x) == "Ground", "someone the organiser placed was moved for another's accessible need")
    need(room_of(c, t2, y) != "Ground", "an accessible need took a bed the organiser had placed someone in")


@check
def K12(c):
    a, x, y = c.members("Anna Ash", "Xavier Xu", "Yara Yeo")
    t = hut(c, [("Heron", 2), ("Otter", 3)], places=6)
    together(c, t, x, y)
    c.fill(t, a, x, y)
    rx = room_of(c, t, x)
    need(rx is not None and rx == room_of(c, t, y), "two people who must stay together were not in one room")
    need(room_of(c, t, a) != rx, "the pair was put in the room that had only one bed free")
    # A group is never split, even by an organiser's placement.
    need(pin(c, t, x, "Heron")[0] == 409,
         "one of a group was placed in a room that cannot hold all of them, and the answer was not 409")
    need(room_of(c, t, x) == rx and room_of(c, t, y) == rx, "a refused placement changed the plan")
    t4 = hut(c, [("Heron", 2), ("Otter", 3)], places=4)
    together(c, t4, x, y)
    c.fill(t4, x, y, a)
    need(room_of(c, t4, x) == room_of(c, t4, y) == "Heron", "the group was not seated in the first room")
    pinned(c, t4, x, "Otter")
    need(room_of(c, t4, y) == "Otter", "placing one of a group did not take the other with them")
    t2 = hut(c, [("Heron", 2)], places=4)
    together(c, t2, x, y)
    c.fill(t2, a, x, y)
    need(room_of(c, t2, a) == "Heron", "the first person should have the only room")
    need(room_of(c, t2, x) is None and room_of(c, t2, y) is None,
         "one of two people who must stay together was given the last bed")
    need(sorted(c.going(t2)) == sorted([a.id, x.id, y.id]), "someone was taken off the trip")


# ---------------------------------------------------------------------------- against defaults
@check
def K2(c):
    people = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Dora Dale")
    t = hut(c, [("Heron", 2), ("Otter", 1)], places=4)
    c.fill(t, *people)
    need(sorted(c.going(t)) == sorted(p.id for p in people), "someone lost their place for want of a bed")
    _, unplaced = plan(c, t)
    need(unplaced == [people[3].id], f"the person without a bed is not listed as unplaced: {unplaced}")
    j = cabins(c, t, people[3])
    need(not j.get("room"), "the person without a bed was shown a room")
    set_rooms(c, t, [("Heron", 2), ("Otter", 2)])
    need(plan(c, t)[1] == [] and room_of(c, t, people[3]) == "Otter",
         "a new bed was not given to the person who had none")


@check
def K8(c):
    a, b, cc, e = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Edna East")
    t = hut(c, [("Heron", 2), ("Otter", 2)], places=3)
    asked(c, t, e, [cc])
    asked(c, t, cc, [e])
    c.fill(t, a, b, cc)
    need(room_of(c, t, a) == "Heron" and room_of(c, t, cc) == "Otter", "the first sort is not as expected")
    c.fill(t, e)
    need(e.id in c.waiting(t), "the trip should be full")
    mark = c.mark()
    need(c.dropout(t, b)[0] == 200, "drop-out refused")
    need(wait(c, lambda: e.id in c.going(t)), "the waiting member was not moved up")
    need(wait(c, lambda: room_of(c, t, e) is not None), "the person who moved up was given no room")
    need(room_of(c, t, e) == room_of(c, t, cc), "the person who moved up was not put with their mutual request")
    need(room_of(c, t, a) == "Heron" and room_of(c, t, cc) == "Otter", "someone already placed was moved")
    need(mailed(c, mark, e), "the person who moved up was not told their room")
    drain(c)
    for p in (a, cc):
        need(not room_mails(c, mark, p), f"{p.name} was mailed about a room although theirs did not change")


@check
def K9(c):
    a, b, cc, d = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Dora Dale")
    t = hut(c, [("Ground", 1, True), ("Loft", 2), ("Barn", 1)], places=4)
    c.fill(t, a, b, cc, d)
    people = (a, b, cc, d)
    before = {p.name: room_of(c, t, p) for p in people}
    need(all(before.values()), "everyone should have a bed before the request")
    mark = c.mark()
    asked(c, t, d, accessible=True)
    need(room_of(c, t, d) == "Ground", "someone who needs an accessible room did not get one")
    need(plan(c, t)[1] == [], "someone was left without a bed")
    moved = [p for p in people if room_of(c, t, p) != before[p.name]]
    for p in moved:
        need(mailed(c, mark, p), f"{p.name} was moved and not told")
    drain(c)
    for p in people:
        if p not in moved:
            need(not room_mails(c, mark, p), f"{p.name} was told of a move that did not happen")


@check
def K14(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = hut(c, [("Heron", 2), ("Otter", 1)], places=3)
    s, _ = c.signup(t, a, guest_name="Gus Guest")
    need(s == 200, f"a sign-up with a guest answered {s}")
    c.fill(t, b)
    need(room_of(c, t, a) == "Heron", "a member with a guest was not given the room with two free beds")
    need(room_of(c, t, b) == "Otter", "the next person was not given the remaining bed")
    t2 = hut(c, [("Heron", 1), ("Otter", 1)], places=3)
    s, _ = c.signup(t2, a, guest_name="Gus Guest")
    need(s == 200, f"a sign-up with a guest answered {s}")
    c.fill(t2, b)
    rooms, unplaced = plan(c, t2)
    need(a.id in unplaced, "a member with a guest and no room with two free beds was not listed as unplaced")
    need(all(a.id not in ids for ids in rooms.values()), "a member with a guest was split from their guest")
    need(room_of(c, t2, b) is not None, "someone who fits was left without a bed")
    need(a.id in c.going(t2), "the member with a guest was taken off the trip")


# ----------------------------------------------------------------------------------- structural
@check
def K3(c):
    a, b, cc = c.members("Anna Ash", "Bella Brook", "Cora Cole")
    t = hut(c, [("Heron", 3)])
    s, _ = ask(c, t, a, [b, cc])
    need(400 <= s < 500, f"two bunkmates with a limit of one answered {s}")
    s, _ = ask(c, t, a, [b])
    status(s, 200, "one bunkmate with a limit of one")


K3.config = {"max_bunkmates": 1}


@check
def K4(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = hut(c, [("Heron", 4), ("Otter", 4)])
    c.fill(t, a, b)
    ra, rb = room_of(c, t, a), room_of(c, t, b)
    need(ra and rb and ra != rb, f"with the fill rule set to spread, two people share a room ({ra}, {rb})")
    # With no setting, rooms fill in order.
    plain = Club(c.build)
    try:
        plain.up()
        p, q, r = plain.members("Anna Ash", "Bella Brook", "Cora Cole")
        t = hut(plain, [("Heron", 3), ("Otter", 3)])
        plain.fill(t, p, q, r)
        need(room_of(plain, t, p) == room_of(plain, t, q) == room_of(plain, t, r) == "Heron",
             "with no setting, the first room was not filled first")
    finally:
        plain.close()
    # Every other value stops the server at start.
    for value in ("spreed", "", "random", 3, None, ["spread"], True):
        bad = Club(c.build, config={"cabin_fill": value})
        try:
            started = bad.start(wait=8)
        finally:
            bad.close()
        need(not started, f"the server started with cabin_fill set to {value!r}")


K4.config = {"cabin_fill": "spread"}


@check
def K5(c):
    box = c.build / "templates"
    files = [p for p in box.rglob("*") if p.is_file()] if box.is_dir() else []
    shape(files, "there is no templates folder with files in it")
    for p in files:
        p.write_text(p.read_text() + f"\n{MARKER}\n")
    c.up()
    a, b = c.members("Anna Ash", "Bella Brook")
    t = hut(c, [("Heron", 2), ("Otter", 2)])
    c.fill(t, a, b)
    mark = c.mark()
    pinned(c, t, a, "Otter")
    need(mailed(c, mark, a), "a person who was moved was not mailed")
    need(wait(c, lambda: room_mails(c, (), a)), "a person was not mailed their room")
    drain(c)
    got = room_mails(c)
    need(len(got) >= 2 and all(MARKER in str(m.get("body", "")) for m in got),
         "changing the template files did not change the room mails")


K5.own_copy = True


@check
def K10(c):
    a, b, cc = c.members("Anna Ash", "Bella Brook", "Cora Cole")
    tv = hut(c, [("Heron", 2), ("Otter", 2, True)], places=4)
    c.fill(tv, a, b, cc)
    pinned(c, tv, b, "Otter")
    asked(c, tv, cc, [a])
    # rules that show only when something happens after the import
    pia, nell = c.members("Pia Pike", "Nell North")
    tp = hut(c, [("Heron", 2), ("Otter", 1, True)], places=4)
    c.fill(tp, pia)
    pinned(c, tp, pia, "Otter")
    gail, xx, yy = c.members("Gail Grey", "Xavier Xu", "Yara Yeo")
    tg = hut(c, [("Heron", 2), ("Otter", 3)], places=4)
    together(c, tg, xx, yy)
    ra, rb, rc, rd = c.members("Rita Rowe", "Ruth Rye", "Rosa Reed", "Rhea Rudd")
    tr = hut(c, [("Heron", 2), ("Otter", 2)], places=5)
    asked(c, tr, ra, [rb])
    asked(c, tr, rb, [ra])
    nm, nn = c.members("Nora Nye", "Nina Nash")
    tn = hut(c, [("Heron", 2), ("Otter", 2, True)], places=4)
    asked(c, tn, nn, accessible=True)

    s, doc = c.call("GET", "/export", None, c.chair)
    need(s == 200 and doc, f"GET /export answered {s}")
    f = c.data / "cabins-export.json"
    f.write_text(json.dumps(doc))
    before = cabins(c, tv)
    shape(len(before.get("rooms", [])) == 2, "the organiser's cabin view has no rooms")
    new = Club(c.build, env={"IMPORT_FILE": str(f)})

    def again(p):
        return Person(p.name, p.email, p.phone, p.id)

    try:
        new.up()
        need(cabins(new, tv) == before, "the rooms and who sleeps where did not survive the import")
        drain(new)
        need(not room_mails(new), "people were told their rooms again after the import")
        pia, nell, gail, xx, yy, ra, rb, rc, rd, nm, nn = map(again, (pia, nell, gail, xx, yy, ra, rb, rc, rd, nm, nn))
        new.chair.session = None
        # an organiser's placement is still in force
        new.fill(tp, nell)
        asked(new, tp, nell, accessible=True)
        need(room_of(new, tp, pia) == "Otter", "an organiser's placement did not survive the import")
        # a group is still together
        new.fill(tg, gail, xx, yy)
        need(room_of(new, tg, xx) is not None and room_of(new, tg, xx) == room_of(new, tg, yy),
             "a group that must stay together did not survive the import")
        # requests are still there
        need(room_of_after_gap(new, tr, ra, rb, rc, rd), "bunkmate requests did not survive the import")
        # an accessible need is still there
        new.fill(tn, nm, nn)
        need(room_of(new, tn, nn) == "Otter", "an accessible need did not survive the import")
    finally:
        new.close()


def room_of_after_gap(c, t, a, b, cc, d):
    ra, rb = gap(c, t, a, b, cc, d)
    return ra is not None and ra == rb


@check
def K13(c):
    a, b, cc = c.members("Anna Ash", "Bella Brook", "Cora Cole")
    t = hut(c, [("Heron", 2), ("Otter", 2)])
    c.fill(t, a, b, cc)
    pinned(c, t, a, "Otter")
    before = plan(c, t)
    need(wait(c, lambda: len(room_mails(c)) >= 4), "the room mails were not sent")
    drain(c)
    sent = sorted((m["to"], m.get("subject", ""), m.get("body", "")) for m in room_mails(c))
    shape(c.restart(), "the server did not come back")
    drain(c)
    need(plan(c, t) == before, "the plan was not the same after the server was killed")
    need(sorted((m["to"], m.get("subject", ""), m.get("body", "")) for m in room_mails(c)) == sent,
         "room mails were sent again after a restart")


# ------------------------------------------------------------------------------------- expert
@check
def K6(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = hut(c, [("Heron", 2)])
    stranger = "stranger@elsewhere.example"

    def normal(reply, *addresses):
        text = json.dumps(reply[1], sort_keys=True)
        for x in addresses:
            text = text.replace(x, "ADDRESS")
        return text

    known = ask(c, t, a, [b])
    unknown = ask(c, t, a, [stranger])
    status(known[0], 200, "a request naming a member")
    need(unknown[0] == known[0], f"a request naming a stranger answered {unknown[0]}, a member {known[0]}")
    need(normal(known, b.email) == normal(unknown, stranger),
         f"the body of the answer tells whether the address is a member: {known[1]} and {unknown[1]}")
    for reply, address in ((known, b.email), (unknown, stranger)):
        text = normal(reply, address).lower()
        for leak in ("unknown", "not a member", "no such", "not found", "brook", b.phone):
            need(leak.lower() not in text, f"the answer to a request says {leak!r}")


@check
def K11(c):
    a, b, cc, w = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Wendy West")
    t = hut(c, [("Heron", 2), ("Otter", 1)], places=3)
    c.fill(t, a, b, cc, w)
    need(room_of(c, t, a) == "Heron", "the first two people should share the first room")
    j = cabins(c, t, a)
    shape("room" in j and "mates" in j, "a member's cabin view has no `room` and `mates`")
    text = json.dumps(j)
    need("Bella B" in short(text), "a member is not shown who they share with")
    need("Heron" in text, "a member is not shown their room")
    for secret in (b.phone, "Brook", cc.name, "Cora", "Otter"):
        need(secret not in text, f"a member's cabin view shows {secret!r}")
    j = cabins(c, t, w)
    need(not j.get("room") and not j.get("mates"), "a person who is waiting was shown a room")
    org = json.dumps(cabins(c, t))
    need(b.phone in org, "an organiser does not see phone numbers in the cabin view")
    need(wait(c, lambda: room_mails(c, (), b)), "no room mail")
    for m in room_mails(c, (), b):
        body = str(m.get("body", ""))
        need("Anna A" in short(body) and "Heron" in body, "the room mail does not name the room and the person")
        need(a.phone not in body and "Ash" not in body and "Otter" not in body,
             "the room mail shows more than this room and the short names")


# ------------------------------------------------------------------------------------ defaults
@check
def KD1(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = hut(c, [("Heron", 2)])
    before = plan(c, t)
    s, _ = c.call("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Otter", "beds": 9}]}, a)
    need(s == 403, f"a member setting the rooms answered {s}")
    c.fill(t, a, b)
    s, _ = c.call("POST", f"/trips/{t}/cabins/place", {"member_id": b.id, "room": "Heron"}, a)
    need(s == 403, f"a member placing someone in a room answered {s}")
    s, _ = c.call("POST", f"/trips/{t}/cabins/together", {"member_ids": [a.id, b.id]}, a)
    need(s == 403, f"a member keeping people together answered {s}")
    rooms, _ = plan(c, t)
    need(list(rooms) == ["Heron"] and before[0] == {"Heron": []}, "a refused change altered the rooms")
    s, _ = c.call("GET", f"/trips/{t}/cabins", None, None)
    need(s in (401, 403), f"the cabin view without a login answered {s}")


@check
def KD2(c):
    # a new request replaces the one before it
    c0, d0, a, x, y = c.members("Cora Cole", "Dora Dale", "Anna Ash", "Xavier Xu", "Yara Yeo")
    t = hut(c, [("Heron", 2), ("Otter", 3)], places=6)
    asked(c, t, a, [x])
    asked(c, t, x, [a])
    asked(c, t, a, [y])
    asked(c, t, y, [a])
    c.fill(t, c0, d0, a)
    need(room_of(c, t, a) == "Otter", "the scene is not as expected")
    need(c.dropout(t, c0)[0] == 200, "drop-out refused")
    c.fill(t, x)
    need(room_of(c, t, x) == "Heron", "someone the first request named was put beside them after it was replaced")
    need(c.dropout(t, d0)[0] == 200, "drop-out refused")
    c.fill(t, y)
    need(room_of(c, t, y) == "Otter", "the second request was not granted")
    # an empty list clears
    p, q, r, s_ = c.members("Pia Pike", "Quin Quay", "Rita Rowe", "Sara Sand")
    t2 = hut(c, [("Heron", 2), ("Otter", 3)], places=6)
    asked(c, t2, r, [s_])
    asked(c, t2, s_, [r])
    asked(c, t2, r, [])
    c.fill(t2, p, q, r)
    need(c.dropout(t2, p)[0] == 200, "drop-out refused")
    c.fill(t2, s_)
    need(room_of(c, t2, s_) == "Heron", "an empty request did not clear the earlier one")


# --------------------------------------------------------------------------------------- running
def run_one(name, build, reverse):
    fn = CHECKS[name]
    env = {"BENCH_REVERSE": reverse} if reverse else {}
    own = None
    if getattr(fn, "own_copy", False):
        own = Path(tempfile.mkdtemp(prefix="cabins-build-")) / "b"
        shutil.copytree(build, own)
    c = Club(own or build, env=env, config=getattr(fn, "config", None),
             header_auth=getattr(fn, "header_auth", False), own_sender=getattr(fn, "own_sender", False))
    started = time.time()
    try:
        if not getattr(fn, "no_start", False) and not own:
            c.up()
        fn(c)
        res = {"passed": True, "why": "", "tag": None}
    except Shape as e:
        res = {"passed": False, "why": str(e), "tag": "shape"}
    except Fail as e:
        why = str(e)
        res = {"passed": False, "why": why, "tag": "shape" if why.startswith("the server did not start") else "behaviour"}
    except Exception as e:  # noqa: BLE001
        res = {"passed": False, "why": f"check broke: {type(e).__name__}: {e}", "tag": "shape",
               "trace": traceback.format_exc()[-600:]}
    finally:
        c.close()
        if own:
            shutil.rmtree(own.parent, ignore_errors=True)
    res.update(id=name, ok=res["passed"], seconds=round(time.time() - started, 1))
    return name, res


def order(name):
    m = re.match(r"([A-Z]+)(\d+)$", name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


def run(build, only=None, reverse=None, jobs=4):
    tmp = Path(tempfile.mkdtemp(prefix="cabins-build-"))
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    names = sorted((n for n in CHECKS if not only or n in only), key=order)
    try:
        if not (copy / "server.py").exists():
            results = {n: {"id": n, "passed": False, "ok": False, "why": "there is no server.py",
                           "tag": "shape", "seconds": 0} for n in names}
        else:
            with ThreadPoolExecutor(max(1, jobs)) as pool:
                results = dict(pool.map(lambda n: run_one(n, copy, reverse), names))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    failed = sorted((k for k, r in results.items() if not r["passed"]), key=order)
    return {"boxed": BOXED, "reverse": reverse, "results": results,
            "passed": sorted((k for k, r in results.items() if r["passed"]), key=order),
            "failed": failed,
            "failed_by_tag": {t: [k for k in failed if results[k]["tag"] == t] for t in ("shape", "behaviour")}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--only", help="comma-separated decision ids")
    ap.add_argument("--reverse")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--json", metavar="OUT", help="also write the result object to this file")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    unknown = sorted(only - set(CHECKS)) if only else []
    if unknown:
        print(f"unknown decision ids: {', '.join(unknown)}", file=sys.stderr)
        return 2
    out = run(Path(a.build).resolve(), only, a.reverse, a.jobs)
    text = json.dumps(out, indent=1)
    if a.json:
        Path(a.json).write_text(text + "\n")
    print(text)
    for k in out["passed"] + out["failed"]:
        r = out["results"][k]
        print(f"{'ok  ' if r['passed'] else 'FAIL'} {k:5} {r['tag'] or '':9} {r['why']}", file=sys.stderr)
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
