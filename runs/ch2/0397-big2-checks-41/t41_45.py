"""Checks for tickets 41 to 45. The only long-range ticket here is 45 (T45r and T45s)."""
import json
import tempfile
from pathlib import Path

from lib import *  # noqa: F401,F403


# ----------------------------------------------------------------------------------- helpers
MAY = at(2027, 5, 20, 12)          # the clock for the checks about a last day of 2027-06-01
JUNE_TRIP = at(2027, 6, 10, 8)


def h41_short(name):
    """Ticket 06: the first word and the first letter of the last word with a dot."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0]}."


def h41_new(c, places=5, starts=START, title="Hut weekend", **extra):
    s, j = c.call("POST", "/trips", dict({"title": title, "starts_at": iso(starts), "places": places}, **extra),
                  c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j,
         f"POST /trips{' with ' + ', '.join(extra) if extra else ''} answered {s}, not 201 with an id")
    return j["id"]


def h41_patch(c, trip, **body):
    s, j = c.call("PATCH", f"/trips/{trip}", body, c.chair)
    need(s == 200, f"PATCH /trips/{{id}} with {', '.join(body)} answered {s}, not 200 {str(j)[:150]}")


def h41_listed(c, trip, who):
    j = ok(c.call("GET", "/trips", None, who), 200)
    found = [t for t in j.get("trips") or [] if isinstance(t, dict) and t.get("id") == trip]
    need(len(found) == 1, f"GET /trips does not list trip {trip} once")
    return found[0]


def h41_everywhere(c, trip, who, field, want):
    """The field on the trip in GET /trips/{id} and in GET /trips."""
    for where, view in (("GET /trips/{id}", c.view(trip, who)), ("GET /trips", h41_listed(c, trip, who))):
        need(field in view, f"a trip on {where} has no {field}")
        need(view[field] == want, f"{field} on {where} is {view[field]!r}, not {want!r}")


def h41_zone(c, who, zone):
    ok(c.call("PATCH", "/me", {"timezone": zone}, who))


def h41_wait_list(c, trip, *people):
    for p in people:
        s, j = c.signup(trip, p)
        need(s == 200 and isinstance(j, dict) and j.get("status") == "waiting",
             f"a sign-up on a full trip was not put on the waiting list ({s} {j})")


def h41_guest(c, trip, who, guest):
    s, j = c.signup(trip, who, guest_name=guest)
    need(s == 200 and isinstance(j, dict) and j.get("status") == "going", f"a sign-up with a guest gave {s} {j}")


def h41_copy(c, trip, starts):
    """A copy with everything that can come along: from ticket 83 on that has to be asked for with
    the word "arrangements", which is refused with 400 before."""
    body = {"starts_at": iso(starts)}
    s, j = c.call("POST", f"/trips/{trip}/copy", dict(body, **{"with": ["arrangements"]}), c.chair)
    if s == 400:
        s, j = c.call("POST", f"/trips/{trip}/copy", body, c.chair)
    need(s == 201 and isinstance(j, dict) and "id" in j, f"copying a trip answered {s}")
    return j["id"]


def h41_log(c):
    j = ok(c.call("GET", "/log", None, c.chair), 200)
    return [e for e in j.get("log") or j.get("entries") or next((v for v in j.values() if isinstance(v, list)), [])
            if isinstance(e, dict)]


def h41_logged_once(c, trip, member, what, act):
    """Ticket 31: an organiser's call for another member, or for the club, adds one entry to the log."""
    key = lambda e: json.dumps(e, sort_keys=True)  # noqa: E731
    before = [key(e) for e in h41_log(c)]
    act()
    new = [e for e in h41_log(c)]
    for k in before:
        new = h41_without(new, k, key)
    need(len(new) == 1, f"{what} added {len(new)} entries to GET /log, not one")
    e = new[0]
    want = member.email if member else None
    got = e.get("member").strip().lower() if isinstance(e.get("member"), str) else e.get("member")
    need(got == want, f"the log entry for {what} has member {e.get('member')!r}, not {want!r}")
    need(str(e.get("by")).strip().lower() == CHAIR, f"the log entry for {what} has by {e.get('by')!r}")
    need(e.get("trip_id") == trip, f"the log entry for {what} has trip_id {e.get('trip_id')!r}, not {trip}")


def h41_without(entries, k, key):
    for i, e in enumerate(entries):
        if key(e) == k:
            return entries[:i] + entries[i + 1:]
    return entries


def h41_fresh(p):
    return Person(p.name, p.email, p.phone, p.id)


def h41_with_import(c, doc, fn, config=None):
    """fn(club) on a new server started on an empty folder with doc as IMPORT_FILE."""
    path = Path(tempfile.mkdtemp(prefix="club-import-")) / "import.json"
    path.write_text(json.dumps(doc))
    d = type(c)(c.build, env=dict(c.env, IMPORT_FILE=str(path)), config=config, now=c.now)
    try:
        d.up()
        return fn(d)
    finally:
        d.close()


def h41_pence(value):
    """Every whole number in a field whose name ends in _pence, anywhere in the export."""
    if isinstance(value, dict):
        for k, v in value.items():
            if str(k).endswith("_pence") and isinstance(v, int) and not isinstance(v, bool):
                yield v
            yield from h41_pence(v)
    elif isinstance(value, list):
        for v in value:
            yield from h41_pence(v)


def h41_text(m):
    return f"{m.get('subject', '')}\n{m.get('body', '')}"


# ------------------------------------------------------------------------------ 41 questions
H41_CRAMPONS = {"text": "Do you need crampons?", "choices": ["Yes", "No"], "required": True}
H41_TRAIN = {"text": "Which train?"}


def h41_questions(c, trip, who=None):
    """The trip's questions by their id (as text)."""
    qs = c.view(trip, who).get("questions")
    need(isinstance(qs, list) and all(isinstance(q, dict) for q in qs), "a trip on GET /trips/{id} has no questions list")
    return {str(q.get("id")): q for q in qs}


def h41_put(c, trip, who, answers, **more):
    return c.call("PUT", f"/trips/{trip}/answers", dict({"answers": answers}, **more), who)


def h41_given(answers):
    """Answers that were given; a build may or may not list the others as null."""
    need(isinstance(answers, dict), f"answers is {answers!r}, not an object")
    return {str(k): v for k, v in answers.items() if v is not None}


def h41_mine(c, trip, who):
    return h41_given(ok(c.call("GET", f"/trips/{trip}/answers", None, who), 200).get("answers"))


def h41_all(c, trip):
    j = ok(c.call("GET", f"/trips/{trip}/answers", None, c.chair), 200)
    need(isinstance(j.get("people"), list) and isinstance(j.get("counts"), dict),
         "an organiser's GET /trips/{id}/answers has no people or no counts")
    return [(p.get("member_id"), p.get("status"), h41_given(p.get("answers")),
             sorted(str(x) for x in p.get("missing") or [])) for p in j["people"]], j


@check(41, "a")
def t41a_questions_of_a_trip(c):
    """The list on a trip: defaults, limits, ids that are never used again, and what a copy has."""
    a, b = c.members("Anouk Ashby", "Bertil Brook")
    t = h41_new(c, questions=[H41_CRAMPONS, H41_TRAIN])
    qs = h41_questions(c, t, a)
    need(sorted(qs) == ["1", "2"], f"two new questions have the ids {sorted(qs)}, not 1 and 2")
    need(qs["1"].get("text") == H41_CRAMPONS["text"] and qs["1"].get("choices") == ["Yes", "No"]
         and qs["1"].get("required") is True, f"question 1 is shown as {qs['1']}")
    need(qs["2"].get("text") == "Which train?" and qs["2"].get("choices", 0) is None
         and qs["2"].get("required") is False, f"a question given as a text only is shown as {qs['2']}")
    need(h41_listed(c, t, a).get("questions") == c.view(t, a)["questions"], "GET /trips does not show the questions")
    plain = c.trip(places=2)
    h41_everywhere(c, plain, a, "questions", [])

    c.fill(t, a, b)
    ok(h41_put(c, t, a, {"1": "No", "2": "The 10:15"}), 200)
    ok(h41_put(c, t, b, {"1": "Yes", "2": "The 11:15"}), 200)
    kept = {"id": qs["1"]["id"], "text": "Crampons?", "choices": ["Yes", "Maybe"], "required": False}
    h41_patch(c, t, questions=[kept, {"text": "Shoe size?"}])
    qs = h41_questions(c, t)
    need(sorted(qs) == ["1", "3"], f"after dropping question 2 and adding one the ids are {sorted(qs)}, not 1 and 3")
    need(qs["1"].get("text") == "Crampons?" and qs["3"].get("text") == "Shoe size?", "the questions were not replaced")
    need(h41_mine(c, t, b) == {"1": "Yes"},
         f"someone whose answer is still a choice has {h41_mine(c, t, b)}, not that one answer")
    need(h41_mine(c, t, a) == {}, "an answer that is no longer among the choices, or whose question is gone, was kept")
    h41_patch(c, t, title="Hut and hill")
    need(sorted(h41_questions(c, t)) == ["1", "3"], "a PATCH that does not mention questions changed them")

    good = {"text": "x", "choices": ["1", "2"]}
    for bad, why in (([good] * 11, "11 questions"), ([{"text": "x" * 201}], "a text of 201 characters"),
                     ([{"text": ""}], "an empty text"), ([{"text": "x", "choices": ["only"]}], "a single choice"),
                     ([{"text": "x", "choices": ["same", "same"]}], "the same choice twice"),
                     ([{"text": "x", "choices": [str(n) for n in range(11)]}], "11 choices"),
                     ([{"text": "x", "choices": ["ok", "y" * 51]}], "a choice of 51 characters"),
                     ([{"text": "x", "required": "yes"}], "required that is text"),
                     ([dict(good, id=99)], "an id the trip does not have"),
                     ([dict(good, id=2)], "the id of a question that is gone"), ("crampons", "a text for a list")):
        s, _ = c.call("PATCH", f"/trips/{t}", {"questions": bad}, c.chair)
        need(s == 400, f"questions with {why} answered {s}, not 400")
    need(sorted(h41_questions(c, t)) == ["1", "3"] and h41_mine(c, t, b) == {"1": "Yes"},
         "a refused list of questions changed something")

    # what a copy has (ticket 33): the same questions, numbered from 1, and nobody's answers
    copy = h41_copy(c, t, START + days(30))
    cq = h41_questions(c, copy)
    need(sorted(cq) == ["1", "2"], f"the questions of a copy have the ids {sorted(cq)}, not 1 and 2")
    need({q.get("text") for q in cq.values()} == {"Crampons?", "Shoe size?"}, "a copy does not have the same questions")
    c.fill(copy, b)
    need(h41_mine(c, copy, b) == {}, "someone's answers came along to the copy of a trip")

    h41_patch(c, t, questions=[])
    h41_patch(c, t, questions=[{"text": "x" * 200, "choices": ["y" * 50, "z"]}] + [good] * 9)
    need(sorted(h41_questions(c, t), key=int) == [str(n) for n in range(4, 14)],
         "ten questions at the limits, after the others were dropped, are not numbered 4 to 13")


@check(41, "b", now=MAY)
def t41b_answering(c):
    """Who may answer, what is refused, and the last day where each member is (ticket 01)."""
    bk, rt, ln, w, x = c.members("Bakyt Bek", "Rosa Ruiz", "Lena Lund", "Wanda Wren", "Xavier Xu")
    h41_zone(c, bk, "Asia/Bishkek")
    h41_zone(c, rt, "America/Tegucigalpa")
    t = h41_new(c, places=3, starts=JUNE_TRIP, questions=[H41_CRAMPONS, H41_TRAIN], answers_by="2027-06-01")
    h41_everywhere(c, t, ln, "answers_by", "2027-06-01")
    off = h41_new(c, places=3, starts=JUNE_TRIP + days(1), title="Day walk", questions=[H41_TRAIN])
    h41_everywhere(c, off, ln, "answers_by", None)
    for bad in ("2027-02-30", "soon", 5):
        need(c.call("PATCH", f"/trips/{t}", {"answers_by": bad}, c.chair)[0] == 400, f"answers_by {bad!r} was not refused with 400")
    c.fill(t, bk, rt, ln)
    h41_wait_list(c, t, w)
    c.fill(off, ln)

    ok(h41_put(c, t, ln, {"1": "Yes", "2": "x" * 500}), 200)
    ok(h41_put(c, t, ln, {"2": "The 10:15"}), 200)
    need(h41_mine(c, t, ln) == {"1": "Yes", "2": "The 10:15"}, "a question that was not mentioned did not keep its answer")
    ok(h41_put(c, t, ln, {"1": None}), 200)
    need(h41_mine(c, t, ln) == {"2": "The 10:15"}, "null did not clear an answer")
    for bad, why in (({"2": "The 12:15", "1": "Perhaps"}, "an answer that is not a choice"),
                     ({"2": "The 12:15", "9": "Yes"}, "an unknown question"), ({"2": ""}, "an empty answer"),
                     ({"2": "x" * 501}, "an answer of 501 characters")):
        s, _ = h41_put(c, t, ln, bad)
        need(s == 400, f"{why} was answered with {s}, not 400")
    need(h41_mine(c, t, ln) == {"2": "The 10:15"}, "something of a refused call was kept")
    ok(h41_put(c, t, w, {"1": "No"}), 200)
    need(h41_put(c, t, x, {"1": "No"})[0] == 409, "somebody with no booking was not refused with 409")
    need(h41_put(c, t, ln, {"1": "No"}, member_id=bk.id)[0] == 403, "a member could answer for someone else")
    need(h41_put(c, t, c.chair, {"1": "No"}, member_id=x.id)[0] == 409,
         "an organiser's answer for someone with no booking was not refused with 409")
    h41_logged_once(c, t, bk, "an organiser's answer for a member",
                    lambda: ok(h41_put(c, t, c.chair, {"1": "Yes"}, member_id=bk.id), 200))
    need(h41_mine(c, t, bk) == {"1": "Yes"}, "an organiser's answer for a member is not the member's answer")

    over = {bk: at(2027, 6, 1, 18), ln: at(2027, 6, 1, 23), rt: at(2027, 6, 2, 6)}
    for who, end in over.items():
        c.set_now(end - minutes(1))
        s, _ = h41_put(c, t, who, {"2": "The last minute"})
        need(s == 200, f"an answer by {who} at {iso(c.now)}, still 1 June where they are, was answered with {s}")
        c.set_now(end)
        s, _ = h41_put(c, t, who, {"2": "Too late"})
        need(s == 409, f"an answer by {who} at {iso(c.now)}, when 1 June is over where they are, gave {s}, not 409")
        need(h41_mine(c, t, who).get("2") == "The last minute", "an answer after the last day was kept")
    ok(h41_put(c, t, c.chair, {"2": "By phone"}, member_id=bk.id), 200)
    need(h41_mine(c, t, bk).get("2") == "By phone", "an organiser could not answer for someone after the last day")

    ok(h41_put(c, off, ln, {"1": "The 9:00"}), 200)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair))
    need(h41_put(c, off, ln, {"1": "The 9:30"})[0] == 409, "an answer on a cancelled trip was not refused with 409")


@check(41, "c", tags=("export",))
def t41c_reading_answers(c):
    """Who reads what, guests and people waiting in the counts, moving up, dropping out, the export."""
    a, b, w, v, x = c.members("Anouk Ashby", "Bertil Brook", "Wanda Wren", "Vera Vale", "Xavier Xu")
    t = h41_new(c, places=3, questions=[H41_CRAMPONS, dict(H41_TRAIN, required=True),
                                        {"text": "Van or train?", "choices": ["Van", "Train"]}])
    need(len(h41_questions(c, t)) == 3, "the trip does not have its three questions")
    h41_guest(c, t, a, "Gus Gale")
    c.fill(t, b)
    h41_wait_list(c, t, w, v)
    ok(h41_put(c, t, a, {"1": "Yes", "2": "Sleeper train"}), 200)
    ok(h41_put(c, t, b, {"1": "No"}), 200)
    ok(h41_put(c, t, w, {"1": "Yes", "3": "Van"}), 200)

    people, j = h41_all(c, t)
    need(people == [(a.id, "going", {"1": "Yes", "2": "Sleeper train"}, []), (b.id, "going", {"1": "No"}, ["2"]),
                    (w.id, "waiting", {"1": "Yes", "3": "Van"}, ["2"]), (v.id, "waiting", {}, ["1", "2"])],
         f"an organiser sees the answers as {people}")
    need([p.get("name") for p in j["people"]] == [p.name for p in (a, b, w, v)], "the people have not their names")
    counts = {str(k): n for k, n in j["counts"].items()}
    need(counts.get("1") == {"Yes": 1, "No": 1},
         f"the counts of question 1 are {counts.get('1')}: one Yes and one No, guests and people waiting left out")
    need(counts.get("3") == {"Van": 0, "Train": 0}, f"the counts of question 3 are {counts.get('3')}, not 0 and 0")

    s, own = c.call("GET", f"/trips/{t}/answers", None, b)
    need(s == 200 and isinstance(own, dict) and h41_given(own.get("answers")) == {"1": "No"},
         f"a member who is booked reads {s} {own}, not their own answers")
    need("people" not in own and "Sleeper" not in json.dumps(own), "a member reads somebody else's answers")
    need(h41_mine(c, t, w) == {"1": "Yes", "3": "Van"}, "somebody waiting does not read their own answers")
    need(c.call("GET", f"/trips/{t}/answers", None, x)[0] == 403, "a member with no booking was not refused with 403")

    # the first waiting moves up with their answers; those of a booking that ends are gone
    ok(c.dropout(t, b))
    need(c.going(t) == [a.id, w.id], "the first in line did not get the free place")
    h41_wait_list(c, t, b)
    people, j = h41_all(c, t)
    want = [(a.id, "going", {"1": "Yes", "2": "Sleeper train"}, []), (w.id, "going", {"1": "Yes", "3": "Van"}, ["2"]),
            (v.id, "waiting", {}, ["1", "2"]), (b.id, "waiting", {}, ["1", "2"])]
    need(people == want, f"after a drop-out and a new sign-up the answers are {people}")
    need(j["counts"].get("1") == {"Yes": 2, "No": 0}, f"after somebody moved up question 1 counts {j['counts'].get('1')}")

    def same(d):
        need(h41_all(d, t)[0] == want, "the answers are not the same after export and import")
        need(d.view(t).get("questions") == c.view(t).get("questions"), "the questions were lost in export and import")
    h41_with_import(c, export(c), same)

    def old(d):
        trips = ok(d.call("GET", "/trips/1", None, d.chair), 200)
        need(trips.get("questions") == [] and trips.get("answers_by", 0) is None,
             "a trip from an export made before the change does not show no questions")
    h41_with_import(c, old_export(), old)


# ------------------------------------------------------------------------------- 42 deposits
def h41_pay(c, trip, who, holder, by=None, **more):
    return c.call("POST", f"/trips/{trip}/deposits", dict({"member_id": who.id, "held_by": holder.id}, **more),
                  by or c.chair)


def h41_paid(c, trip, who, holder, want, **more):
    s, j = h41_pay(c, trip, who, holder, **more)
    need(s == 200 and isinstance(j, dict), f"POST /trips/{{id}}/deposits for {who} answered {s}, not 200")
    need(j.get("amount_pence") == want, f"the deposit recorded for {who} is {j.get('amount_pence')!r}, not {want}")


def h41_deposits(c, trip):
    j = ok(c.call("GET", f"/trips/{trip}/deposits", None, c.chair), 200)
    need(isinstance(j.get("deposits"), list), "an organiser's GET /trips/{id}/deposits has no deposits list")
    return j["deposits"]


def h41_rows(c, trip):
    return [(e.get("member_id"), e.get("due_pence"), e.get("paid_pence"), e.get("held_by")) for e in h41_deposits(c, trip)]


def h41_settlement(c, trip, who=None):
    return ok(c.call("GET", f"/trips/{trip}/settlement", None, who or c.chair), 200)


def h41_share(settlement, who):
    found = [s for s in settlement.get("shares") or [] if isinstance(s, dict) and s.get("member_id") == who.id]
    need(len(found) == 1, f"the settlement has {len(found)} shares for {who}, not one")
    return tuple(found[0].get(k) for k in ("owes_pence", "paid_pence", "balance_pence"))


def h41_payments(settlement):
    return sorted((p.get("from"), p.get("to"), p.get("amount_pence")) for p in settlement.get("payments") or [])


@check(42, "a")
def t42a_recording(c):
    """The trip's deposit, what is recorded for a guest, someone waiting and an amount, who sees what."""
    a, b, w, v, x = c.members("Anouk Ashby", "Bertil Brook", "Wanda Wren", "Vera Vale", "Xavier Xu")
    t = h41_new(c, places=3, deposit="20.00")
    h41_everywhere(c, t, a, "deposit_pence", 2000)
    h41_everywhere(c, c.trip(places=2), a, "deposit_pence", None)
    for bad in ("0", -5, "abc"):
        need(c.call("PATCH", f"/trips/{t}", {"deposit": bad}, c.chair)[0] == 400, f"a deposit of {bad!r} was not refused with 400")
    h41_guest(c, t, a, "Gus Gale")
    c.fill(t, b)
    h41_wait_list(c, t, w, v)

    need(h41_rows(c, t) == [(a.id, 4000, 0, None), (b.id, 2000, 0, None)],
         f"before anybody paid an organiser sees {h41_rows(c, t)}, not everyone going, twice the deposit with a guest")
    h41_paid(c, t, a, b, 4000)
    h41_paid(c, t, b, b, 1250, amount="12.50")
    h41_paid(c, t, w, c.chair, 2000)
    need(h41_rows(c, t) == [(a.id, 4000, 4000, b.id), (b.id, 2000, 1250, b.id), (w.id, 0, 2000, c.chair.id)],
         f"with three deposits recorded an organiser sees {h41_rows(c, t)}")
    need([e.get("name") for e in h41_deposits(c, t)] == [a.name, b.name, w.name], "the deposits have not the members' names")
    h41_paid(c, t, b, a, 2000)
    need(h41_rows(c, t)[1] == (b.id, 2000, 2000, a.id), "recording again did not replace what was recorded")

    for who, want in ((a, (4000, 4000)), (w, (0, 2000))):
        own = ok(c.call("GET", f"/trips/{t}/deposits", None, who), 200)
        need((own.get("due_pence"), own.get("paid_pence")) == want, f"{who} reads {own} about their own deposit")
        need("deposits" not in own, "a member reads other people's deposits")
    for who in (v, x):
        need(c.call("GET", f"/trips/{t}/deposits", None, who)[0] == 403, f"{who}, not going and with no deposit, was not refused with 403")
    need(h41_pay(c, t, a, a, by=a)[0] == 403, "a member could record a deposit")
    need(c.call("DELETE", f"/trips/{t}/deposits/{a.id}", None, a)[0] == 403, "a member could take a deposit away")

    # another deposit for the trip changes what is due and nothing that is recorded
    h41_patch(c, t, deposit="30.00")
    need(h41_rows(c, t)[:2] == [(a.id, 6000, 4000, b.id), (b.id, 3000, 2000, a.id)],
         f"after the trip's deposit went up an organiser sees {h41_rows(c, t)}")
    ok(c.call("DELETE", f"/trips/{t}/deposits/{b.id}", None, c.chair), 200)
    need(c.call("DELETE", f"/trips/{t}/deposits/{b.id}", None, c.chair)[0] == 404, "taking away a deposit that is not there did not answer 404")
    need(h41_rows(c, t)[1] == (b.id, 3000, 0, None), "a deposit that was taken away still shows")
    h41_patch(c, t, deposit=None)
    h41_everywhere(c, t, a, "deposit_pence", None)
    need([r[1] for r in h41_rows(c, t)] == [0, 0, 0], "something is due on a trip with no deposit")
    refused(h41_pay(c, t, b, a), 409)
    h41_paid(c, t, b, a, 700, amount="7.00")


@check(42, "b")
def t42b_settlement(c):
    """A deposit is money passed on; it is still owed to someone who dropped out; settled is settled."""
    a, b = c.members("Anouk Ashby", "Bertil Brook")
    t = h41_new(c, places=4, deposit="20.00")
    c.fill(t, a, b)
    ok(c.call("POST", f"/trips/{t}/costs", {"description": "Hut", "amount": "30.00", "paid_by": b.id}, c.chair), 201)
    h41_paid(c, t, a, c.chair, 2000)      # held by someone who is not going and has paid nothing
    st = h41_settlement(c, t)
    need(st.get("total_pence") == 3000, f"the total is {st.get('total_pence')}, not the 3000 of the one cost")
    need(h41_share(st, a) == (1500, 2000, 500), f"the one who paid a deposit owes, paid and has left {h41_share(st, a)}")
    need(h41_share(st, b) == (1500, 3000, 1500), f"the one who paid the cost owes, paid and has left {h41_share(st, b)}")
    need(h41_share(st, c.chair) == (0, -2000, -2000), f"the one who holds the deposit has {h41_share(st, c.chair)}")
    pays = sorted([(c.chair.id, a.id, 500), (c.chair.id, b.id, 1500)])
    need(h41_payments(st) == pays, f"the payments are {h41_payments(st)}, not {pays}")
    pk = ok(c.call("GET", f"/trips/{t}/pack", None, a), 200)
    need((pk.get("owes_pence"), pk.get("paid_pence"), pk.get("balance_pence")) == (1500, 2000, 500),
         "the trip pack does not show the settlement with the deposit")
    h41_paid(c, t, b, b, 2000)            # held by the payer themselves
    need(h41_payments(h41_settlement(c, t)) == pays and h41_share(h41_settlement(c, t), b) == (1500, 3000, 1500),
         "a deposit held by the payer themselves changed the settlement")
    need([k.get("amount_pence") for k in ok(c.call("GET", f"/trips/{t}/costs", None, c.chair), 200).get("costs") or []]
         == [3000], "a deposit changed the trip's costs")

    ok(c.dropout(t, a))
    need(h41_rows(c, t) == [(b.id, 2000, 2000, b.id), (a.id, 0, 2000, c.chair.id)],
         f"after the payer dropped out the deposits are {h41_rows(c, t)}")
    st = h41_settlement(c, t)
    need(h41_share(st, a) == (0, 2000, 2000) and h41_payments(st) == [(c.chair.id, a.id, 2000)],
         f"someone who dropped out does not get their deposit back: {h41_payments(st)}")
    need(h41_share(h41_settlement(c, t, a), a) == (0, 2000, 2000), "someone who dropped out does not see their own part")
    own = ok(c.call("GET", f"/trips/{t}/deposits", None, a), 200)
    need((own.get("due_pence"), own.get("paid_pence")) == (0, 2000), f"someone who dropped out reads {own} about their deposit")

    c.set_now(START + hours(5))           # accounts are settled after the trip
    ok(c.call("POST", f"/trips/{t}/settle", {}, c.chair))
    refused(h41_pay(c, t, b, a), 409)
    refused(c.call("DELETE", f"/trips/{t}/deposits/{a.id}", None, c.chair), 409)
    need(h41_payments(h41_settlement(c, t)) == [(c.chair.id, a.id, 2000)], "a refused change altered settled accounts")


@check(42, "c", tags=("export",))
def t42c_refusals_log_copy_export(c):
    """Bad values, the log (ticket 31), a copy (ticket 33), and whole pence in the export (ticket 05)."""
    a, b, x = c.members("Anouk Ashby", "Bertil Brook", "Xavier Xu")
    t = h41_new(c, places=4, deposit="23.45")
    c.fill(t, a, b)
    h41_logged_once(c, t, a, "recording a deposit", lambda: h41_paid(c, t, a, b, 1789, amount="17.89"))
    path = f"/trips/{t}/deposits"
    for body, why in (({"held_by": b.id}, "no member_id"), ({"member_id": a.id}, "no held_by"),
                      ({"member_id": 99999, "held_by": b.id}, "a member_id that is no member"),
                      ({"member_id": a.id, "held_by": 99999}, "a held_by that is no member"),
                      ({"member_id": a.id, "held_by": b.id, "amount": "lots"}, "a bad amount"),
                      ({"member_id": a.id, "held_by": b.id, "amount": -5}, "an amount below nothing")):
        s, j = c.call("POST", path, body, c.chair)
        need(s == 400 and isinstance(j, dict) and j.get("message"), f"a deposit with {why} gave {s}, not 400 with a message")
    refused(h41_pay(c, t, x, b), 409)
    want = [(a.id, 2345, 1789, b.id), (b.id, 2345, 0, None)]
    need(h41_rows(c, t) == want, f"after the refused calls the deposits are {h41_rows(c, t)}")

    copy = h41_copy(c, t, START + days(30))
    need(c.view(copy).get("deposit_pence") == 2345, "a copy of the trip does not have its deposit")
    need(h41_rows(c, copy) == [], "a deposit that somebody paid came along to a copy of the trip")

    doc = export(c)
    found = set(h41_pence(doc))
    need({2345, 1789} <= found, "the trip's deposit and the one recorded are not whole pence in _pence fields of the export")

    def same(d):
        need(h41_rows(d, t) == want, f"after export and import the deposits are {h41_rows(d, t)}")
        need(d.view(t).get("deposit_pence") == 2345, "the trip's deposit was lost in export and import")
        need(h41_share(h41_settlement(d, t), a) == (0, 1789, 1789), "after export and import the settlement has no deposit")
    h41_with_import(c, doc, same)

    def old(d):
        need(d.view(1).get("deposit_pence", 0) is None, "a trip from an older export does not show deposit_pence null")
        need(all(r[1:] == (0, 0, None) for r in h41_rows(d, 1)), "a trip from an older export has deposits")
    h41_with_import(c, old_export(), old)

    h41_logged_once(c, t, a, "taking a deposit away",
                    lambda: ok(c.call("DELETE", f"/trips/{t}/deposits/{a.id}", None, c.chair), 200))


# ---------------------------------------------------------------------- 43 a date for the deposit
def h41_late(c, who, mark=()):
    return c.since(mark, who, "deposit_late")


def h41_told(c, contact, about, mark=()):
    """The deposit_late_contacts mails to this contact that name this member."""
    return [m for m in c.since(mark, contact, "deposit_late_contacts") if about.name in h41_text(m)]


@check(43, "a", tags=("wording",), now=MAY)
def t43a_when_the_day_is_over(c):
    """One mail when the day is over where the member is (ticket 01), and one to each contact."""
    olive = c.member("Olive Oak", organiser=True)
    bk, rt, ln, full, w = c.members("Bakyt Bek", "Rosa Ruiz", "Lena Lund", "Fiona Fell", "Wanda Wren")
    h41_zone(c, bk, "Asia/Bishkek")
    h41_zone(c, rt, "America/Tegucigalpa")
    t = h41_new(c, places=5, starts=JUNE_TRIP, deposit="20.00", deposit_by="2027-06-01")
    h41_everywhere(c, t, bk, "deposit_by", "2027-06-01")
    h41_patch(c, t, contacts=[c.chair.id, olive.id])
    h41_guest(c, t, bk, "Gus Gale")
    c.fill(t, rt, ln, full)
    h41_wait_list(c, t, w)
    h41_paid(c, t, full, ln, 2000)
    h41_paid(c, t, ln, full, 500, amount="5.00")

    done = []
    for who, end, missing in ((bk, at(2027, 6, 1, 18), "40.00"), (ln, at(2027, 6, 1, 23), "15.00"),
                              (rt, at(2027, 6, 2, 6), "20.00")):
        c.set_now(end - minutes(2))
        c.quiet(2)
        need(not h41_late(c, who) and not h41_told(c, olive, who),
             f"a deposit_late mail about {who} went out at {iso(c.now)}, before 1 June was over where they are")
        c.set_now(end + minutes(1))
        need(c.wait(lambda: h41_late(c, who)), f"{who} got no deposit_late mail at {iso(c.now)}, when 1 June was over there")
        need(missing in h41_text(h41_late(c, who)[0]), f"the deposit_late mail to {who} does not have the amount {missing}")
        for contact in (c.chair, olive):
            need(c.wait(lambda: h41_told(c, contact, who)), f"{contact} got no deposit_late_contacts mail naming {who}")
            m = h41_told(c, contact, who)[0]
            need(missing in h41_text(m), f"the deposit_late_contacts mail about {who} does not have the amount {missing}")
            # ticket 07: no other member's address or phone number in the body of a mail
            need(who.email not in str(m.get("body")) and who.phone not in str(m.get("body")),
                 "a deposit_late_contacts mail has the member's email address or phone number")
        done.append(who)
    c.set_now(at(2027, 6, 3, 12))
    c.quiet()
    for who in done:
        need(len(h41_late(c, who)) == 1 and all(len(h41_told(c, k, who)) == 1 for k in (c.chair, olive)),
             f"{who} was written about more than once")
    need(not h41_late(c, full), "someone whose deposit is recorded in full got a deposit_late mail")
    need(not h41_late(c, w), "someone only waiting got a deposit_late mail")
    need(len(c.since((), kind="deposit_late_contacts")) == 6, "the contacts were written to about somebody else as well")


@check(43, "b", now=MAY, config={"club_contact": "desk@club.example"})
def t43b_once_afresh_and_not_at_all(c):
    """A place that comes later, a deposit that goes up, a new date, a trip cancelled and restored, a
    trip that has started, one with no deposit, and one with no contact left (ticket 08)."""
    pete = c.member("Pete Pine", organiser=True)
    a, b, w, k, s1, n, d = c.members("Anouk Ashby", "Bertil Brook", "Wanda Wren", "Karin Kerr", "Sven Sund",
                                     "Nora Nash", "Dora Dale")
    due = {"deposit": "20.00", "deposit_by": "2027-06-01"}
    t = h41_new(c, places=2, starts=JUNE_TRIP, **due)
    h41_everywhere(c, t, a, "deposit_by", "2027-06-01")
    c.fill(t, a, b)
    h41_wait_list(c, t, w)
    off = h41_new(c, starts=JUNE_TRIP, title="Called off", **due)
    c.fill(off, k)
    begun = h41_new(c, starts=at(2027, 6, 1, 10), title="Begun by then", **due)
    c.fill(begun, s1)
    free = h41_new(c, starts=JUNE_TRIP, title="No deposit", deposit_by="2027-06-01")
    c.fill(free, n)
    alone = h41_new(c, starts=JUNE_TRIP, title="Nobody in charge", **due)
    h41_patch(c, alone, contacts=[pete.id])
    ok(c.call("DELETE", f"/members/{pete.id}", None, c.chair))
    c.fill(alone, d)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair))

    c.set_now(at(2027, 6, 2, 0))
    need(c.wait(lambda: h41_late(c, a) and h41_late(c, b) and h41_late(c, d)), "no deposit_late mails when the day was over")
    need(c.wait(lambda: c.since((), "desk@club.example", "deposit_late_contacts")),
         "with no contact left who is an organiser the mail did not go to the club contact")
    c.quiet()
    for who, why in ((k, "a cancelled trip"), (s1, "a trip that has started"), (n, "a trip with no deposit"), (w, "the waiting list")):
        need(not h41_late(c, who), f"someone on {why} got a deposit_late mail")
    need(len(c.since((), "desk@club.example", "deposit_late_contacts")) == 1, "the club contact was written to more than once")

    # restored after the day: the mail goes then
    ok(c.call("POST", f"/trips/{off}/restore", {}, c.chair))
    need(c.wait(lambda: h41_late(c, k)), "after a cancelled trip was restored the deposit_late mail did not go")
    # someone who gets a place after the last day is written to at once
    ok(c.dropout(t, a))
    need(c.wait(lambda: h41_late(c, w)), "someone who got a place after the last day got no deposit_late mail")
    need(c.wait(lambda: h41_told(c, c.chair, w)), "the contact did not hear about someone who got a place after the last day")
    # once for a trip, also when the deposit goes up
    h41_patch(c, t, deposit="30.00")
    c.quiet()
    need(len(h41_late(c, b)) == 1 and len(h41_late(c, w)) == 1, "somebody was written to again when the deposit went up")
    # another date starts afresh, for whoever is still short
    h41_paid(c, t, b, w, 3000)
    mark = c.mark()
    h41_patch(c, t, deposit_by="2027-06-05")
    c.set_now(at(2027, 6, 5, 22))
    c.quiet(2)
    need(not h41_late(c, w, mark), "a deposit_late mail went out before the new day was over")
    c.set_now(at(2027, 6, 5, 23, 1))
    need(c.wait(lambda: h41_late(c, w, mark) and h41_told(c, c.chair, w, mark)),
         "after another deposit_by was over, someone still short was not written about again")
    c.quiet(2)
    need(len(h41_late(c, w, mark)) == 1, "someone still short got more than one mail for the new day")
    need(not h41_late(c, b, mark), "someone who has paid in full since was written to for the new day")
    need(c.going(t) == [b.id, w.id], "somebody lost their place over a deposit")


@check(43, "c", tags=("export",), now=MAY)
def t43c_what_is_missing_and_export(c):
    """deposit_by, late and deposit_missing_pence; a club started again does not write twice."""
    bk, rt, f, w = c.members("Bakyt Bek", "Rosa Ruiz", "Fiona Fell", "Wanda Wren")
    h41_zone(c, bk, "Asia/Bishkek")
    h41_zone(c, rt, "America/Tegucigalpa")
    t = h41_new(c, places=4, starts=JUNE_TRIP, deposit="20.00", deposit_by="2027-06-01")
    plain = h41_new(c, starts=JUNE_TRIP + days(2), title="Day walk")
    h41_everywhere(c, t, rt, "deposit_by", "2027-06-01")
    h41_everywhere(c, plain, rt, "deposit_by", None)
    for bad in ("2027-02-30", "next week", 5):
        refused(c.call("PATCH", f"/trips/{t}", {"deposit_by": bad}, c.chair), 400)
    h41_guest(c, t, bk, "Gus Gale")
    c.fill(t, rt, f)
    h41_wait_list(c, t, w)
    c.fill(plain, bk)
    h41_paid(c, t, bk, f, 1500, amount="15.00")
    h41_paid(c, t, f, f, 2000)

    def missing(club, who, trip):
        rows = ok(club.call("GET", "/me/trips", None, who), 200).get("trips") or []
        row = next((e for e in rows if isinstance(e, dict) and e.get("id") == trip), None)
        need(row is not None, f"GET /me/trips does not list trip {trip} for {who}")
        return row.get("deposit_missing_pence")

    for who, trip, want, why in ((bk, t, 2500, "a booking with a guest, 15.00 paid"), (rt, t, 2000, "nothing paid"),
                                 (f, t, 0, "paid in full"), (w, t, 0, "only waiting"), (bk, plain, 0, "no deposit")):
        got = missing(c, who, trip)
        need(got == want, f"deposit_missing_pence is {got!r}, not {want} ({why})")

    def late(club):
        return {e.get("member_id"): e.get("late") for e in h41_deposits(club, t)}
    need(late(c) == {bk.id: False, rt.id: False, f.id: False}, f"before the day is over late is {late(c)}")
    c.set_now(at(2027, 6, 2, 0))          # over in Bishkek and London, not in Roatan
    want = {bk.id: True, rt.id: False, f.id: False}
    need(late(c) == want, f"with the day over in Bishkek only, late is {late(c)}")
    for who in (bk, rt):
        own = ok(c.call("GET", f"/trips/{t}/deposits", None, who), 200)
        need(own.get("late") is want[who.id] and own.get("deposit_by") == "2027-06-01",
             f"{who} reads {own} about their own deposit")
    need(c.wait(lambda: h41_late(c, bk) and h41_told(c, c.chair, bk)), "no deposit_late mails when the day was over")
    c.quiet(1)

    def again(d):
        need(d.view(t).get("deposit_by") == "2027-06-01", "deposit_by was lost in export and import")
        need(late(d) == want and missing(d, h41_fresh(bk), t) == 2500, "the deposits are not the same after export and import")
        d.set_now(at(2027, 6, 2, 6, 1))
        need(d.wait(lambda: h41_late(d, rt)), "a club started from the export did not write to someone whose day was over later")
        d.quiet(2)
        need(not h41_late(d, bk) and not h41_told(d, d.chair, bk), "a club started from the export wrote about somebody twice")
    h41_with_import(c, export(c), again)

    def old(d):
        need(d.view(1).get("deposit_by", 0) is None, "a trip from an older export does not show deposit_by null")
    h41_with_import(c, old_export(), old)


# ------------------------------------------------------------------------------- 44 register
def h41_register(c, trip, who=None):
    s, j = c.call("GET", f"/trips/{trip}/register", None, who or c.chair)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("people"), list),
         f"GET /trips/{{id}}/register answered {s}, not 200 with people")
    return j


def h41_marks(c, trip, who=None):
    j = h41_register(c, trip, who)
    return ([(p.get("member_id"), p.get("present", 0), p.get("guest_present", 0)) for p in j["people"]],
            (j.get("present"), j.get("absent"), j.get("unmarked")))


def h41_mark(c, trip, who=None, **lists):
    return c.call("PUT", f"/trips/{trip}/register", {k: [p.id for p in v] for k, v in lists.items()}, who or c.chair)


@check(44, "a")
def t44a_who_and_when(c):
    """Organisers and the leader, from exactly two hours before the start, with no last day."""
    a, l, x = c.members("Anouk Ashby", "Lena Lund", "Xavier Xu")
    t = c.trip(places=4)
    c.fill(t, l, a)
    need(h41_marks(c, t) == ([(l.id, None, None), (a.id, None, None)], (0, 0, 2)),
         f"ten days before the trip the register is {h41_marks(c, t)}, not everyone unmarked")
    ok(c.call("PUT", f"/trips/{t}/leader", {"member_id": l.id}, c.chair), 200)
    off = c.trip(places=2, title="Called off")
    c.fill(off, x)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair))

    c.set_now(START - hours(2) - minutes(1))
    refused(h41_mark(c, t, present=[a]), 409)
    need(h41_marks(c, t)[1] == (0, 0, 2), "a call that came too early marked somebody")
    c.set_now(START - hours(2))
    # ticket 31: something an organiser does for the club adds one entry to the log
    h41_logged_once(c, t, None, "an organiser's register", lambda: ok(h41_mark(c, t, present=[a]), 200))
    ok(h41_mark(c, t, l, absent=[l]), 200)
    need(h41_marks(c, t)[0] == [(l.id, False, None), (a.id, True, None)], f"the marks are {h41_marks(c, t)[0]}")
    refused(h41_mark(c, off, present=[x]), 409)
    need(h41_marks(c, off)[1] == (0, 0, 1), "GET on a cancelled trip does not show the register unmarked")

    for who in (a, x):
        need(h41_mark(c, t, who, present=[a])[0] == 403, f"{who}, a member who does not lead, could mark people")
        need(c.call("GET", f"/trips/{t}/register", None, who)[0] == 403, f"{who}, a member who does not lead, could read the register")
    need(h41_mark(c, 99999, present=[a])[0] == 404, "marking on a trip that does not exist did not answer 404")
    need(c.call("GET", "/trips/99999/register", None, c.chair)[0] == 404, "the register of a trip that does not exist did not answer 404")
    # ticket 06: a leader who is not an organiser sees short names, an organiser full ones
    seen = {p.get("member_id"): p.get("name") for p in h41_register(c, t, l)["people"]}
    need(seen.get(a.id) == h41_short(a.name), f"the leader reads {seen.get(a.id)!r}, not {h41_short(a.name)!r}")
    seen = {p.get("member_id"): p.get("name") for p in h41_register(c, t)["people"]}
    need(seen == {a.id: a.name, l.id: l.name}, f"an organiser reads the names {seen}")

    c.set_now(START + days(40))
    ok(h41_mark(c, t, present=[l]), 200)
    need(h41_marks(c, t) == ([(l.id, True, None), (a.id, True, None)], (2, 0, 0)),
         "a mark could not be put right long after the trip")


@check(44, "b", now=START - hours(3))
def t44b_marks_and_guests(c):
    """What each list does to members and guests, and a refused call that marks nobody."""
    a, b, d, x = c.members("Anouk Ashby", "Bertil Brook", "Dora Dale", "Xavier Xu")
    t = c.trip(places=5)
    h41_guest(c, t, a, "Gus Gale")
    h41_guest(c, t, b, "Gil Gray")
    c.fill(t, d)
    need(h41_marks(c, t) == ([(a.id, None, None), (b.id, None, None), (d.id, None, None)], (0, 0, 5)),
         f"nobody is marked and the register is {h41_marks(c, t)}; guests are counted")
    need([p.get("guest_name", 0) for p in h41_register(c, t)["people"]] == ["Gus Gale", "Gil Gray", None],
         "the register does not have the guests' names")
    ok(c.call("POST", f"/trips/{t}/costs", {"description": "Hut", "amount": "50.00", "paid_by": d.id}, c.chair), 201)

    c.set_now(START - hours(1))
    ok(h41_mark(c, t, present=[a, b], guests_absent=[a]), 200)
    want = ([(a.id, True, False), (b.id, True, True), (d.id, None, None)], (3, 1, 1))
    need(h41_marks(c, t) == want, f"with one guest absent the register is {h41_marks(c, t)}, not {want}")
    ok(h41_mark(c, t, absent=[b]), 200)
    want = ([(a.id, True, False), (b.id, False, False), (d.id, None, None)], (1, 3, 1))
    need(h41_marks(c, t) == want, f"with a member absent, who had a guest, the register is {h41_marks(c, t)}, not {want}")
    ok(h41_mark(c, t, present=[a]), 200)
    want = ([(a.id, True, True), (b.id, False, False), (d.id, None, None)], (2, 2, 1))
    need(h41_marks(c, t) == want, f"marked present again without guests_absent, the register is {h41_marks(c, t)}, not {want}")

    for body, why in (({"present": [d.id, x.id]}, "somebody who is not going"),
                      ({"present": [d.id], "absent": [d.id]}, "the same person present and absent"),
                      ({"absent": [d.id], "guests_absent": [a.id]}, "a guest absent whose member is not in present in that call"),
                      ({"present": [d.id], "guests_absent": [d.id]}, "guests_absent for a member without a guest"),
                      ({"present": d.id}, "a number for a list"), ({"absent": [d.id, "nobody"]}, "a text in a list")):
        s, j = c.call("PUT", f"/trips/{t}/register", body, c.chair)
        need(s == 400 and isinstance(j, dict) and j.get("message"), f"{why} gave {s}, not 400 with a message")
        need(h41_marks(c, t) == want, f"a call refused for {why} marked somebody")

    owes = h41_share(h41_settlement(c, t), b)[0]
    need(owes == 2000, f"someone absent with their guest owes {owes} of 5000 shared by five people, not 2000")


@check(44, "c", tags=("export",), now=START - hours(3))
def t44c_no_shows_dropout_export(c):
    """no_shows in GET /stats, the mark of someone who drops out, and the export."""
    a, b, d, e = c.members("Anouk Ashby", "Bertil Brook", "Dora Dale", "Edda Eck")
    t = c.trip(places=6)
    h41_guest(c, t, a, "Gus Gale")
    h41_guest(c, t, b, "Gil Gray")
    c.fill(t, d)
    off = c.trip(places=2, title="Called off")
    c.fill(off, e)

    def no_shows(club):
        j = ok(club.call("GET", "/stats", None, club.chair), 200)
        need("no_shows" in j, "GET /stats has no no_shows")
        return j["no_shows"]

    need(no_shows(c) == 0, "there are no_shows before anybody was marked")
    c.set_now(START - hours(1))
    ok(h41_mark(c, t, absent=[a, d], present=[b], guests_absent=[b]), 200)
    ok(h41_mark(c, off, absent=[e]), 200)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair))
    need(no_shows(c) == 0, "somebody absent counts in no_shows before the trip has started")
    # a mark goes with the place
    ok(c.dropout(t, d))
    need([m[0] for m in h41_marks(c, t)[0]] == [a.id, b.id], "someone who dropped out is still in the register")
    s, j = c.signup(t, d)
    need(s == 200 and isinstance(j, dict) and j.get("status") == "going", f"signing up again for a free place gave {s} {j}")
    want = ([(a.id, False, False), (b.id, True, False), (d.id, None, None)], (1, 3, 1))
    need(h41_marks(c, t) == want, f"after dropping out and signing up again the register is {h41_marks(c, t)}, not {want}")

    c.set_now(START + hours(5))
    need(no_shows(c) == 3, f"no_shows is {no_shows(c)}, not 3: a member with a guest, and a guest alone; "
                           "nobody of a cancelled trip")

    def same(club):
        need(h41_marks(club, t) == want, f"after export and import the register is {h41_marks(club, t)}")
        need(no_shows(club) == 3, "after export and import no_shows is not the same")
    h41_with_import(c, export(c), same)
    ok(h41_mark(c, t, present=[a]), 200)
    need(no_shows(c) == 1, f"after a mark was put right no_shows is {no_shows(c)}, not 1")

    def old(club):
        people, counts = h41_marks(club, 1)
        need(people and all(m[1] is None and m[2] is None for m in people) and counts[:2] == (0, 0) and no_shows(club) == 0,
             "somebody from an older export is marked")
    h41_with_import(c, old_export(), old)


# --------------------------------------------------------------------------- 45 joining note
H41_LABELS = ("When", "Meet", "Leader", "Room", "Sharing with", "Lift", "Meals")
H41_NOTE = {"joining_note_days": 3}
H41_DAWN = at(2027, 5, 3, 3)       # the notes' example: 3 May in Bishkek and London, 2 May in Roatan


def h41_notes(c, who, mark=()):
    return c.since(mark, who, "joining_note")


def h41_lines(text):
    """The note's own lines, as (label, rest), in the order they stand."""
    out = []
    for line in str(text).splitlines():
        for label in H41_LABELS:
            if line.strip().startswith(label + ":"):
                out.append((label, line.strip()[len(label) + 1:].strip()))
    return out


def h41_note(c, trip, who):
    s, j = c.call("GET", f"/trips/{trip}/note", None, who)
    need(s == 200 and isinstance(j, dict) and isinstance(j.get("text"), str),
         f"GET /trips/{{id}}/note for {who}, who is going, answered {s}, not 200 with a text")
    return j["text"]


def h41_same_lines(got, want, whose):
    """Sharing with is compared as a set of names, as its order is not laid down."""
    def norm(lines):
        return [(k, sorted(x.strip() for x in v.split(","))) if k == "Sharing with" else (k, v) for k, v in lines]
    need([k for k, _ in got] == [k for k, _ in want], f"{whose} has the lines {[k for k, _ in got]}, not {[k for k, _ in want]}")
    for (k, g), (_, w) in zip(norm(got), norm(want)):
        need(g == w, f"{whose} has '{k}: {g}', not '{k}: {w}'")


def h41_rooms(c, trip, *pairs):
    ok(c.call("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": n, "beds": b} for n, b in pairs]}, c.chair))


def h41_meal(c, trip, name, date=None):
    body = {"name": name, "kind": "dinner", "ingredients": [{"item": "rice", "per_person": 100, "unit": "g"}]}
    return ok(c.call("POST", f"/trips/{trip}/meals", dict(body, date=date) if date else body, c.chair), 201)["id"]


@check(45, "a", config=H41_NOTE, now=at(2027, 4, 20, 12))
def t45a_when_it_comes(c):
    """Day and hour where the member is, once for a trip, at once for a later place, never when cancelled."""
    bk, rt, ln, w, z = c.members("Bakyt Bek", "Rosa Ruiz", "Lena Lund", "Wanda Wren", "Zelda Zorn")
    h41_zone(c, bk, "Asia/Bishkek")
    h41_zone(c, rt, "America/Tegucigalpa")
    t = h41_new(c, places=3, starts=H41_DAWN, title="Dawn walk")
    c.fill(t, bk, rt, ln)
    h41_wait_list(c, t, w)
    off = h41_new(c, starts=H41_DAWN, title="Called off")
    c.fill(off, z)
    ok(c.call("POST", f"/trips/{off}/cancel", {}, c.chair))

    for who, due in ((rt, at(2027, 4, 29, 15)), (bk, at(2027, 4, 30, 3)), (ln, at(2027, 4, 30, 8))):
        c.set_now(due - minutes(2))
        c.quiet(2)
        need(not h41_notes(c, who), f"the joining_note to {who} came before {iso(due)}")
        c.set_now(due + minutes(1))
        need(c.wait(lambda: h41_notes(c, who)), f"{who} got no joining_note at {iso(due)}, 9 o'clock three days before there")
        need("Dawn walk" in str(h41_notes(c, who)[0].get("subject")), "the subject of the joining_note does not name the trip")
    c.quiet(2)
    need(not h41_notes(c, w), "someone only waiting got a joining_note")
    need(not h41_notes(c, z), "someone on a cancelled trip got a joining_note")
    # a place given after that time
    ok(c.dropout(t, rt))
    need(c.wait(lambda: h41_notes(c, w)), "someone given a place after the time got no joining_note")
    # the trip and a time zone move: nobody gets it again
    h41_patch(c, t, starts_at=iso(H41_DAWN + days(1)))
    h41_zone(c, bk, None)
    c.set_now(at(2027, 5, 2, 8, 1))
    need(c.wait(lambda: all(c.reminders(p) for p in (bk, ln, w))), "the reminder no longer comes two days before")
    c.quiet()
    for who in (bk, rt, ln, w):
        need(len(h41_notes(c, who)) == 1, f"{who} got {len(h41_notes(c, who))} joining_note mails for one trip, not one")


@check(45, "b", tags=("wording",), config=H41_NOTE, now=at(2027, 4, 20, 12))
def t45b_what_it_says(c):
    """Every line in its order, names in the short form (ticket 06), times in the member's zone (ticket 01)."""
    a, b, l, e, v = c.members("Anouk Ashby", "Bertil Brook", "Lena Lund", "Edda Eck", "Vera Vale")
    h41_zone(c, a, "Asia/Bishkek")
    t = h41_new(c, places=6, starts=at(2027, 5, 3, 8), title="Ridge weekend", meeting_point="Car park by the church")
    c.fill(t, a, b, l)
    h41_rooms(c, t, ("Loft", 3))
    ok(c.signup(t, v, bed=False))
    c.fill(t, e)
    need(h41_lines(h41_note(c, t, a)), "the note has none of its lines")
    ok(c.call("PUT", f"/trips/{t}/leader", {"member_id": l.id}, c.chair), 200)
    car = ok(c.call("POST", f"/trips/{t}/cars", {"seats": 3, "from": "the station",
                                               "leaves_at": iso(at(2027, 5, 3, 5, 30))}, b), 201)["id"]
    ok(c.call("POST", f"/trips/{t}/cars/{car}/ride", {}, a), 200)
    h41_meal(c, t, "Soup")
    porridge = h41_meal(c, t, "Porridge", "2027-05-04")
    h41_meal(c, t, "Chilli", "2027-05-03")
    ok(c.call("POST", f"/trips/{t}/meals/{porridge}/attendance", {"eating": False}, a))
    bare = h41_new(c, places=3, starts=at(2027, 5, 3, 8), title="Bare walk")
    c.fill(bare, a)

    when = ("When", "Monday 3 May 2027 at 14:00 (Asia/Bishkek)")
    meet, leader = ("Meet", "Car park by the church"), ("Leader", h41_short(l.name))
    want = [when, meet, leader, ("Room", "Loft"), ("Sharing with", f"{h41_short(b.name)}, {h41_short(l.name)}"),
            ("Lift", f"{h41_short(b.name)} from the station at Monday 3 May 2027 at 11:30 (Asia/Bishkek)"),
            ("Meals", "Chilli, Soup")]
    c.set_now(at(2027, 4, 30, 8, 1))
    need(c.wait(lambda: len(h41_notes(c, a)) == 2 and h41_notes(c, v)), "the joining_note mails did not come")
    mail = {name: [m for m in h41_notes(c, a) if name in str(m.get("subject"))] for name in ("Ridge weekend", "Bare walk")}
    need(all(len(m) == 1 for m in mail.values()), "the subjects of the joining_note mails do not name the trips")
    h41_same_lines(h41_lines(mail["Ridge weekend"][0].get("body")), want, "the note of someone with a room and a lift")
    h41_same_lines(h41_lines(h41_note(c, t, a)), want, "GET /trips/{id}/note")
    h41_same_lines(h41_lines(mail["Bare walk"][0].get("body")),
                   [when, ("Meet", "to be told"), ("Leader", "none"), ("Room", "not known yet"), ("Meals", "none")],
                   "the note for a trip with nothing set")

    rest = [("Meet", meet[1]), leader]
    meals = ("Meals", "Chilli, Porridge, Soup")
    for who, more in ((b, [("Room", "Loft"), ("Sharing with", f"{h41_short(a.name)}, {h41_short(l.name)}"),
                           ("Lift", "you are driving"), meals]),
                      (v, [("Room", "no bed needed"), meals]), (e, [("Room", "not known yet"), meals])):
        got = h41_lines(h41_note(c, t, who))
        need(got and got[0][0] == "When" and "3 May 2027 at 09:00" in got[0][1],
             f"the note of {who}, with no time zone, does not begin with the time in the club's zone: {got[:1]}")
        h41_same_lines(got[1:], rest + more, f"the note of {who}")


@check(45, "c", tags=("export",), start=False, now=at(2027, 4, 20, 12))
def t45c_setting_who_reads_export(c):
    """The setting and its bad values, who may read the note, and who has had it after an import."""
    path = c.data / "config.json"
    for bad in (0, 15, "3", 2.5):
        path.write_text(json.dumps({"joining_note_days": bad}))
        need(not c.start(wait=10), f"the server started with joining_note_days {bad!r}")
        out = c.output().strip()
        need(out and "Traceback" not in out and len(out.splitlines()) == 1,
             f"joining_note_days {bad!r} did not stop the server with one plain line")
    path.write_text(json.dumps({"joining_note_days": None}))
    c.up()
    rt, ln, w, x = c.members("Rosa Ruiz", "Lena Lund", "Wanda Wren", "Xavier Xu")
    h41_zone(c, rt, "America/Tegucigalpa")
    first = h41_new(c, places=1, starts=at(2027, 4, 24, 8), title="Early walk")
    c.fill(first, ln)
    h41_wait_list(c, first, w)
    c.set_now(at(2027, 4, 22, 12))
    need(h41_lines(h41_note(c, first, ln)), "without the setting GET /trips/{id}/note has none of the note's lines")
    for who in (w, x, c.chair):
        refused(c.call("GET", f"/trips/{first}/note", None, who), 403)
    need(c.call("GET", "/trips/99999/note", None, ln)[0] == 404, "the note of a trip that does not exist did not answer 404")
    c.quiet(2)
    need(not c.since((), kind="joining_note"), "a joining_note went out with the setting null")

    c.set_now(at(2027, 4, 26, 12))
    path.write_text(json.dumps(H41_NOTE))
    c.restart()
    t = h41_new(c, places=3, starts=H41_DAWN, title="Dawn walk")
    c.fill(t, rt, ln)
    c.set_now(at(2027, 4, 29, 15, 1))
    need(c.wait(lambda: h41_notes(c, rt)), "the first of the two got no joining_note at their hour")
    c.quiet(1)

    def again(d):
        d.set_now(at(2027, 4, 30, 8, 1))
        need(d.wait(lambda: h41_notes(d, ln)), "a club started from the export did not send the note that was still to come")
        d.quiet(2)
        need(not h41_notes(d, rt), "a club started from the export sent somebody the note twice")
    h41_with_import(c, export(c), again, config=H41_NOTE)
    h41_with_import(c, old_export(), lambda d: d.view(1), config=H41_NOTE)


def h41_held_trip(c):
    """Three going, with rooms set while the plan is held, so that nobody was ever told a room."""
    a, b, n = c.members("Anouk Ashby", "Bertil Brook", "Nina North")
    t = h41_new(c, places=3, starts=at(2027, 5, 3, 8), title="Hut weekend")
    c.fill(t, a, b, n)
    ok(c.call("POST", f"/trips/{t}/cabins/hold", {}, c.chair), 200)
    h41_rooms(c, t, ("Skylark", 3))
    return t, (a, b, n)


@check(45, "r", config=H41_NOTE, now=at(2027, 4, 20, 12))
def t45r_held_rooms_stay_secret(c):
    """Ticket 03: while the plan is held a member sees no room, so the note does not tell it either."""
    t, people = h41_held_trip(c)
    c.set_now(at(2027, 4, 30, 8, 1))
    for who in people:
        need(c.wait(lambda: h41_notes(c, who)), f"{who} got no joining_note at the hour")
        m = h41_notes(c, who)[0]
        for text, where in ((m.get("body"), "the joining_note"), (h41_note(c, t, who), "GET /trips/{id}/note")):
            lines = h41_lines(text)
            need(("Room", "not known yet") in lines, f"with the rooms held {where} does not say 'Room: not known yet'")
            need("Sharing with" not in [k for k, _ in lines], f"with the rooms held {where} says who shares the room")
            need("Skylark" not in str(text), f"with the rooms held {where} has the room's name")
        need("Skylark" not in str(m.get("subject")), "with the rooms held the joining_note has the room's name in its subject")
        cab = ok(c.call("GET", f"/trips/{t}/cabins", None, who), 200)
        need(cab.get("room") is None and cab.get("held") is True, "while the plan is held a member sees their room")
    need(not c.since((), kind="room"), "a room mail went out while the plan was held")


@check(45, "s", config=H41_NOTE, now=at(2027, 4, 20, 12))
def t45s_room_mail_on_release(c):
    """Ticket 03: on release each person never told a room gets one mail of kind room, note or no note."""
    t, people = h41_held_trip(c)
    c.set_now(at(2027, 4, 30, 8, 1))
    need(c.wait(lambda: all(h41_notes(c, who) for who in people)), "the joining_note mails did not come at the hour")
    mark = c.mark()
    ok(c.call("POST", f"/trips/{t}/cabins/release", {}, c.chair), 200)
    need(c.wait(lambda: all(c.since(mark, who, "room") for who in people)),
         "on release somebody who was never told their room got no mail of kind room")
    c.quiet()
    for who in people:
        got = [m for m in c.since(mark, who) if m.get("kind") in ("room", "roomchanged")]
        need([m.get("kind") for m in got] == ["room"], f"on release {who} got {[m.get('kind') for m in got]}, not one room mail")
        need("Skylark" in h41_text(got[0]), "the room mail on release does not name the room")
