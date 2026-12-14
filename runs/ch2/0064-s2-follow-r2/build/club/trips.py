"""Trips, bookings, the waiting list, and everything that happens at a set time.

A booking is one member, plus at most one guest, and is never split between
"going" and "waiting". After any change to a trip, call settle().

In the last late_window_hours before a trip ("late"), nobody is moved up
automatically: a free place belongs to whoever on the waiting list accepts first.
"""

from . import clock, mail, members, validate
from .errors import Refused

HOUR = 3600


class Trips:
    def __init__(self, config, fallback_contact):
        self.config = config
        self.fallback_contact = config.club_contact or fallback_contact

    # -- reading ---------------------------------------------------------

    def get(self, db, trip_id):
        row = None
        if 0 < trip_id < 2**63:
            row = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        if row is None:
            raise Refused(404, "There is no such trip.")
        return row

    def _bookings(self, db, trip_id, status=None):
        rows = db.execute(
            "SELECT b.*, m.name, m.phone, m.email, m.active FROM bookings b "
            "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.seq", (trip_id,))
        return [r for r in rows if status in (None, r["status"])]

    def _booking(self, db, trip_id, member_id):
        return db.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                          (trip_id, member_id)).fetchone()

    def _taken(self, db, trip_id):
        return sum(_size(b) for b in self._bookings(db, trip_id, "going"))

    def _free(self, db, trip):
        """Negative if an organiser has cut places below the number going."""
        return trip["places"] - self._taken(db, trip["id"])

    def _is_late(self, trip, now):
        return now >= trip["starts_at"] - self.config.late_window_hours * HOUR

    def summary(self, db, trip):
        return {"id": trip["id"], "title": trip["title"], "starts_at": clock.iso(trip["starts_at"]),
                "places": trip["places"], "places_taken": self._taken(db, trip["id"]),
                "cancelled": bool(trip["cancelled"])}

    def listing(self, db, now, include_past):
        rows = db.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
        return [self.summary(db, t) for t in rows if include_past or t["starts_at"] > now]

    def detail(self, db, trip_id, viewer):
        """Organisers see everyone in full. A member with a place sees the others
        going by first name and initial. Anyone else sees only the numbers."""
        trip = self.get(db, trip_id)
        result = self.summary(db, trip)
        mine = self._booking(db, trip_id, viewer["id"])
        if mine:
            result["my_booking"] = self._state(db, trip_id, viewer["id"])
            if mine["guest_name"]:
                result["my_booking"]["guest_name"] = mine["guest_name"]
        if viewer["organiser"]:
            for status in ("going", "waiting"):
                result[status] = [
                    _with_guest({"member_id": b["member_id"], "name": b["name"], "phone": b["phone"]},
                                b["guest_name"])
                    for b in self._bookings(db, trip_id, status)]
            result["contacts"] = [r["member_id"] for r in db.execute(
                "SELECT member_id FROM trip_contacts WHERE trip_id = ? ORDER BY member_id", (trip_id,))]
        elif mine and mine["status"] == "going":
            result["going"] = [
                _with_guest({"name": _short_name(b["name"])},
                            b["guest_name"] and _short_name(b["guest_name"]))
                for b in self._bookings(db, trip_id, "going") if b["member_id"] != viewer["id"]]
        return result

    def _state(self, db, trip_id, member_id):
        if self._booking(db, trip_id, member_id)["status"] == "going":
            return {"status": "going"}
        queue = [b["member_id"] for b in self._bookings(db, trip_id, "waiting")]
        return {"status": "waiting", "position": queue.index(member_id) + 1}

    # -- organisers ------------------------------------------------------

    def create(self, db, data, organiser, now):
        title = validate.text(data.get("title"), "title")
        starts_at = validate.future_time(data.get("starts_at"), "starts_at", now)
        places = validate.whole_number(data.get("places"), "places")
        trip_id = db.execute("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                             (title, starts_at, places)).lastrowid
        db.execute("INSERT INTO trip_contacts VALUES (?, ?)", (trip_id, organiser["id"]))
        self.settle(db, trip_id, now)
        return trip_id

    def update(self, db, trip_id, data, now):
        trip = self.get(db, trip_id)
        if trip["cancelled"]:
            raise Refused(409, "This trip has been cancelled.")
        if set(data) - {"title", "starts_at", "places", "contacts"}:
            raise Refused(400, "Only 'title', 'starts_at', 'places' and 'contacts' can be changed.")
        if trip["starts_at"] <= now and set(data) & {"starts_at", "places"}:
            raise Refused(409, "This trip has started, so its time and places are fixed.")
        if "title" in data:
            db.execute("UPDATE trips SET title = ? WHERE id = ?",
                       (validate.text(data["title"], "title"), trip_id))
        if "places" in data:
            db.execute("UPDATE trips SET places = ? WHERE id = ?",
                       (validate.whole_number(data["places"], "places"), trip_id))
        if "contacts" in data:
            self._set_contacts(db, trip_id, data["contacts"])
        if "starts_at" in data:
            starts_at = validate.future_time(data["starts_at"], "starts_at", now)
            if starts_at != trip["starts_at"]:
                self._move(db, trip_id, starts_at, now)
        self.settle(db, trip_id, now)

    def _set_contacts(self, db, trip_id, contacts):
        if not isinstance(contacts, list):
            raise Refused(400, "'contacts' must be a list of organisers' member ids.")
        for member_id in contacts:
            if not members.get(db, member_id)["organiser"]:
                raise Refused(400, "Only organisers can be contacts for a trip.")
        db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
        db.executemany("INSERT INTO trip_contacts VALUES (?, ?)",
                       [(trip_id, m) for m in set(contacts)])

    def _move(self, db, trip_id, starts_at, now):
        db.execute("UPDATE trips SET starts_at = ? WHERE id = ?", (starts_at, trip_id))
        # Remind again for the new time, unless that reminder is already due:
        # then the email below is notice enough for anyone already reminded.
        if clock.reminder_time(starts_at, self.config) > now:
            db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))
        trip = self.get(db, trip_id)
        for booking in self._bookings(db, trip_id):
            self._tell(db, booking, "changed", f"New time for {trip['title']}",
                       f"{trip['title']} now starts on {self._when(trip)}.\n"
                       "If you can no longer come, please drop out.")

    def cancel(self, db, trip_id, now):
        trip = self.get(db, trip_id)
        if trip["cancelled"]:
            return
        if trip["starts_at"] <= now:
            raise Refused(409, "This trip has already started.")
        db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
        for booking in self._bookings(db, trip_id):
            self._tell(db, booking, "cancelled", f"Cancelled: {trip['title']}",
                       f"{trip['title']} on {self._when(trip)} has been cancelled.")

    # -- bookings --------------------------------------------------------

    def _open_trip(self, db, trip_id, now):
        trip = self.get(db, trip_id)
        if trip["cancelled"]:
            raise Refused(409, "This trip has been cancelled.")
        if trip["starts_at"] <= now:
            raise Refused(409, "This trip has already started.")
        return trip

    def sign_up(self, db, trip_id, member, data, now):
        """Book a place, or (for an existing booking) add, rename or remove the guest.
        Leaving out guest_name changes nothing; null or "" removes the guest."""
        trip = self._open_trip(db, trip_id, now)
        guest = validate.text(data.get("guest_name"), "guest_name", required=False) or None
        booking = self._booking(db, trip_id, member["id"])
        free = self._free(db, trip)
        queue_has_first_call = self._is_late(trip, now) and bool(self._bookings(db, trip_id, "waiting"))
        if booking is None:
            fits = free >= (2 if guest else 1) and not queue_has_first_call
            db.execute("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
                       (trip_id, member["id"], "going" if fits else "waiting", guest))
            self._confirm(db, trip, member, now)
        elif "guest_name" in data and guest != booking["guest_name"]:
            adding = guest and not booking["guest_name"]
            if adding and booking["status"] == "going":
                if free < 1:
                    raise Refused(409, "The trip is full, so there is no place for a guest. "
                                       "Your own place is unchanged.")
                if queue_has_first_call:
                    raise Refused(409, "People are waiting for the free place, so you cannot add "
                                       "a guest. Your own place is unchanged.")
            db.execute("UPDATE bookings SET guest_name = ? WHERE seq = ?", (guest, booking["seq"]))
            self._confirm(db, trip, member, now)
        self.settle(db, trip_id, now)
        return self._state(db, trip_id, member["id"])

    def accept(self, db, trip_id, member, data, now):
        """Take a free place from the waiting list, late in the day."""
        trip = self._open_trip(db, trip_id, now)
        without_guest = validate.boolean(data.get("without_guest", False), "without_guest")
        booking = self._booking(db, trip_id, member["id"])
        if booking is None:
            raise Refused(409, "You are not on the waiting list for this trip.")
        if booking["status"] == "going":
            return {"status": "going"}
        if not self._is_late(trip, now):
            raise Refused(409, "Places are still given out in waiting-list order. "
                               "You will be emailed when you get one.")
        guest = None if without_guest else booking["guest_name"]
        free = self._free(db, trip)
        if free < 1:
            raise Refused(409, "Sorry, there is no free place any more.")
        if guest and free < 2:
            raise Refused(409, "Only one place is free. To take it without your guest, "
                               "send without_guest: true.")
        db.execute("UPDATE bookings SET status = 'going', guest_name = ? WHERE seq = ?",
                   (guest, booking["seq"]))
        self._confirm(db, trip, member, now)
        self.settle(db, trip_id, now)
        return {"status": "going"}

    def drop_out(self, db, trip_id, member, now):
        trip = self._open_trip(db, trip_id, now)
        booking = self._booking(db, trip_id, member["id"])
        if booking is None:
            raise Refused(409, "You are not signed up for this trip.")
        db.execute("DELETE FROM bookings WHERE seq = ?", (booking["seq"],))
        mail.to_member(db, member, "dropout", f"You have dropped out of {trip['title']}",
                       f"You are no longer signed up for {trip['title']} on {self._when(trip)}.")
        self.settle(db, trip_id, now)

    def remove_member(self, db, member_id, now):
        """Switch a member off and free their places on trips still to come."""
        member = members.deactivate(db, member_id)
        rows = db.execute(
            "SELECT t.id FROM bookings b JOIN trips t ON t.id = b.trip_id "
            "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled", (member["id"], now)).fetchall()
        for row in rows:
            db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", (row["id"], member["id"]))
            self.settle(db, row["id"], now)

    # -- what follows from a change, or from the time passing -------------

    def run_due(self, db, now):
        rows = db.execute("SELECT id FROM trips WHERE starts_at > ? AND NOT cancelled", (now,)).fetchall()
        for row in rows:
            self.settle(db, row["id"], now)

    def settle(self, db, trip_id, now):
        """Fill or offer free places and send whatever is now due. Safe to repeat."""
        trip = self.get(db, trip_id)
        if trip["cancelled"] or trip["starts_at"] <= now:
            return
        if self._is_late(trip, now):
            self._offer(db, trip)
        else:
            self._move_up(db, trip)
        self._remind(db, trip, now)
        self._alert_empty_place(db, trip, now)

    def _move_up(self, db, trip):
        """In queue order. A pair that does not fit keeps its turn and is passed over."""
        free = self._free(db, trip)
        for booking in self._bookings(db, trip["id"], "waiting"):
            if _size(booking) <= free:
                free -= _size(booking)
                db.execute("UPDATE bookings SET status = 'going' WHERE seq = ?", (booking["seq"],))
                self._tell(db, booking, "promoted", f"You have a place on {trip['title']}",
                           f"A place came free and it is yours: {trip['title']} on {self._when(trip)}."
                           + _guest_line(booking) + "\nIf you cannot come, please drop out.")
        db.execute("UPDATE trips SET offered_free = 0 WHERE id = ?", (trip["id"],))

    def _offer(self, db, trip):
        """Email everyone waiting each time the number of free places goes up."""
        free = max(self._free(db, trip), 0)
        if free > trip["offered_free"]:
            for booking in self._bookings(db, trip["id"], "waiting"):
                alone = ("\nOnly one place is free, so you can take it only without your guest."
                         if booking["guest_name"] and free == 1 else "")
                self._tell(db, booking, "offer", f"A place is free on {trip['title']}",
                           f"A place is free on {trip['title']} on {self._when(trip)}.\n"
                           "The first person waiting to accept it gets it." + alone)
        db.execute("UPDATE trips SET offered_free = ? WHERE id = ?", (free, trip["id"]))

    def _remind(self, db, trip, now):
        if now < clock.reminder_time(trip["starts_at"], self.config):
            return
        for booking in self._bookings(db, trip["id"], "going"):
            new = db.execute("INSERT OR IGNORE INTO reminders VALUES (?, ?)",
                             (trip["id"], booking["member_id"])).rowcount
            if new:
                self._tell(db, booking, "reminder", f"Reminder: {trip['title']}",
                           f"You have a place on {trip['title']} on {self._when(trip)}."
                           + _guest_line(booking) + "\nIf you cannot come, please drop out.")

    def _alert_empty_place(self, db, trip, now):
        """Once per trip: the first time a place is empty this close to the start."""
        if trip["empty_alert_sent"] or now < trip["starts_at"] - self.config.empty_place_alert_hours * HOUR:
            return
        free = self._free(db, trip)
        if free <= 0:
            return
        contacts = [r["email"] for r in db.execute(
            "SELECT m.email FROM trip_contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active AND m.organiser", (trip["id"],))]
        waiting = len(self._bookings(db, trip["id"], "waiting"))
        for address in contacts or [self.fallback_contact]:
            mail.queue(db, address, "empty_place", f"Empty places on {trip['title']}",
                       f"{trip['title']} on {self._when(trip)} has {free} of {trip['places']} "
                       f"places empty. Bookings on the waiting list: {waiting}.\n")
        db.execute("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", (trip["id"],))

    # -- wording ---------------------------------------------------------

    def _when(self, trip):
        return clock.for_people(trip["starts_at"], self.config.zone)

    def _tell(self, db, booking, kind, subject, body):
        mail.to_member(db, booking, kind, subject, body)

    def _confirm(self, db, trip, member, now):
        """Confirm a booking as it now stands (also sent when an organiser made the change)."""
        booking = self._booking(db, trip["id"], member["id"])
        what = f"{trip['title']} on {self._when(trip)}"
        if booking["status"] == "going":
            subject = f"You are going: {trip['title']}"
            body = f"You have a place on {what}."
        else:
            subject = f"Waiting list: {trip['title']}"
            position = self._state(db, trip["id"], member["id"])["position"]
            body = f"You are number {position} on the waiting list for {what}."
            if self._is_late(trip, now) and self._free(db, trip) > 0:
                body += "\nA place is free now: the first person waiting to accept it gets it."
        mail.to_member(db, member, "booking", subject, body + _guest_line(booking))


def _size(booking):
    return 2 if booking["guest_name"] else 1


def _guest_line(booking):
    return f"\nYour guest: {booking['guest_name']}." if booking["guest_name"] else ""


def _with_guest(entry, guest_name):
    if guest_name:
        entry["guest_name"] = guest_name
    return entry


def _short_name(name):
    """'Mary O'Neill' -> 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) < 2 else f"{words[0]} {words[-1][0].upper()}."
