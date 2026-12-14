"""Places, the waiting list and reminders: the rules of the club.

- A booking is one member, plus perhaps one guest; they are placed (or wait) together.
- Until the late window, a free place goes at once to the first in the queue who fits.
- In the late window nobody is moved: everyone waiting is told, and the first to accept gets it.
- Every method here must be called inside a transaction.
"""
from . import audit, members, validate
from .errors import Refused

HOUR = 3600


def size(booking):
    return 2 if booking["guest_name"] else 1


class Bookings:
    def __init__(self, app):
        self.app, self.db = app, app.db

    # -- reading ------------------------------------------------------------------------------

    def trip(self, trip_id):
        row = self.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
        if row is None:
            raise Refused("There is no such trip", 404)
        return row

    def of_trip(self, trip_id, status):
        """With member details, in the order people joined."""
        return self.db.all(
            "SELECT b.*, m.name, m.phone, m.email FROM bookings b JOIN members m"
            " ON m.id = b.member_id WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
            trip_id, status)

    def find(self, trip_id, member_id):
        return self.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                           trip_id, member_id)

    def places_taken(self, trip_id):
        return sum(size(b) for b in self.of_trip(trip_id, "going"))

    def status(self, trip_id, member_id):
        booking = self.find(trip_id, member_id)
        if booking is None:
            return {"status": "not_signed_up"}
        result = {"status": booking["status"]}
        if booking["status"] == "waiting":
            queue = [b["member_id"] for b in self.of_trip(trip_id, "waiting")]
            result["position"] = queue.index(member_id) + 1
        if booking["guest_name"]:
            result["guest_name"] = booking["guest_name"]
        return result

    def started(self, trip):
        return trip["starts_at"] <= self.app.clock.now()

    def in_late_window(self, trip):
        hours = self.app.config["late_window_hours"]
        return self.app.clock.now() >= trip["starts_at"] - hours * HOUR

    def held_for_waiting_list(self, trip):
        return self.in_late_window(trip) and bool(self.of_trip(trip["id"], "waiting"))

    def can_accept(self, trip, member_id):
        booking = self.find(trip["id"], member_id)
        return bool(booking and booking["status"] == "waiting" and not trip["cancelled"]
                    and not self.started(trip) and self.in_late_window(trip)
                    and trip["places"] > self.places_taken(trip["id"]))

    # -- mail ---------------------------------------------------------------------------------

    def reply_to(self, trip_id):
        rows = self.db.all(
            "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip_id)
        if rows:
            return [r["email"] for r in rows]
        club = self.app.config["club_contact"]
        return [club] if club else []

    def tell(self, kind, member_id, trip, **values):
        """Email one member about a trip."""
        member = members.get(self.app, member_id)
        booking = self.find(trip["id"], member_id)
        guest = booking["guest_name"] if booking else ""
        values = {
            "title": trip["title"], "when": self.app.times.long(trip["starts_at"]),
            "description": trip["description"],
            "guest_line": f"Your guest: {guest}" if guest else "",
            **values,
        }
        self.app.mail.send(kind, member, values, trip=trip, reply_to=self.reply_to(trip["id"]))

    def tell_contacts(self, kind, trip, member_ids):
        """Close to a trip, so organisers can phone people who may not see email."""
        lines = []
        for member_id in member_ids:
            m = members.get(self.app, member_id)
            lines.append(f"{m['name']} ({m['phone'] or 'no phone number'})")
        addresses = self.reply_to(trip["id"])
        for address in addresses:
            self.app.mail.send(kind, None, {
                "title": trip["title"], "when": self.app.times.long(trip["starts_at"]),
                "people": "\n".join(lines)}, trip=trip, to=address, reply_to=addresses)

    # -- what people do -----------------------------------------------------------------------

    def _open_trip(self, trip_id):
        trip = self.trip(trip_id)
        if trip["cancelled"]:
            raise Refused("This trip has been cancelled", 409)
        if self.started(trip):
            raise Refused("This trip has already started", 409)
        return trip

    def _opening(self, actor, member_id, mine, theirs):
        return mine if actor["id"] == member_id else theirs

    def sign_up(self, actor, member, trip_id, body):
        trip = self._open_trip(trip_id)
        guest = body.get("guest_name")
        if guest is not None:
            guest = validate.text(guest, "guest_name", 100, required=False)
            if guest and not self.app.config["guests_per_member"]:
                raise Refused("Guests cannot be brought on trips", 409)
        booking = self.find(trip_id, member["id"])
        if booking:
            if guest is not None and guest != booking["guest_name"]:
                self._change_guest(actor, trip, booking, guest)
        else:
            free = trip["places"] - self.places_taken(trip_id)
            going = free >= (2 if guest else 1) and not self.held_for_waiting_list(trip)
            status = "going" if going else "waiting"
            self.db.run("INSERT INTO bookings (trip_id, member_id, status, guest_name)"
                        " VALUES (?, ?, ?, ?)", trip_id, member["id"], status, guest or "")
            audit.record(self.app, actor, "signed_up" if going else "joined_waiting_list",
                         trip_id, member["id"], f"with guest {guest}" if guest else "")
            what = self._opening(actor, member["id"], "You signed up for this trip.",
                                 "An organiser signed you up for this trip.")
            self.tell(status, member["id"], trip, what_happened=what,
                      position=self.status(trip_id, member["id"]).get("position", ""))
            if going and self.in_late_window(trip):
                self.tell_contacts("contact_place", trip, [member["id"]])
            self.settle(trip_id)
        return self.status(trip_id, member["id"])

    def _change_guest(self, actor, trip, booking, guest):
        member_id, had = booking["member_id"], booking["guest_name"]
        if guest and not had and booking["status"] == "going":
            if (trip["places"] - self.places_taken(trip["id"]) < 1
                    or self.held_for_waiting_list(trip)):
                raise Refused("There is no free place for a guest. Your booking has not changed.",
                              409)
        self.db.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
        action = "guest_added" if not had else "guest_removed" if not guest else "guest_renamed"
        audit.record(self.app, actor, action, trip["id"], member_id, guest or had)
        what = self._opening(actor, member_id, "You changed the guest on your booking.",
                             "An organiser changed the guest on your booking.")
        self.tell(booking["status"], member_id, trip, what_happened=what,
                  position=self.status(trip["id"], member_id).get("position", ""))
        self.settle(trip["id"])

    def drop_out(self, actor, member, trip_id):
        """Dropping out twice is fine: people click twice."""
        trip = self._open_trip(trip_id)
        if self.find(trip_id, member["id"]):
            what = self._opening(actor, member["id"], "You dropped out of this trip.",
                                 "An organiser took you off this trip.")
            self._release(actor, member["id"], trip, "dropped_out")
            self.tell("dropped", member["id"], trip, what_happened=what)
            self.settle(trip_id)
        return self.status(trip_id, member["id"])

    def _release(self, actor, member_id, trip, action):
        booking = self.find(trip["id"], member_id)
        self.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        dropped = self.app.mail.discard_unsent(trip["id"], member_id,
                                               ("reminder", "offer", "promoted", "going"))
        if "reminder" in dropped:  # it never went, so they are owed one if they come back
            self.db.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?",
                        trip["id"], member_id)
        detail = "had a place" if booking["status"] == "going" else "was waiting"
        if booking["guest_name"]:
            detail += f", with guest {booking['guest_name']}"
        audit.record(self.app, actor, action, trip["id"], member_id, detail)
        if booking["status"] == "going" and self.in_late_window(trip):
            self.tell_contacts("contact_dropout", trip, [member_id])

    def release_all(self, actor, member_id):
        """A member has left the club: free their places on trips still to come."""
        for trip in self.db.all(
                "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
                " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?",
                member_id, self.app.clock.now()):
            self._release(actor, member_id, trip, "place_released")
            self.settle(trip["id"])

    def accept(self, actor, member, trip_id):
        trip = self._open_trip(trip_id)
        booking = self.find(trip_id, member["id"])
        if booking is None:
            raise Refused("You are not on the waiting list for this trip", 409)
        if booking["status"] == "going":
            return self.status(trip_id, member["id"])
        if not self.in_late_window(trip):
            raise Refused("There is nothing to accept yet: free places are given out in turn", 409)
        free = trip["places"] - self.places_taken(trip_id)
        if free < 1:
            raise Refused("Sorry, the place has gone. You are still on the waiting list.", 409)
        detail = ""
        if free < size(booking):  # one place, two people: the member takes it alone
            detail = f"without guest {booking['guest_name']}"
            self.db.run("UPDATE bookings SET guest_name = '' WHERE id = ?", booking["id"])
        self.db.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])
        self.app.mail.discard_unsent(trip_id, member["id"], ("offer",))
        audit.record(self.app, actor, "accepted_place", trip_id, member["id"], detail)
        what = self._opening(actor, member["id"], "You accepted a free place.",
                             "An organiser accepted a free place for you.")
        if detail:
            what += " There was only room for one, so your guest is not included."
        self.tell("going", member["id"], trip, what_happened=what)
        self.tell_contacts("contact_place", trip, [member["id"]])
        self.settle(trip_id)
        return self.status(trip_id, member["id"])

    # -- what happens by itself ---------------------------------------------------------------

    def settle(self, trip_id):
        """Give out, or offer, any free places. Safe to call at any time."""
        trip = self.trip(trip_id)
        if trip["cancelled"] or self.started(trip):
            return
        free = trip["places"] - self.places_taken(trip_id)
        waiting = self.of_trip(trip_id, "waiting")
        late = self.in_late_window(trip)
        if not late:
            for booking in waiting:
                if size(booking) <= free:  # a pair that doesn't fit is passed over, not moved
                    free -= size(booking)
                    self._promote(trip, booking)
        if not late or free < 1 or not waiting:
            if trip["offered_free"]:
                self._set_offered(trip_id, 0)
            return
        everyone = free > trip["offered_free"]  # another place has come free
        targets = [b for b in waiting if everyone or not b["offered"]]
        for booking in targets:
            note = ("There is only one place, so if you accept it your guest cannot come."
                    if booking["guest_name"] and free < 2 else "")
            guest = f"Your guest: {booking['guest_name']}" if booking["guest_name"] else ""
            self.tell("offer", booking["member_id"], trip,
                      guest_line="\n".join(x for x in (guest, note) if x))
        if targets:
            self.tell_contacts("contact_offer", trip, [b["member_id"] for b in targets])
        if targets or free != trip["offered_free"]:
            self._set_offered(trip_id, free)

    def _set_offered(self, trip_id, free):
        self.db.run("UPDATE trips SET offered_free = ? WHERE id = ?", free, trip_id)
        self.db.run("UPDATE bookings SET offered = ? WHERE trip_id = ? AND status = 'waiting'",
                    int(free > 0), trip_id)

    def _promote(self, trip, booking):
        self.db.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])
        audit.record(self.app, audit.SYSTEM, "moved_up_from_waiting_list", trip["id"],
                     booking["member_id"])
        self.tell("promoted", booking["member_id"], trip)

    def send_reminders(self):
        """One per person per trip date. A missed one goes late, but never after the start."""
        now, config = self.app.clock.now(), self.app.config
        owed = self.db.all(
            "SELECT b.member_id, t.id AS trip_id, t.version, t.starts_at FROM bookings b"
            " JOIN trips t ON t.id = b.trip_id WHERE b.status = 'going' AND t.cancelled = 0"
            " AND NOT EXISTS (SELECT 1 FROM reminders r WHERE r.trip_id = t.id"
            " AND r.member_id = b.member_id AND r.version = t.version) ORDER BY b.id")
        for row in owed:
            due = self.app.times.reminder_due(row["starts_at"], config["reminder_days"],
                                              config["reminder_hour"])
            if now < due and now < row["starts_at"]:
                continue
            trip = self.trip(row["trip_id"])
            if now < row["starts_at"]:
                self.tell("reminder", row["member_id"], trip)
            else:
                self.app.mail.record_failure(
                    "reminder", members.get(self.app, row["member_id"]),
                    f"Reminder: {trip['title']}", "not sent before the trip started", trip["id"])
            self.db.run("INSERT INTO reminders VALUES (?, ?, ?)",
                        row["trip_id"], row["member_id"], row["version"])

    def catch_up(self):
        """Everything that is due by the clock."""
        for trip in self.db.all("SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?",
                                self.app.clock.now()):
            self.settle(trip["id"])
        self.send_reminders()
