"""Who gets a place, and when people are told.  All the timed rules live here.

Outside the late window a free place goes to the first person waiting whose
party fits.  If only pairs are waiting for a single place, it is held for each
in turn.  Inside the late window nothing is handed out: everyone waiting is told
and the first to accept gets it.
"""
import datetime as dt

from . import mail
from .clock import local_text

HOUR = 3600


def started(op, trip):
    return op.now >= trip["starts_at"]


def is_open(op, trip):
    return not trip["cancelled"] and not started(op, trip)


def late_from(op, trip):
    return trip["starts_at"] - op.config.late_window_hours * HOUR


def is_late(op, trip):
    return op.now >= late_from(op, trip)


def party(booking):
    return 2 if booking["guest_name"] else 1


def taken(op, trip_id):
    return op.one("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) AS n FROM bookings"
                  " WHERE trip_id=? AND status='going'", trip_id)["n"]


def free_places(op, trip):
    """Negative if the trip has been made smaller than the number going."""
    return trip["places"] - taken(op, trip["id"])


def booking_of(op, trip_id, member_id):
    return op.one("SELECT * FROM bookings WHERE trip_id=? AND member_id=?", trip_id, member_id)


def bookings(op, trip_id, status):
    return op.all("SELECT b.*, m.name, m.phone FROM bookings b JOIN members m ON m.id=b.member_id"
                  " WHERE b.trip_id=? AND b.status=? ORDER BY b.seq", trip_id, status)


def position(op, booking):
    return op.one("SELECT COUNT(*) AS n FROM bookings WHERE trip_id=? AND status='waiting'"
                  " AND seq<=?", booking["trip_id"], booking["seq"])["n"]


def offer_deadline(op, trip, booking):
    """A held place never outlasts the start of the late window."""
    return min(booking["offer_until"], late_from(op, trip))


def set_going(op, trip_id, member_id, keep_guest=True):
    op.run("UPDATE bookings SET status='going', offer_until=NULL, passed=0,"
           " guest_name=CASE WHEN ? THEN guest_name END WHERE trip_id=? AND member_id=?",
           keep_guest, trip_id, member_id)


def party_note(booking):
    if booking["guest_name"]:
        return f"You and your guest {booking['guest_name']} are both going."
    return ""


def settle(op, trip_id, quiet=None):
    """Bring a trip's places up to date.  Safe to call at any time, any number of times.

    `quiet` is a member who is about to be sent their own confirmation, so does
    not also need to be told that they have moved up.
    """
    trip = op.one("SELECT * FROM trips WHERE id=?", trip_id)
    if not is_open(op, trip):
        op.run("UPDATE bookings SET offer_until=NULL WHERE trip_id=?", trip_id)
    elif is_late(op, trip):
        _announce_late_places(op, trip)
    else:
        if trip["announced_free"]:
            op.run("UPDATE trips SET announced_free=0 WHERE id=?", trip_id)
        _hand_out(op, trip, quiet)


def _announce_late_places(op, trip):
    op.run("UPDATE bookings SET offer_until=NULL, passed=0 WHERE trip_id=?", trip["id"])
    free = max(free_places(op, trip), 0)
    if free > trip["announced_free"]:
        for booking in bookings(op, trip["id"], "waiting"):
            note = ""
            if party(booking) > free:
                note = ("You need two free places for you and your guest. You can accept "
                        "when there are two, or accept now and come without your guest.")
            mail.queue(op, "free_place", booking["member_id"], trip, note=note)
    if free != trip["announced_free"]:
        op.run("UPDATE trips SET announced_free=? WHERE id=?", free, trip["id"])


def _hand_out(op, trip, quiet):
    trip_id = trip["id"]
    for booking in op.all("SELECT * FROM bookings WHERE trip_id=? AND offer_until<=?",
                          trip_id, op.now):
        op.run("UPDATE bookings SET offer_until=NULL, passed=1 WHERE trip_id=? AND member_id=?",
               trip_id, booking["member_id"])
        op.log(None, "offer_lapsed", trip_id, booking["member_id"])

    while True:
        free = free_places(op, trip)
        if free <= 0:
            # The place has been used, so the next one to come free is a new one.
            op.run("UPDATE bookings SET offer_until=NULL, passed=0 WHERE trip_id=?", trip_id)
            return
        waiting = bookings(op, trip_id, "waiting")
        holder = next((b for b in waiting if b["offer_until"] is not None), None)
        if holder is not None:
            if party(holder) > free:
                return                     # the single place stays held for them
            chosen = holder
        else:
            chosen = next((b for b in waiting if party(b) <= free), None)
        if chosen is not None:
            _promote(op, trip, chosen, quiet)
            continue
        # Only pairs are left and there is one place.
        chosen = next((b for b in waiting if not b["passed"]), None)
        if chosen is not None:
            _offer(op, trip, chosen)
        return


def _promote(op, trip, booking, quiet):
    set_going(op, trip["id"], booking["member_id"])
    op.log(None, "given_place", trip["id"], booking["member_id"])
    if booking["member_id"] != quiet:
        mail.queue(op, "promoted", booking["member_id"], trip, note=party_note(booking))


def _offer(op, trip, booking):
    until = op.now + op.config.claim_hours * HOUR
    op.run("UPDATE bookings SET offer_until=? WHERE trip_id=? AND member_id=?",
           until, trip["id"], booking["member_id"])
    deadline = local_text(min(until, late_from(op, trip)), op.config.zone)
    op.log(None, "place_offered", trip["id"], booking["member_id"], f"held until {deadline}")
    mail.queue(op, "offer", booking["member_id"], trip, deadline=deadline)


def reminder_time(op, trip):
    zone = op.config.zone
    day = dt.datetime.fromtimestamp(trip["starts_at"], zone).date()
    day -= dt.timedelta(days=op.config.reminder_days)
    return dt.datetime.combine(day, dt.time(op.config.reminder_hour), zone).timestamp()


def send_reminders(op, trip_id):
    """Remind everyone with a place who is due one and has not had it for this date."""
    trip = op.one("SELECT * FROM trips WHERE id=?", trip_id)
    if not is_open(op, trip) or op.now < reminder_time(op, trip):
        return
    due = op.all("SELECT * FROM bookings b WHERE trip_id=? AND status='going' AND NOT EXISTS"
                 " (SELECT 1 FROM reminders r WHERE r.trip_id=b.trip_id"
                 "  AND r.member_id=b.member_id AND r.version=?) ORDER BY seq",
                 trip_id, trip["version"])
    for booking in due:
        op.run("INSERT INTO reminders (trip_id, member_id, version) VALUES (?,?,?)",
               trip_id, booking["member_id"], trip["version"])
        mail.queue(op, "reminder", booking["member_id"], trip, note=party_note(booking))


def refresh(op, trip_id, quiet=None):
    """Run after anything changes a trip."""
    settle(op, trip_id, quiet)
    send_reminders(op, trip_id)


def tick(op):
    """Do whatever the clock says is due."""
    for row in op.all("SELECT id FROM trips WHERE cancelled=0 AND starts_at>?", op.now):
        refresh(op, row["id"])


def tell_contacts(op, kind, trip, actor_id, member_id, note=""):
    """Email the trip's contacts about late news, other than whoever caused it."""
    name = op.one("SELECT name FROM members WHERE id=?", member_id)["name"]
    for row in op.all("SELECT member_id FROM contacts WHERE trip_id=? AND member_id<>?",
                      trip["id"], actor_id):
        mail.queue(op, kind, row["member_id"], trip, member=name, note=note)
