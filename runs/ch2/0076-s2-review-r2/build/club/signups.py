"""Sign-ups, drop-outs and the waiting list.

The rules:
- Nobody is given a place when the trip is full.
- Until the late window, a free place goes to the first person waiting.
- In the late window (the last `late_window_hours`), everyone waiting is told,
  and the first to accept gets it. Organisers do not choose.
- Reducing a trip's places never takes a place away from anyone. The trip is
  over-full until enough people drop out.
"""
from . import audit, emails, fields, roster
from .errors import Refused

HOUR = 3600


def _starts_within(tx, trip, hours):
    return trip["starts_at"] - tx.now <= hours * HOUR


def _give_place(tx, trip_id, member_id):
    tx.run("UPDATE signups SET status = 'going', seq = ? WHERE trip_id = ? AND member_id = ?",
           roster.next_seq(tx, trip_id), trip_id, member_id)


def fill_places(tx, trip_id, free_before):
    """Deal with free places after a change. `free_before` is how many there
    were beforehand. Returns (people promoted, people offered the place)."""
    trip = roster.find_trip(tx, trip_id)
    free = roster.free_places(tx, trip)
    queue = roster.people(tx, trip_id, "waiting")
    if trip["cancelled"] or trip["starts_at"] <= tx.now or free <= 0 or not queue:
        return [], []
    if _starts_within(tx, trip, tx.config.late_window_hours):
        if free <= max(free_before, 0):
            return [], []  # nothing new has come free
        for member in queue:
            emails.offer(tx, member, trip)
        return [], queue
    for member in queue[:free]:
        _give_place(tx, trip_id, member["id"])
        emails.promoted(tx, member, trip)
    return queue[:free], []


def _add(tx, trip, member, by_organiser=False):
    current = roster.status_of(tx, trip["id"], member["id"])
    if current:
        return current  # a repeated tap must not cost a second place
    # Nobody joins straight away ahead of people who are already waiting.
    free = roster.free_places(tx, trip) > 0
    status = "going" if free and not roster.count(tx, trip["id"], "waiting") else "waiting"
    tx.run("INSERT INTO signups (trip_id, member_id, status, seq) VALUES (?, ?, ?, ?)",
           trip["id"], member["id"], status, roster.next_seq(tx, trip["id"]))
    result = roster.status_of(tx, trip["id"], member["id"])
    if status == "going":
        emails.going(tx, member, trip, by_organiser)
    else:
        emails.waiting(tx, member, trip, result["position"], by_organiser)
        if free:  # there is an offer open, and they are now among those waiting
            emails.offer(tx, member, trip)
    return result


def _withdraw(tx, trip, member):
    """Take someone off a trip, pass their place on, and tell organisers if it
    is late. The caller emails the member."""
    status = roster.status_of(tx, trip["id"], member["id"])["status"]
    free_before = roster.free_places(tx, trip)
    tx.run("DELETE FROM signups WHERE trip_id = ? AND member_id = ?", trip["id"], member["id"])
    promoted, offered = fill_places(tx, trip["id"], free_before)

    notice = max(tx.config.dropout_notice_hours, tx.config.late_window_hours)
    if status != "going" or trip["cancelled"] or not _starts_within(tx, trip, notice):
        return
    if promoted:
        outcome = f"The place has gone to {', '.join(m['name'] for m in promoted)}."
    elif offered:
        outcome = (f"The {len(offered)} on the waiting list have been told. "
                   "The first to accept gets the place.")
    elif roster.free_places(tx, trip) > 0:
        outcome = "Nobody is waiting, so the place is free."
    else:
        outcome = "The trip is still full, so nobody has taken the place."
    for organiser in roster.organisers(tx):
        if organiser["id"] != member["id"]:
            emails.late_dropout(tx, organiser, trip, member, outcome)


# --- What members can do ----------------------------------------------------

def sign_up(tx, user, body, trip_id):
    return 200, _add(tx, roster.open_trip(tx, trip_id), user)


def drop_out(tx, user, body, trip_id):
    trip = roster.open_trip(tx, trip_id)
    if not roster.status_of(tx, trip_id, user["id"]):
        raise Refused(409, "you are not signed up for this trip")
    emails.dropped_out(tx, user, trip)
    _withdraw(tx, trip, user)
    return 200, {}


def accept(tx, user, body, trip_id):
    """Take a free place from the waiting list."""
    trip = roster.open_trip(tx, trip_id)
    current = roster.status_of(tx, trip_id, user["id"])
    if not current:
        raise Refused(409, "you are not on the waiting list for this trip")
    if current["status"] == "going":
        return 200, current
    if roster.free_places(tx, trip) <= 0:
        raise Refused(409, "there is no free place; you are still on the waiting list")
    _give_place(tx, trip_id, user["id"])
    emails.promoted(tx, user, trip)
    if _starts_within(tx, trip, max(tx.config.dropout_notice_hours, tx.config.late_window_hours)):
        for organiser in roster.organisers(tx):
            if organiser["id"] != user["id"]:
                emails.late_accept(tx, organiser, trip, user)
    return 200, {"status": "going"}


# --- What organisers can do for members -------------------------------------

def add_member_to_trip(tx, user, body, trip_id):
    trip = roster.open_trip(tx, trip_id)
    fields.only(body, "member_id")
    member = roster.current_member(tx, fields.whole_number(body, "member_id", 10**15))
    already = roster.status_of(tx, trip_id, member["id"])
    result = _add(tx, trip, member, by_organiser=True)
    if not already:
        audit.record(tx, user, "signup_added", member["id"], trip_id, **result)
    return 200, result


def remove_member_from_trip(tx, user, body, trip_id, member_id):
    trip = roster.open_trip(tx, trip_id)
    member = roster.current_member(tx, member_id)
    if not roster.status_of(tx, trip_id, member_id):
        raise Refused(409, "that member is not signed up for this trip")
    emails.taken_off(tx, member, trip)
    _withdraw(tx, trip, member)
    audit.record(tx, user, "signup_removed", member_id, trip_id)
    return 200, {}


def withdraw_from_coming_trips(tx, member):
    """For someone leaving the club. Trips already held keep their record."""
    rows = tx.all("SELECT t.* FROM signups s JOIN trips t ON t.id = s.trip_id "
                  "WHERE s.member_id = ? AND t.starts_at > ?", member["id"], tx.now)
    for trip in rows:
        _withdraw(tx, trip, member)
