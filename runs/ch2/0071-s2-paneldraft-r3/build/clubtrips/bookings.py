"""Who is going and who is waiting: the club's rules about places.

The one rule everything hangs on: more than `late_window_hours` before a trip, nobody on
the waiting list is left waiting while there is room for them (`fill_free_places`). Inside
that window a free place is offered to those waiting, and the first to accept gets it.
A member and their guest always go, or wait, together.
"""
import json
from dataclasses import dataclass

from .clock import HOUR, iso
from .errors import Refused


@dataclass
class Booking:
    id: int
    trip_id: int
    member_id: int
    status: str
    guests: list
    name: str
    email: str
    phone: str

    @property
    def size(self):
        return 1 + len(self.guests)


def for_trip(tx, trip_id):
    """All bookings on a trip, in the order people joined."""
    rows = tx.all("SELECT b.*, m.name, m.email, m.phone FROM bookings b JOIN members m ON m.id = b.member_id"
                  " WHERE b.trip_id = ? ORDER BY b.id", trip_id)
    return [Booking(r["id"], r["trip_id"], r["member_id"], r["status"], json.loads(r["guests"]),
                    r["name"], r["email"], r["phone"]) for r in rows]


def position(everyone, booking):
    return 1 + sum(1 for b in everyone if b.status == "waiting" and b.id < booking.id)


def _free(trip, everyone):
    """Places nobody has. Never negative, even when a trip is over-full."""
    return max(0, trip["places"] - sum(b.size for b in everyone if b.status == "going"))


def _someone_waiting_fits(everyone, free, besides=None):
    return any(b.status == "waiting" and b.size <= free and b.member_id != besides for b in everyone)


def _in_late_window(tx, trip):
    return trip["starts_at"] - tx.now <= tx.config["late_window_hours"] * HOUR


def _is_open(tx, trip):
    return not trip["cancelled"] and trip["starts_at"] > tx.now


def _require_open(tx, trip):
    if trip["starts_at"] <= tx.now:
        raise Refused("This trip has started, so sign-ups and drop-outs are closed.")
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")


# Emails

def _reply_to(tx, trip_id):
    rows = tx.all("SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
                  " WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip_id)
    return [r[0] for r in rows] or [tx.config["club_contact"]]


def _send(tx, kind, trip, booking, **values):
    """An email about a trip to the member who holds (or held) `booking`."""
    guests = f"\n\nGuest with you: {', '.join(booking.guests)}." if booking.guests else ""
    values = {"guest_line": guests, **values}
    tx.mail(kind, booking.email, _reply_to(tx, trip["id"]), name=booking.name, title=trip["title"],
            when=tx.clock.long(trip["starts_at"]), trip_id=trip["id"], **values)


def _alert_contacts(tx, trip, headline, news, about=None):
    contacts = tx.all("SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id"
                      " WHERE c.trip_id = ? AND m.active = 1", trip["id"])
    for contact in contacts:
        if contact["id"] != about:  # they get their own email
            tx.mail("organiser_alert", contact["email"], _reply_to(tx, trip["id"]), name=contact["name"],
                    title=trip["title"], when=tx.clock.long(trip["starts_at"]), trip_id=trip["id"],
                    headline=headline, news=news)


def tell_everyone(tx, trip, kind, **values):
    for booking in for_trip(tx, trip["id"]):
        _send(tx, kind, trip, booking, **values)


def _by_line(actor, member_id):
    return "This confirms that" if actor["id"] == member_id else "An organiser has made a change for you:"


# Moving people up

def _give_place(tx, trip, booking):
    tx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking.id)
    booking.status = "going"


def _offer(tx, trip, waiting):
    for booking in waiting:
        _send(tx, "offer", trip, booking)
    if waiting:
        names = ", ".join(b.name for b in waiting)
        _alert_contacts(tx, trip, "a late place is free",
                        f"A free place has been offered to those waiting: {names}.")


def fill_free_places(tx, trip, announce=False):
    """Call after anything that might have made room.

    `announce` says room has just appeared, so those waiting should hear of it if it is late.
    """
    if not _is_open(tx, trip):
        return
    everyone = for_trip(tx, trip["id"])
    free = _free(trip, everyone)
    waiting = [b for b in everyone if b.status == "waiting"]
    if _in_late_window(tx, trip):
        if announce:
            _offer(tx, trip, [b for b in waiting if b.size <= free])
        return
    for booking in waiting:  # first come, first served; a pair that doesn't fit keeps its spot
        if booking.size <= free:
            _give_place(tx, trip, booking)
            free -= booking.size
            tx.log(None, "moved_up", trip["id"], booking.member_id)
            _send(tx, "moved_up", trip, booking)
            _alert_contacts(tx, trip, "someone has moved up",
                            f"{booking.name} has moved up from the waiting list.", booking.member_id)


# What members (or organisers for them) do

def _status(everyone, booking):
    if booking.status == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(everyone, booking)}


def _find(everyone, member_id):
    return next((b for b in everyone if b.member_id == member_id), None)


def sign_up(tx, actor, member, trip, guest_name):
    """Join a trip, or add a guest to an existing booking."""
    _require_open(tx, trip)
    limit = tx.config["guests_per_member"]
    if guest_name and not limit:
        raise Refused("Guests can't be brought on club trips.")
    everyone = for_trip(tx, trip["id"])
    booking = _find(everyone, member["id"])
    if booking:
        if guest_name and guest_name.casefold() not in (g.casefold() for g in booking.guests):
            _add_guest(tx, actor, trip, everyone, booking, guest_name)
        return _status(everyone, booking)

    guests = [guest_name] if guest_name else []
    free = _free(trip, everyone)
    status = "going" if 1 + len(guests) <= free and not _someone_waiting_fits(everyone, free) else "waiting"
    tx.run("INSERT INTO bookings (trip_id, member_id, status, guests) VALUES (?,?,?,?)",
           trip["id"], member["id"], status, json.dumps(guests))
    everyone = for_trip(tx, trip["id"])
    booking = _find(everyone, member["id"])
    result = _status(everyone, booking)
    tx.log(actor, "signed_up", trip["id"], member["id"],
           status + (f", with guest {guest_name}" if guest_name else ""))
    offered = _in_late_window(tx, trip) and booking.size <= free
    _send(tx, status, trip, booking, by_line=_by_line(actor, member["id"]),
          position=result.get("position", ""),
          offer_line="\nThere is a free place now: log in and accept it before someone else does." if offered else "")
    return result


def _add_guest(tx, actor, trip, everyone, booking, guest_name):
    if len(booking.guests) >= tx.config["guests_per_member"]:
        raise Refused("You already have as many guests as a member can bring on a trip.")
    free = _free(trip, everyone)
    # Someone going needs one more place; someone waiting needs room for the whole party.
    needed = 1 if booking.status == "going" else booking.size + 1
    if free < needed or (booking.status == "going" and _someone_waiting_fits(everyone, free)):
        raise Refused("There isn't room for a guest on this trip. Your booking is unchanged.")
    booking.guests.append(guest_name)
    tx.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(booking.guests), booking.id)
    tx.log(actor, "guest_added", trip["id"], booking.member_id, guest_name)
    _send(tx, "booking_changed", trip, booking, by_line=_by_line(actor, booking.member_id),
          status="going" if booking.status == "going" else "on the waiting list")


def _booking_or_refuse(tx, member, trip):
    booking = _find(for_trip(tx, trip["id"]), member["id"])
    if not booking:
        raise Refused("Not signed up for this trip.")
    return booking


def remove_guest(tx, actor, member, trip):
    _require_open(tx, trip)
    booking = _booking_or_refuse(tx, member, trip)
    if not booking.guests:
        raise Refused("There is no guest on this booking.")
    removed = ", ".join(booking.guests)
    booking.guests = []
    tx.run("UPDATE bookings SET guests = '[]' WHERE id = ?", booking.id)
    tx.log(actor, "guest_removed", trip["id"], member["id"], removed)
    _send(tx, "booking_changed", trip, booking, by_line=_by_line(actor, member["id"]),
          status="going" if booking.status == "going" else "on the waiting list")
    fill_free_places(tx, trip, announce=booking.status == "going")
    # A party that has shrunk while waiting may now fit a late place that was already free.
    if booking.status == "waiting" and _is_open(tx, trip) and _in_late_window(tx, trip) \
            and booking.size <= _free(trip, for_trip(tx, trip["id"])):
        _offer(tx, trip, [booking])


def drop_out(tx, actor, member, trip):
    _require_open(tx, trip)
    booking = _booking_or_refuse(tx, member, trip)
    tx.run("DELETE FROM bookings WHERE id = ?", booking.id)
    tx.log(actor, "dropped_out", trip["id"], member["id"], f"was {booking.status}")
    _send(tx, "dropped_out", trip, booking, by_line=_by_line(actor, member["id"]))
    _alert_contacts(tx, trip, "someone has dropped out",
                    f"{booking.name} has dropped out (was {booking.status}).", member["id"])
    fill_free_places(tx, trip, announce=booking.status == "going")


def accept(tx, actor, member, trip):
    """Take a free place from the waiting list (used inside the late window)."""
    _require_open(tx, trip)
    everyone = for_trip(tx, trip["id"])
    booking = _booking_or_refuse(tx, member, trip)
    if booking.status == "going":
        return {"status": "going"}
    if booking.size > _free(trip, everyone):
        raise Refused("Sorry, that place has gone. You are still on the waiting list.")
    _give_place(tx, trip, booking)
    tx.log(actor, "accepted_place", trip["id"], member["id"])
    _send(tx, "going", trip, booking, by_line=_by_line(actor, member["id"]))
    _alert_contacts(tx, trip, "someone has moved up",
                    f"{booking.name} has accepted a free place.", member["id"])
    return {"status": "going"}


def release_all(tx, actor, member):
    """Free a removed member's places on future trips. They are not emailed."""
    rows = tx.all("SELECT t.*, b.status FROM bookings b JOIN trips t ON t.id = b.trip_id"
                  " WHERE b.member_id = ? AND t.starts_at > ? AND t.cancelled = 0", member["id"], tx.now)
    for trip in rows:
        tx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip["id"], member["id"])
        tx.log(actor, "dropped_out", trip["id"], member["id"], "removed from the club")
        _alert_contacts(tx, trip, "someone has been taken off",
                        f"{member['name']} has left the club and been taken off (was {trip['status']}).")
        fill_free_places(tx, trip, announce=trip["status"] == "going")


# Timed work

def send_due_reminders(tx):
    """One reminder to each member with a place, at the set time or as soon after as we can."""
    rows = tx.all(
        "SELECT t.id AS trip_id, t.starts_at, t.schedule, b.member_id FROM bookings b"
        " JOIN trips t ON t.id = b.trip_id"
        " LEFT JOIN reminders r ON r.trip_id = t.id AND r.member_id = b.member_id AND r.schedule = t.schedule"
        " WHERE b.status = 'going' AND t.cancelled = 0 AND t.starts_at > ? AND r.trip_id IS NULL", tx.now)
    for row in rows:
        due = tx.clock.reminder_time(row["starts_at"], tx.config["reminder_days"], tx.config["reminder_hour"])
        if tx.now < due:
            continue
        trip = tx.one("SELECT * FROM trips WHERE id = ?", row["trip_id"])
        booking = _find(for_trip(tx, row["trip_id"]), row["member_id"])
        tx.run("INSERT INTO reminders VALUES (?,?,?)", row["trip_id"], row["member_id"], row["schedule"])
        details = f"\n{trip['description']}\n" if trip["description"] else ""
        _send(tx, "reminder", trip, booking, details=details)


def tick(tx):
    for trip in tx.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", tx.now):
        fill_free_places(tx, trip)
    send_due_reminders(tx)
