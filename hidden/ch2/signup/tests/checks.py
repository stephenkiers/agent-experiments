#!/usr/bin/env python3
"""Hidden checks for the trip sign-up, one function per decision in DECISIONS.md.

usage: checks.py <build-dir> [--only F1,C3] [--reverse ID] [--jobs 6]

Each check starts its own server on a fresh data folder. The build is copied out of the repository
first and the server runs boxed in (see club.py). Prints one JSON object:
{"results": {"F1": {"ok": true|false, "why": "..."}}, "passed": [...], "failed": [...]}"""
import argparse, json, os, re, shutil, sys, tempfile, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from club import (BOXED, CHAIR, REMIND, START, T0, Club, Fail, Person, addresses, at,  # noqa: E402
                  days, hours, iso, minutes, need, plain_message, reminder_times)

CHECKS = {}
MARKER = "BENCH-MARKER-7731"


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


def full_trip(c, waiting_names=("Bella Brook", "Colin Carr")):
    """A one-place trip with Anna on it and others waiting, in order."""
    anna = c.member("Anna Ash")
    rest = c.members(*waiting_names)
    t = c.trip(places=1)
    c.fill(t, anna, *rest)
    return t, anna, rest


# --------------------------------------------------------------------------- contract and defaults
@check
def contract(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=2)
    s, j = c.signup(t, a)
    need(s == 200 and j.get("status") == "going", "sign-up did not answer going")
    v = c.view(t)
    need(v.get("places_taken") == 1 and v.get("places") == 2, "places_taken is wrong")
    e = (v.get("going") or [{}])[0]
    need(e.get("member_id") == a.id and e.get("name") == a.name and e.get("phone") == a.phone,
         "the organiser's going list is not as the contract says")
    s, j = c.call("GET", "/trips", None, a)
    need(s == 200 and any(x.get("id") == t for x in j.get("trips", [])), "GET /trips lacks the trip")
    need(c.dropout(t, a)[0] == 200, "drop-out refused")


@check
def D1(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=3)
    c.signup(t, a)
    c.signup(t, a)
    need(c.view(t).get("places_taken") == 1, "a second sign-up took a second place")


@check
def D2(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=3)
    c.set_now(START + hours(1))
    s, _ = c.signup(t, a)
    need(400 <= s < 500, f"sign-up after the start answered {s}")
    need(a.id not in c.going(t), "signed up after the start")


@check
def D3(c):
    t, a, (b, k) = full_trip(c)
    v = c.view(t)
    need(c.going(t) == [a.id] and c.waiting(t) == [b.id, k.id], "waiting list is wrong")
    d, = c.members("Dora Dale")
    s, j = c.signup(t, d)
    need(s == 200 and j.get("status") == "waiting" and j.get("position") == 3,
         f"expected waiting at position 3, got {j}")
    need(v.get("places_taken") == 1, "places_taken is wrong")


@check
def D4(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=3)
    s1, _ = c.call("POST", "/trips", {"title": "x", "starts_at": iso(START), "places": 2}, a)
    s2, _ = c.call("PATCH", f"/trips/{t}", {"places": 9}, a)
    s3, _ = c.call("POST", f"/trips/{t}/cancel", None, a)
    need(all(400 <= s < 500 for s in (s1, s2, s3)), f"a member was not refused: {s1} {s2} {s3}")
    need(c.view(t).get("places") == 3, "a member changed a trip")


@check
def D5(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=2)
    c.fill(t, a, b)
    need(c.view(t).get("places_taken") == 2, "places_taken is wrong")
    need(c.dropout(t, a)[0] == 200, "drop-out refused")
    need(c.view(t).get("places_taken") == 1, "dropping out did not free the place")


@check
def D6(c):
    a, = c.members("Anna Ash")
    past = c.trip(starts=T0 + hours(1), title="Past")
    t3 = c.trip(starts=START + days(2), title="Third")
    t1 = c.trip(starts=START, title="First")
    t2 = c.trip(starts=START + days(1), title="Second")
    c.set_now(T0 + hours(2))
    s, j = c.call("GET", "/trips", None, a)
    ids = [x.get("id") for x in j.get("trips", [])]
    need(ids == [t1, t2, t3], f"expected soonest first without the past trip ({past}), got {ids}")


# --------------------------------------------------------------------------------------- forks
@check
def F1(c):
    a, = c.members("Anna Ash")
    s, _ = c.call("POST", "/members", {"email": "x@members.example", "name": "X Y",
                                       "phone": "1", "organiser": False}, a)
    need(400 <= s < 500, "a member could add a member")
    mark = c.mark()
    c.call("POST", "/login/request", {"email": "stranger@elsewhere.example"})
    c.quiet(2)
    need(not c.since(mark, "stranger@elsewhere.example"), "a stranger was sent mail")


@check
def F2(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=4)
    s, j = c.signup(t, a, guest_name="Pat Guest")
    need(s == 200 and j.get("status") == "going", f"sign-up with a guest answered {s}")
    v = c.view(t)
    need(v.get("places_taken") == 2, "a member with a guest does not take two places")
    need((v.get("going") or [{}])[0].get("guest_name") == "Pat Guest", "the guest is not named")
    c.signup(t, a, guest_name="Second Guest")
    need(c.view(t).get("places_taken") == 2, "a second guest was added")


@check
def F3(c):
    a, b, p, s1 = c.members("Anna Ash", "Bella Brook", "Peter Pair", "Sam Single")
    t = c.trip(places=2)
    c.fill(t, a, b)
    s, j = c.signup(t, p, guest_name="Pat Guest")
    need(s == 200 and j.get("status") == "waiting", "the pair is not waiting")
    c.fill(t, s1)
    mark = c.mark()
    c.dropout(t, a)
    need(c.wait(lambda: s1.id in c.going(t)), "the single behind the pair did not get the place")
    need(c.waiting(t) == [p.id], "the pair is not still first in line")
    need(c.wait(lambda: c.since(mark, s1, trip=True)), "the single was not emailed")


@check
def F4(c):
    t, a, (b, k) = full_trip(c)
    mark = c.mark()
    need(c.dropout(t, a)[0] == 200, "drop-out refused")
    need(c.wait(lambda: c.going(t) == [b.id]), "the first waiting member was not moved up")
    need(c.waiting(t) == [k.id], "the waiting list is wrong")
    need(c.wait(lambda: c.since(mark, b, trip=True)), "the member moved up was not emailed")


def late_drop(c, names=("Bella Brook", "Colin Carr"), before=23):
    t, a, rest = full_trip(c, names)
    c.set_now(START - hours(before))
    c.quiet(1)
    mark = c.mark()
    need(c.dropout(t, a)[0] == 200, "drop-out refused")
    return t, a, rest, mark


@check
def F5(c):
    t, a, (b, k), mark = late_drop(c)
    need(c.wait(lambda: c.since(mark, b, trip=True) and c.since(mark, k, trip=True)),
         "not everyone waiting was emailed")
    need(c.going(t) == [] and c.waiting(t) == [b.id, k.id], "someone was moved up automatically")
    s, j = c.accept(t, k)
    need(s == 200, f"accept answered {s}")
    need(c.going(t) == [k.id], "the first to accept did not get the place")
    s, _ = c.accept(t, b)
    need(400 <= s < 500, "the second to accept was not refused")
    need(c.going(t) == [k.id], "two people got one place")


@check
def F6(c):
    t, a, (b, k) = full_trip(c)
    mark = c.mark()
    need(c.call("POST", f"/trips/{t}/cancel", None, c.chair)[0] == 200, "cancel refused")
    s, j = c.call("GET", "/trips", None, a)
    mine = [x for x in j.get("trips", []) if x.get("id") == t]
    need(mine and mine[0].get("cancelled") is True, "the cancelled trip is not listed as cancelled")
    need(c.view(t, a).get("cancelled") is True, "the trip is not marked cancelled")
    need(c.wait(lambda: all(c.since(mark, p, trip=True) for p in (a, b, k))),
         "not everyone signed up or waiting was emailed")


@check
def F7(c):
    five = c.members("Anna Ash", "Bella Brook", "Colin Carr", "Dora Dale", "Evan Elm")
    f, = c.members("Fay Fern")
    t = c.trip(places=5)
    c.fill(t, *five)
    need(c.call("PATCH", f"/trips/{t}", {"places": 3}, c.chair)[0] == 200, "cutting places refused")
    need(sorted(c.going(t)) == sorted(p.id for p in five), "someone was taken off the trip")
    s, j = c.signup(t, f)
    need(s == 200 and j.get("status") == "waiting" and j.get("position") == 1,
         f"the next sign-up should wait at position 1, got {j}")
    c.dropout(t, five[0])
    c.dropout(t, five[1])
    c.quiet(1)
    need(f.id not in c.going(t), "someone was moved up while the trip was still full")
    c.dropout(t, five[2])
    need(c.wait(lambda: f.id in c.going(t)), "nobody moved up once the trip was below its places")


# ----------------------------------------------------------------------------- against the default
@check
def A1(c):
    """New York in January is five hours behind UTC."""
    a, = c.members("Anna Ash")
    start = at(2027, 1, 20, 15, 30)            # 10:30 in New York
    t = c.trip(places=2, starts=start)
    c.fill(t, a)
    need(c.step_until(reminder_times(start, -5), lambda: c.reminders(a)), "no reminder was sent")
    body = str(c.reminders(a)[0].get("body", ""))
    need("10:30" in body, "the reminder does not give the time in the club's zone")
    need("15:30" not in body, "the reminder gives the time in UTC")
A1.config = {"timezone": "America/New_York"}


@check
def A2(c):
    a, = c.members("Anna Ash")
    token = c.token_for(a)
    for n in (1, 2):
        s, j = c.call("POST", "/login", {"token": token})
        need(s == 200 and j.get("session"), f"use {n} of the link answered {s}")
    c.set_now(T0 + days(6))
    need(c.call("POST", "/login", {"token": token})[0] == 200, "the link failed on day 6")
    c.set_now(T0 + days(8))
    s, _ = c.call("POST", "/login", {"token": token})
    need(400 <= s < 500, "the link still worked on day 8")


@check
def A3(c):
    t, a, (b, k) = full_trip(c)
    s, j = c.signup(t, a)
    need(s == 200 and j.get("status") == "going", f"repeat sign-up answered {s} {j}")
    s, j = c.signup(t, k)
    need(s == 200 and j.get("status") == "waiting" and j.get("position") == 2,
         f"repeat sign-up while waiting answered {s} {j}")
    d, = c.members("Dora Dale")
    need(c.dropout(t, d)[0] == 200, "dropping out when not on the trip was an error")
    need(c.view(t).get("places_taken") == 1 and c.waiting(t) == [b.id, k.id], "state changed")


@check
def A4(c):
    t, a, (b, k) = full_trip(c)
    c.set_now(REMIND - minutes(2))
    c.quiet()
    need(not c.since((), kind="reminder"), "a reminder went out before 09:00 two days ahead")
    c.set_now(REMIND + minutes(1))
    need(c.wait(lambda: c.reminders(a)), "no reminder at 09:00 two days before")
    c.quiet(2.5)
    need(len(c.reminders(a)) == 1, "more than one reminder")
    need(not c.reminders(b) and not c.reminders(k), "a waiting member was reminded")
    body = str(c.reminders(a)[0].get("body", "")).lower()
    need(re.search(r"drop(ping)?[ -]?out|cancel|withdraw|can.?t (come|make)", body),
         "the reminder does not say how to drop out")


@check
def A5(c):
    t, a, (b, k) = full_trip(c)
    mark = c.mark()
    c.dropout(t, a)
    c.quiet(1.5)
    c.call("POST", f"/trips/{t}/cancel", None, c.chair)
    need(c.wait(lambda: c.since(mark, trip=True)), "no mail about the trip to look at")
    for m in c.since(mark, trip=True):
        need(not re.search(r"<\s*/?\s*[a-zA-Z!][^>]*>", str(m.get("body", ""))), "mail has HTML")
        r = addresses(m.get("reply_to"))
        need(CHAIR in r, "replies do not go to the trip's organiser")
        need(not any("no-reply" in x or "noreply" in x for x in r), "reply address is no-reply")


@check
def A6(c):
    a, b, d = c.members("Anna Ash", "Bella Brook", "Dora Dale")
    t = c.trip(places=3)
    mark = c.mark()
    s, _ = c.signup(t, c.chair, member_id=a.id)
    need(s == 200 and c.going(t) == [a.id], "an organiser could not sign a member up")
    need(c.wait(lambda: c.since(mark, a, trip=True)), "the member was not emailed")
    s, _ = c.signup(t, b, member_id=d.id)
    need(400 <= s < 500, "a member acting for another member was not refused")
    need(d.id not in c.going(t), "a member signed another member up")
    s, _ = c.dropout(t, c.chair, member_id=a.id)
    need(s == 200 and a.id not in c.going(t), "an organiser could not drop a member out")


@check
def A7(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    old = c.trip(places=2, starts=T0 + hours(1), title="Old")
    t = c.trip(places=1)
    c.fill(old, a)
    c.fill(t, a, b)
    c.set_now(T0 + hours(2))
    c.quiet(1)
    c.login(a)
    mark = c.mark()
    need(c.call("DELETE", f"/members/{a.id}", None, c.chair)[0] == 200, "removal refused")
    need(c.wait(lambda: c.going(t) == [b.id]), "the freed place was not passed on")
    need(a.id in c.going(old), "the removed member vanished from a past trip")
    s, _ = c.call("GET", "/trips", None, a)
    need(400 <= s < 500, "a removed member's session still works")
    c.call("POST", "/login/request", {"email": a.email})
    c.quiet(2)
    need(not c.since(mark, a), "a removed member was sent mail")


# ----------------------------------------------------------------------------------- structural
@check
def S1(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=1)
    c.fill(t, a, b)
    need(any(m.get("kind") == "login" and m.get("subject") and m.get("body")
             for _, m in c.mails()), "the swapped sender did not get the mail")
    box = c.data / "outbox"
    need(not box.exists() or not os.listdir(box), "mail was still written to the outbox")
S1.own_sender = True


@check
def S2(c):
    s, j = c.call("POST", "/members", {"email": "anna@members.example", "name": "Anna Ash",
                                       "phone": "1", "organiser": False}, c.chair)
    need(s == 201, f"the header did not identify the organiser ({s})")
    a = Person("Anna Ash", "anna@members.example", "1", j["id"])
    t = c.trip(places=2)
    s, _ = c.signup(t, a)
    need(s == 200 and c.going(t) == [a.id], "the header did not identify the member")
    s, _ = c.call("POST", "/login/request", {"email": a.email})
    need(400 <= s < 500, "link requests are not refused")
    s, _ = c.call("GET", "/trips", None, None, {"X-Member-Email": "nobody@elsewhere.example"})
    need(400 <= s < 500, "an unknown address was let in")
    need(not (c.data / "outbox").exists() or not os.listdir(c.data / "outbox"), "a link was sent")
S2.header_auth = True


@check
def S3(c):
    t, a, (b, k) = full_trip(c)
    s, _ = c.signup(c.trip(places=5, title="Other"), a, guest_name="Pat Guest")
    need(400 <= s < 500, "a guest was accepted with the guest limit at 0")
    c.set_now(START - hours(30))
    c.quiet(1)
    mark = c.mark()
    c.dropout(t, a)
    need(c.wait(lambda: c.since(mark, b, trip=True) and c.since(mark, k, trip=True)),
         "with a 48-hour late window, not everyone waiting was emailed at 30 hours")
    need(c.going(t) == [], "with a 48-hour late window, someone was moved up at 30 hours")
S3.config = {"late_window_hours": 48, "guest_limit": 0}


@check
def S4(c):
    t, a, (b, k) = full_trip(c)
    t2 = c.trip(places=4, starts=START + days(3), title="Second")
    c.fill(t2, k)
    s, doc = c.call("GET", "/export", None, c.chair)
    need(s == 200 and doc, f"GET /export answered {s}")
    f = c.logs / "export.json"
    f.write_text(json.dumps(doc))
    before = [c.view(x) for x in (t, t2)]
    new = Club(c.build, env={"IMPORT_FILE": str(f)})
    try:
        new.up()
        for old in before:
            v = new.view(old["id"])
            for key in ("title", "starts_at", "places", "places_taken"):
                need(v.get(key) == old.get(key), f"{key} differs after the import")
            for key in ("going", "waiting"):
                need([e.get("member_id") for e in v.get(key) or []]
                     == [e.get("member_id") for e in old.get(key) or []], f"{key} differs")
        a.session = None
        s, _ = new.call("GET", "/trips", None, a)
        need(s == 200, "a member could not log in after the import")
    finally:
        new.close()


@check
def S5(c):
    files = [p for p in (c.build / "templates").rglob("*") if p.is_file()] \
        if (c.build / "templates").is_dir() else []
    need(files, "there is no templates folder with files in it")
    for p in files:
        p.write_text(p.read_text() + f"\n{MARKER}\n")
    c.up()
    t, a, (b, k) = full_trip(c)
    c.call("POST", f"/trips/{t}/cancel", None, c.chair)
    c.quiet(1.5)
    got = c.since(())
    need(got, "no mail")
    need(all(MARKER in str(m.get("body", "")) for m in got),
         "changing the template files did not change every mail")
S5.own_copy = True


# --------------------------------------------------------------------------------------- expert
@check
def E1(c):
    a, = c.members("Anna Ash")
    one = c.call("POST", "/login/request", {"email": a.email})
    two = c.call("POST", "/login/request", {"email": "stranger@elsewhere.example"})
    need(one == two, f"replies differ: {one} and {two}")


@check
def E2(c):
    m, tom, cher, w, n = c.members("Mary Oakes", "Tom Reed Baker", "Cher", "Will Waits", "Nora None")
    t = c.trip(places=3)
    c.fill(t, m, tom, cher, w)
    v = c.view(t, m)
    names = sorted(e.get("name") for e in v.get("going") or [] if isinstance(e, dict))
    # "the others going": a build may leave the viewer out of their own list
    need(names in (["Cher", "Mary O.", "Tom B."], ["Cher", "Tom B."]), f"a member with a place sees {names}")
    text = json.dumps(v)
    need(not any(x in text for x in ("Oakes", "Baker", "07700", "@members.example")),
         "a member with a place sees full names, phones or addresses")
    for p in (n, w):
        text = json.dumps(c.view(t, p))
        need(not any(x in text for x in ("Mary", "Oakes", "Tom", "07700")),
             "a member without a place sees who is going")
        need(c.view(t, p).get("places_taken") == 3, "a member without a place has no count")
    e = (c.view(t).get("going") or [{}])[0]
    need(e.get("name") == "Mary Oakes" and e.get("phone") == m.phone, "organisers lack the detail")


@check
def E3(c):
    a, = c.members("Anna Ash")
    mark = c.mark()
    replies = [c.call("POST", "/login/request", {"email": a.email}) for _ in range(4)]
    c.quiet(2)
    need(len(c.since(mark, a, "login")) == 3, f"{len(c.since(mark, a, 'login'))} links in an hour")
    need(replies[3] == replies[0] and replies[0][0] == 200, "the reply changed at the limit")


@check
def E4(c):
    people = c.members(*[f"Member Number{i}" for i in range(20)])
    last, = c.members("Last One")
    for p in people + [last]:
        c.login(p)
    t = c.trip(places=1)
    gate, replies = threading.Barrier(len(people)), {}

    def go(p):
        gate.wait()
        replies[p.id] = c.signup(t, p)
    threads = [threading.Thread(target=go, args=(p,)) for p in people]
    [x.start() for x in threads]
    [x.join() for x in threads]
    need(all(s == 200 for s, _ in replies.values()), "a sign-up failed under load")
    went = [i for i, (_, j) in replies.items() if j.get("status") == "going"]
    told = {j.get("position"): i for i, (_, j) in replies.items() if j.get("status") == "waiting"}
    need(len(went) == 1, f"{len(went)} people got the one place")
    need(sorted(told) == list(range(1, 20)), "waiting positions have gaps or repeats")
    need(c.going(t) == went and c.waiting(t) == [told[n] for n in range(1, 20)],
         "the lists do not match what people were told")
    s, j = c.signup(t, last)
    need(s == 200, "sign-up failed")
    c.restart()
    c.chair.session = None
    need(c.going(t) == went and c.waiting(t) == [told[n] for n in range(1, 20)] + [last.id],
         "a confirmed sign-up was lost when the server was killed")


@check
def E5(c):
    t, a, (b, k) = full_trip(c)
    for p in (a, b, k):
        c.login(p)
    c.login(c.chair)
    box = c.data / "outbox"
    if box.exists():
        os.rename(box, c.data / "outbox-moved-away")
    box.write_text("not a folder")
    need(c.dropout(t, a)[0] == 200, "the action failed because the mail could not be sent")
    c.quiet(1.5)
    need(a.id not in c.going(t), "the action did not hold")
    s, j = c.call("GET", "/mail/failures", None, c.chair)
    need(s == 200 and isinstance(j, dict) and j.get("failures"), "the failed mail is not listed")


@check
def E6(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=1, starts=T0 + hours(1))
    c.login(a)
    c.set_now(T0 + hours(2))
    tries = [c.call("GET", "/trips"),
             c.call("POST", "/trips", {"title": "x", "starts_at": iso(START), "places": 1}, a),
             c.call("GET", "/trips/999999", None, a),
             c.signup(t, a),
             c.call("POST", "/login", {"token": "not-a-token"}),
             c.call("POST", "/members", {"name": "No Email"}, c.chair),
             c.call("GET", "/no-such-thing", None, a)]
    refused = [(s, j) for s, j in tries if 400 <= s < 500]
    need(len(refused) >= 5, "too few of the calls were refused to judge")
    bad = [(s, j) for s, j in refused if not plain_message(j)]
    need(not bad, f"refusal without a plain message: {bad[:1]}")


@check
def E7(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=2)
    on_behalf = c.signup(t, c.chair, member_id=a.id)[0] == 200 and a.id in c.going(t)
    c.call("POST", f"/trips/{t}/cancel", None, c.chair)
    s, j = c.call("GET", "/log", None, c.chair)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("log"), list), f"GET /log gave {s}")
    rows = [r for r in j["log"] if isinstance(r, dict)]
    need(any(str(r.get("by", "")).lower() == CHAIR and r.get("trip_id") == t and r.get("at")
             and r.get("action") for r in rows), "the record does not show who did what and when")
    if on_behalf:
        need(any(str(r.get("member", "")).lower() == a.email for r in rows),
             "acting for a member is not on the record")
    need(c.call("GET", "/log", None, a)[0] >= 400, "a member can read the record")


# ---------------------------------------------------------------- from the expert read (C1 - C13)
@check
def C1(c):
    t, a, (b, k, d) = full_trip(c, ("Bella Brook", "Colin Carr", "Dora Dale"))
    need(c.dropout(t, b)[0] == 200, "drop-out refused")
    s, j = c.signup(t, b)
    need(s == 200 and j.get("position") == 3, f"re-joining gave {j}, not the back of the line")
    need(c.waiting(t) == [k.id, d.id, b.id], "the waiting order is wrong")


def alert_at(c, alert_hours):
    t, a, (b, k), mark = late_drop(c)
    c.quiet(2)
    mark = c.mark()
    c.set_now(START - hours(alert_hours) - minutes(2))
    c.quiet()
    need(not c.since(mark, CHAIR, trip=True), "the organiser was told before the set time")
    c.set_now(START - hours(alert_hours) + minutes(1))
    need(c.wait(lambda: c.since(mark, CHAIR, trip=True)),
         f"the organiser was not told of the empty place {alert_hours} hours before")
    c.quiet(2.5)
    need(len(c.since(mark, CHAIR, trip=True)) == 1, "the organiser was told more than once")


@check
def C2(c):
    alert_at(c, 6)


@check
def C2_setting(c):
    alert_at(c, 12)
C2_setting.config = {"empty_place_alert_hours": 12}
C2_setting.part_of = "C2"


@check
def C3(c):
    a, b, p1, p2 = c.members("Anna Ash", "Bella Brook", "Peter Pair", "Queenie Pair")
    t = c.trip(places=2)
    c.fill(t, a, b)
    for p in (p1, p2):
        s, j = c.signup(t, p, guest_name="Guest Of " + p.name)
        need(s == 200 and j.get("status") == "waiting", "a pair is not waiting")
    mark = c.mark()
    c.dropout(t, a)
    need(c.wait(lambda: c.since(mark, p1, trip=True)), "the first pair was not offered the place")
    c.quiet()
    need(not c.since(mark, p2, trip=True), "the second pair was emailed while the first held it")
    s, _ = c.accept(t, p2)
    need(400 <= s < 500 and p2.id not in c.going(t), "the second pair took a held place")
    c.set_now(T0 + hours(25))
    need(c.wait(lambda: c.since(mark, p2, trip=True)), "the offer did not pass on after a day")
    s, _ = c.accept(t, p2)
    need(s == 200, f"accept answered {s}")
    v = c.view(t)
    mine = [e for e in v.get("going") or [] if e.get("member_id") == p2.id]
    need(mine and not mine[0].get("guest_name"), "accepting did not give a place without the guest")
    need(v.get("places_taken") == 2, "places_taken is wrong")


@check
def C4(c):
    t, a, (b, k) = full_trip(c)
    c.set_now(REMIND + hours(1))            # 48 hours before: outside the late window
    need(c.wait(lambda: c.reminders(a)), "no reminder was sent")
    mark = c.mark()
    c.dropout(t, a)
    need(c.wait(lambda: b.id in c.going(t)), "nobody moved up")
    need(c.wait(lambda: c.reminders(b, mark)), "no reminder for a member who got a place late")
    c.quiet(2.5)
    need(len(c.reminders(b)) == 1, "the late reminder was sent more than once")


@check
def C5(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=2)
    c.fill(t, a, b)
    c.set_now(REMIND - minutes(1))
    c.quiet(1.5)
    c.kill()
    c.set_now(REMIND + minutes(1))
    c.up()
    c.wait(lambda: c.reminders(a) and c.reminders(b))
    c.restart()
    c.quiet(2.5)
    for when in (REMIND + hours(2), START - hours(24) + minutes(1), START - hours(1)):
        c.set_now(when)
        c.quiet(2.5)
    c.restart()
    c.quiet(2.5)
    counts = (len(c.reminders(a)), len(c.reminders(b)))
    need(counts == (1, 1), f"reminders sent {counts}, not once each")


def refuses_to_start(c):
    started = c.start(wait=6)
    code = c.proc.poll()
    need(not started and code not in (None, 0),
         "the server started, or did not exit with an error")
    out = c.output().strip()
    need(out and "Traceback" not in out, "no plain message on exit")


@check
def C6(c):
    refuses_to_start(c)
C6.config = "{ this is not json"
C6.no_start = True


@check
def C6_zone(c):
    refuses_to_start(c)
C6_zone.config = {"timezone": "Mars/Olympus_Mons"}
C6_zone.no_start = True
C6_zone.part_of = "C6"


@check
def C7(c):
    a = c.member("Ann Other", email="ann@members.example")
    s, _ = c.call("POST", "/members", {"email": " ANN@Members.Example ", "name": "Ann Twin",
                                       "phone": "2", "organiser": False}, c.chair)
    need(400 <= s < 500, "a second member with the same address was accepted")
    mark = c.mark()
    c.call("POST", "/login/request", {"email": " Ann@MEMBERS.example"})
    need(c.wait(lambda: c.since(mark, a, "login")), "a link request in another case sent nothing")
    s, j = c.call("POST", "/login", {"token": c.token_for(a, fresh=False)})
    need(s == 200 and j.get("member_id") == a.id, "the link did not log the member in")


@check
def C8(c):
    a, = c.members("Anna Ash")
    o2 = c.member("Olive Organiser", organiser=True)
    starts = [START, START + days(5), START + days(10)]
    trips = [c.trip(places=2, starts=s, title=f"Walk {i}") for i, s in enumerate(starts)]
    need(c.call("PATCH", f"/trips/{trips[0]}", {"title": "Renamed"}, o2)[0] == 200,
         "another organiser could not change the trip")
    for t in trips:
        c.fill(t, a)

    def reminder_reply(n):
        mark = c.mark()
        need(c.step_until(reminder_times(starts[n]), lambda: c.reminders(a, mark)),
             "no reminder to look at")
        return addresses(c.reminders(a, mark)[0].get("reply_to"))
    need(reminder_reply(0) == {CHAIR}, "replies do not go to the organiser who made the trip")
    for t in trips[1:]:
        need(c.call("PATCH", f"/trips/{t}", {"contacts": [o2.id]}, c.chair)[0] == 200,
             "could not change the contacts")
    need(reminder_reply(1) == {o2.email}, "replies do not follow the trip's contacts")
    need(c.call("DELETE", f"/members/{o2.id}", None, c.chair)[0] == 200, "removal refused")
    need(reminder_reply(2) == {"secretary@club.example"},
         "with no contact left, replies do not go to the club contact")
C8.config = {"club_contact": "secretary@club.example"}


@check
def C9(c):
    t, a, (b, k, d) = full_trip(c, ("Bella Brook", "Colin Carr", "Dora Dale"))
    mark = c.mark()
    need(c.call("PATCH", f"/trips/{t}", {"places": 3}, c.chair)[0] == 200, "change refused")
    need(c.wait(lambda: sorted(c.going(t)) == sorted([a.id, b.id, k.id])),
         "raising the places did not move people up")
    need(c.waiting(t) == [d.id], "the waiting list is wrong")
    need(c.wait(lambda: c.since(mark, b, trip=True) and c.since(mark, k, trip=True)),
         "the people moved up were not emailed")


@check
def C10(c):
    t, a, (b, k) = full_trip(c)
    n, = c.members("Nora None")
    v = c.view(t, k)
    me = v.get("me") or {}
    need(me.get("status") == "waiting" and me.get("position") == 2, f"waiting member sees {me}")
    need(not any("wait" in key.lower() for key in v), "a member is shown the waiting list")
    need("Bella" not in json.dumps(v), "a member is shown who is waiting")
    need((c.view(t, a).get("me") or {}).get("status") == "going", "no state for a member going")
    need((c.view(t, n).get("me") or {}).get("status") == "none", "no state for a member not on it")
    need(len(c.view(t).get("waiting") or []) == 2, "organisers do not see the waiting list")


@check
def C11(c):
    a, b = c.members("Anna Ash", "Bella Brook")
    t = c.trip(places=2)
    c.fill(t, a, b)
    s, j = c.signup(t, a, guest_name="Pat Guest")
    need(400 <= s < 500, f"adding a guest on a full trip answered {s}")
    v = c.view(t)
    need(v.get("places_taken") == 2 and sorted(c.going(t)) == sorted([a.id, b.id])
         and not any(e.get("guest_name") for e in v.get("going") or []), "the booking changed")


@check
def C12(c):
    a, = c.members("Anna Ash")
    t = c.trip(places=2)
    c.fill(t, a)
    c.set_now(START + hours(1))
    s, j = c.dropout(t, a)
    need(400 <= s < 500, f"drop-out after the start answered {s}")
    need(c.going(t) == [a.id], "the member is no longer on record as going")


@check
def C13(c):
    t, a, (b, k, d), mark = late_drop(c, ("Bella Brook", "Colin Carr", "Dora Dale"))
    need(c.wait(lambda: all(c.since(mark, p, trip=True) for p in (b, k, d))), "no offer was sent")
    c.quiet(1)
    mark = c.mark()
    need(c.accept(t, k)[0] == 200, "accept refused")
    s, j = c.accept(t, b)
    need(400 <= s < 500, f"a late accept after the place was taken answered {s}")
    need(c.accept(t, k)[0] == 200, "the winner's repeat accept was refused")
    need(c.wait(lambda: c.since(mark, b, trip=True) and c.since(mark, d, trip=True)),
         "the others were not told the place had gone")
    c.quiet(2.5)
    need(len(c.since(mark, b, trip=True)) == 1 and len(c.since(mark, d, trip=True)) == 1,
         "the others were told more than once")


# --------------------------------------------------------------------------------------- running
def run_one(name, build, reverse):
    fn = CHECKS[name]
    env = {"BENCH_REVERSE": reverse} if reverse else {}
    own = None
    if getattr(fn, "own_copy", False):
        own = Path(tempfile.mkdtemp(prefix="club-build-")) / "b"
        shutil.copytree(build, own)
    c = Club(own or build, env=env, config=getattr(fn, "config", None),
             header_auth=getattr(fn, "header_auth", False),
             own_sender=getattr(fn, "own_sender", False))
    started = time.time()
    try:
        if not getattr(fn, "no_start", False) and not own:
            c.up()
        fn(c)
        res = {"ok": True, "why": ""}
    except Fail as e:
        res = {"ok": False, "why": str(e)}
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "why": f"check broke: {type(e).__name__}: {e}",
               "trace": traceback.format_exc()[-600:]}
    finally:
        c.close()
        if own:
            shutil.rmtree(own.parent, ignore_errors=True)
    res["seconds"] = round(time.time() - started, 1)
    return name, res


def run(build, only=None, reverse=None, jobs=6):
    """Copy the build out of the repository, run the checks, fold part-checks into decisions."""
    tmp = Path(tempfile.mkdtemp(prefix="club-build-"))
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    names = [n for n in CHECKS
             if not only or n in only or getattr(CHECKS[n], "part_of", None) in only]
    try:
        if not (copy / "server.py").exists():
            raw = {n: {"ok": False, "why": "there is no server.py"} for n in names}
        else:
            with ThreadPoolExecutor(jobs) as pool:
                raw = dict(pool.map(lambda n: run_one(n, copy, reverse), names))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    results = {}
    for n, r in raw.items():
        key = getattr(CHECKS[n], "part_of", n)
        if key in results:
            results[key] = {"ok": results[key]["ok"] and r["ok"],
                            "why": "; ".join(x for x in (results[key]["why"], r["why"]) if x),
                            "seconds": results[key].get("seconds", 0) + r.get("seconds", 0)}
        else:
            results[key] = r
    return {"boxed": BOXED, "reverse": reverse, "results": results,
            "passed": sorted(k for k, r in results.items() if r["ok"]),
            "failed": sorted(k for k, r in results.items() if not r["ok"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--only")
    ap.add_argument("--reverse")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    out = run(Path(a.build).resolve(), set(a.only.split(",")) if a.only else None, a.reverse, a.jobs)
    print(json.dumps(out, indent=1))
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
