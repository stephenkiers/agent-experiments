"""Places and the waiting list: the club's booking rules.

* First come, first served. A guest takes a place and never waits alone.
* A freed place goes to the first person waiting whose party fits; anyone passed
  over keeps their spot.
* In the last `late_window_hours` nothing is handed out automatically: everyone
  waiting is told, and the first to accept gets it.
* Nobody is ever taken off a trip because places were reduced.

Every function here runs inside the caller's transaction.
"""
import datetime as dt
import json

from . import auditlog, clock, notify
from .errors import Refused


def rows(app, trip_id, status=None):
    sql = ("SELECT b.*, m.name, m.phone, m.erased FROM bookings b "
           "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ?")
    args = [trip_id]
    if status:
        sql += " AND b.status = ?"
        args.append(status)
    return app.db.all(sql + " ORDER BY b.id", *args)


def find(app, trip_id, member_id):
    return app.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                      trip_id, member_id)


def party(row):
    return 1 + len(json.loads(row["guests"]))


def places_taken(app, trip_id):
    return sum(party(row) for row in rows(app, trip_id, "going"))


def free_places(app, trip):
    """Negative when a trip is over-full."""
    return trip["places"] - places_taken(app, trip["id"])


def started(app, trip):
    return app.clock.now() >= clock.parse(trip["starts_at"])


def in_late_window(app, trip):
    window = dt.timedelta(hours=app.config.late_window_hours)
    return app.clock.now() >= clock.parse(trip["starts_at"]) - window


def check_open(app, trip):
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if started(app, trip):
        raise Refused("This trip has already started.")


def status(app, trip, member_id):
    row = find(app, trip["id"], member_id)
    if row is None:
        return {"status": "not_signed_up"}
    result = {"status": row["status"]}
    if row["status"] == "waiting":
        queue = [r["member_id"] for r in rows(app, trip["id"], "waiting")]
        result["position"] = queue.index(member_id) + 1
        if (not trip["cancelled"] and not started(app, trip) and in_late_window(app, trip)
                and free_places(app, trip) >= party(row)):
            result["can_accept"] = True
    guests = json.loads(row["guests"])
    if guests:
        result["guest_name"] = guests[0]
        result["guest_names"] = guests
    return result


def requested_guests(app, data):
    """The guest list asked for, or None if the request does not mention guests.

    `guest_name` is the usual form; `guest_names` (a list) is for a club that
    raises guests_per_member above one. A blank name means "no guest".
    """
    if data.get("guest_names") is not None:
        names = data["guest_names"]
    elif data.get("guest_name") is not None:
        names = [data["guest_name"]]
    else:
        return None
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise Refused("A guest's name must be text.", 400)
    names = [" ".join(n.split()) for n in names if n.strip()]
    if any(len(n) > 100 for n in names):
        raise Refused("That guest name is too long.", 400)
    limit = app.config.guests_per_member
    if len(names) > limit:
        raise Refused(f"A member may bring at most {limit} guest(s) on a trip.", 400)
    return names


def _on_behalf(actor, member):
    return "\nAn organiser did this for you." if actor["id"] != member["id"] else ""


def _delete(app, row):
    # A reminder still unsent is about to be discarded, so it does not count as
    # sent: someone who signs up again should get one.
    app.db.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND EXISTS "
               "(SELECT 1 FROM mail WHERE kind = 'reminder' AND trip_id = ? AND member_id = ?)",
               *[row["trip_id"], row["member_id"]] * 2)
    app.db.run("DELETE FROM bookings WHERE id = ?", row["id"])


def sign_up(app, actor, trip, member, data):
    """Join a trip, or change the guest on an existing booking."""
    check_open(app, trip)
    guests = requested_guests(app, data)
    row = find(app, trip["id"], member["id"])
    if row is None:
        _new_booking(app, actor, trip, member, guests or [])
    elif guests is not None and guests != json.loads(row["guests"]):
        _change_guests(app, actor, trip, member, row, guests)
    notify.queue_due_reminders(app)
    return status(app, trip, member["id"])


def _new_booking(app, actor, trip, member, guests):
    late = in_late_window(app, trip)
    # Late on, a free place belongs to those already waiting until one accepts.
    gets_place = (free_places(app, trip) >= 1 + len(guests)
                  and not (late and rows(app, trip["id"], "waiting")))
    app.db.insert("bookings", trip_id=trip["id"], member_id=member["id"],
                  status="going" if gets_place else "waiting", guests=json.dumps(guests))
    result = status(app, trip, member["id"])
    auditlog.record(app, actor, "signed_up", trip["id"], member["id"],
                    status=result["status"], guests=len(guests))
    note = _on_behalf(actor, member)
    if result.get("can_accept"):
        note += "\nThere is a free place now: log in and accept it if you want it."
    notify.to_member(app, "signup_" + result["status"], trip, member["id"], guests,
                     note=note + "\n\n" + notify.how_to_drop_out(app),
                     position=result.get("position", ""))


def _change_guests(app, actor, trip, member, row, guests):
    free_before = free_places(app, trip)
    extra = len(guests) - len(json.loads(row["guests"]))
    if row["status"] == "going" and extra > 0:
        kept_for_waiting = in_late_window(app, trip) and rows(app, trip["id"], "waiting")
        if free_before < extra or kept_for_waiting:
            raise Refused("There is no free place for your guest. Your booking has not changed.")
    app.db.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(guests), row["id"])
    auditlog.record(app, actor, "guests_changed", trip["id"], member["id"], guests=len(guests))
    current = status(app, trip, member["id"])
    line = ("You have a place." if current["status"] == "going"
            else f"You are number {current['position']} on the waiting list.")
    if not guests:
        line += " You are not bringing a guest."
    notify.to_member(app, "booking_changed", trip, member["id"], guests,
                     status_line=line, note=_on_behalf(actor, member))
    if row["status"] == "going" and extra < 0:
        notify.late_change(app, trip, member["id"], "is no longer bringing a guest on")
    settle(app, trip, free_before)


def drop_out(app, actor, trip, member):
    """Leave a trip or its waiting list. Doing it twice is not an error."""
    check_open(app, trip)
    row = find(app, trip["id"], member["id"])
    if row is not None:
        free_before = free_places(app, trip)
        _delete(app, row)
        auditlog.record(app, actor, "dropped_out", trip["id"], member["id"], was=row["status"])
        notify.to_member(app, "dropped_out", trip, member["id"], note=_on_behalf(actor, member))
        if row["status"] == "going":
            notify.late_change(app, trip, member["id"], "has dropped out of")
        settle(app, trip, free_before)
        notify.queue_due_reminders(app)
    return status(app, trip, member["id"])


def accept(app, actor, trip, member):
    """Take a place offered to the waiting list."""
    check_open(app, trip)
    row = find(app, trip["id"], member["id"])
    if row is None:
        raise Refused("You are not on the waiting list for this trip.")
    if row["status"] == "waiting":
        if free_places(app, trip) < party(row):
            message = ("Sorry, there is not room for you and your guest." if party(row) > 1
                       else "Sorry, that place has gone.")
            raise Refused(message + " You are still on the waiting list.",
                          booking=status(app, trip, member["id"]))
        _give_place(app, actor, trip, row, "accepted_place")
        notify.to_member(app, "signup_going", trip, member["id"], json.loads(row["guests"]),
                         note=_on_behalf(actor, member) + "\n\n" + notify.how_to_drop_out(app))
        notify.late_change(app, trip, member["id"], "has accepted a free place on")
        notify.queue_due_reminders(app)
    return status(app, trip, member["id"])


def _give_place(app, actor, trip, row, action):
    app.db.run("UPDATE bookings SET status = 'going' WHERE id = ?", row["id"])
    auditlog.record(app, actor, action, trip["id"], row["member_id"])


def settle(app, trip, free_before=None):
    """Deal with free places after a change.

    `free_before` is the number free before the change; late on, the waiting
    list is told only when that number has gone up.
    """
    if trip["cancelled"] or started(app, trip):
        return
    if in_late_window(app, trip):
        free = free_places(app, trip)
        if free_before is not None and free > max(free_before, 0):
            for row in rows(app, trip["id"], "waiting"):
                guests = json.loads(row["guests"])
                notify.to_member(
                    app, "place_offer", trip, row["member_id"], guests,
                    guest_line="\nYou can accept only if there is room for your guest too."
                    if guests else "")
        return
    while True:
        free = free_places(app, trip)
        row = next((r for r in rows(app, trip["id"], "waiting") if party(r) <= free), None)
        if row is None:
            return
        _give_place(app, None, trip, row, "moved_up")
        notify.to_member(app, "promoted", trip, row["member_id"], json.loads(row["guests"]))
        notify.late_change(app, trip, row["member_id"], "has moved up from the waiting list on")


def release_all(app, member_id):
    """Free a removed member's places on trips that have not started."""
    trips = app.db.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND t.starts_at > ?", member_id, clock.iso(app.clock.now()))
    for trip in trips:
        row = find(app, trip["id"], member_id)
        free_before = free_places(app, trip)
        _delete(app, row)
        if row["status"] == "going" and not trip["cancelled"]:
            notify.late_change(app, trip, member_id, "is no longer a member and has come off")
        settle(app, trip, free_before)
    notify.queue_due_reminders(app)


def anonymise_guests(app, member_id):
    for row in app.db.all("SELECT * FROM bookings WHERE member_id = ?", member_id):
        names = ["Former member's guest"] * len(json.loads(row["guests"]))
        app.db.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(names), row["id"])
