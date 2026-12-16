"""The booking rules: who gets a place, who waits, and who is told.

The waiting list is first come, first served. A freed place goes straight to the
first person waiting who fits (a member with a guest needs two places, and keeps
their spot while passed over). In the last late_window_hours before the start it
is instead offered to everyone waiting who fits, and the first to accept gets
it. So a place can be free while people wait, and nobody new may take it if one
of them could use it.

Every method works inside the caller's transaction, which is what makes exactly
one person win the last place. Callers check that the trip is open (see
trips.open_trip), except release_member and allocate, which skip closed trips.
"""
from . import actionlog, reminders, trips
from .clock import parse_iso, to_iso
from .errors import Refusal


def offer_label(trip_id):
    """The `about` label on offer emails, so unsent ones can be withdrawn."""
    return f"offer:{trip_id}"


class Bookings:
    def __init__(self, app):
        self._app = app

    def status(self, db, trip_id, member_id):
        """{"status": "going" | "waiting" (with "position") | "none"}."""
        return trips.status_of(trips.bookings(db, trip_id), member_id)

    # What people do. `actor` is who is asking, `member` whose booking it is.

    def sign_up(self, db, trip, actor, member, guest_name, now):
        """Book `member`, or add a guest to their booking. Repeats change nothing."""
        booked = trips.bookings(db, trip["id"])
        mine = trips.booking_of(booked, member["id"])
        if guest_name and self._app.config.guest_limit < 1:
            raise Refusal("guest_limit", "Guests cannot be brought on club trips.")
        if mine is not None:
            if guest_name:
                self._add_guest(db, trip, actor, mine, guest_name, now)
            return

        need = 2 if guest_name else 1
        free = trips.places_free(trip, booked)
        going = need <= free and not trips.someone_waiting_fits(booked, free)
        db.execute("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
                   (trip["id"], member["id"], "going" if going else "waiting", guest_name))
        actionlog.record(db, now, actor["id"], "signup", member["id"], trip["id"])
        if going:
            self._tell(db, trip, member, "signup")
            self._placed(db, trip, member["id"], now)
        else:
            self._tell(db, trip, member, "waiting",
                       position=self.status(db, trip["id"], member["id"])["position"])
            self.allocate(db, trip["id"], now, only=member["id"])  # there may be an offer open to them

    def _add_guest(self, db, trip, actor, mine, guest_name, now):
        if mine["guest_name"]:
            if mine["guest_name"].casefold() == guest_name.casefold():
                return
            raise Refusal("guest_limit", "Only one guest can be brought on a trip.")
        if mine["status"] == "going":
            booked = trips.bookings(db, trip["id"])
            free = trips.places_free(trip, booked)
            if free < 1 or trips.someone_waiting_fits(booked, free):
                raise Refusal("trip_full", "There is no place for a guest. Your booking has not changed.")
        self._set_guest(db, trip, mine["member_id"], guest_name)
        actionlog.record(db, now, actor["id"], "guest_added", mine["member_id"], trip["id"])
        self._tell_guest_change(db, trip, mine["member_id"])

    def remove_guest(self, db, trip, actor, member, now):
        mine = trips.booking_of(trips.bookings(db, trip["id"]), member["id"])
        if mine is None or not mine["guest_name"]:
            return
        self._set_guest(db, trip, member["id"], None)
        actionlog.record(db, now, actor["id"], "guest_removed", member["id"], trip["id"])
        self._tell_guest_change(db, trip, member["id"])
        if mine["status"] == "going":
            self._notify_contacts(db, trip, mine["name"], "is no longer bringing a guest", now)
            self.allocate(db, trip["id"], now)
        else:  # no place was freed, but they may now fit one
            self.allocate(db, trip["id"], now, only=member["id"])

    def drop_out(self, db, trip, actor, member, now):
        mine = trips.booking_of(trips.bookings(db, trip["id"]), member["id"])
        if mine is None:
            return
        self._delete(db, trip["id"], member["id"])
        actionlog.record(db, now, actor["id"], "dropout", member["id"], trip["id"])
        self._tell(db, trip, member, "dropout")
        if mine["status"] == "going":
            self._notify_contacts(db, trip, mine["name"], "has dropped out", now)
            self.allocate(db, trip["id"], now)

    def accept(self, db, trip, actor, member, now):
        """Take a place on offer."""
        booked = trips.bookings(db, trip["id"])
        mine = trips.booking_of(booked, member["id"])
        if mine is None:
            raise Refusal("not_found", "There is no place on offer: that member is not on the waiting list.")
        if mine["status"] == "going":
            return
        if trips.people(mine) > trips.places_free(trip, booked):
            raise Refusal("place_gone", "Sorry, that place has gone. You are still on the waiting list.")
        self._give_place(db, trip["id"], member["id"])
        actionlog.record(db, now, actor["id"], "accept", member["id"], trip["id"])
        self._tell(db, trip, member, "signup")
        self._notify_contacts(db, trip, mine["name"], "has taken a free place", now)
        self._placed(db, trip, member["id"], now)

    # What the service does by itself.

    def allocate(self, db, trip_id, now, only=None):
        """Call after anything that may let someone waiting have a place.

        `only` limits late offers to one member, when nothing new was freed.
        """
        trip = trips.find(db, trip_id)
        if trip["cancelled"] or trips.has_started(trip, now):
            return
        late = trips.in_late_window(trip, now, self._app.config)
        while True:
            booked = trips.bookings(db, trip_id)
            free = trips.places_free(trip, booked)
            fitting = [b for b in booked if b["status"] == "waiting" and trips.people(b) <= free]
            if late or not fitting:
                break
            first = fitting[0]
            self._give_place(db, trip_id, first["member_id"])
            self._tell(db, trip, first, "promoted")
            self._placed(db, trip, first["member_id"], now)
        if late:
            for booking in fitting:
                if only is None or booking["member_id"] == only:
                    self._tell(db, trip, booking, "offer", about=offer_label(trip_id), expires_at=parse_iso(trip["starts_at"]))

    def release_member(self, db, member_id, now):
        """Take a switched-off member off every trip still to come."""
        rows = db.execute(
            "SELECT bookings.trip_id, bookings.status, members.name FROM bookings "
            "JOIN trips ON trips.id = bookings.trip_id JOIN members ON members.id = bookings.member_id "
            "WHERE bookings.member_id = ? AND trips.cancelled = 0 AND trips.starts_at > ? "
            "ORDER BY trips.starts_at", (member_id, to_iso(now))).fetchall()
        for row in rows:
            self._delete(db, row["trip_id"], member_id)
            if row["status"] == "going":
                trip = trips.find(db, row["trip_id"])
                self._notify_contacts(db, trip, row["name"], "has been taken off the trip", now)
                self.allocate(db, row["trip_id"], now)

    # Helpers.

    def _give_place(self, db, trip_id, member_id):
        db.execute("UPDATE bookings SET status = 'going' WHERE trip_id = ? AND member_id = ?",
                   (trip_id, member_id))

    def _set_guest(self, db, trip, member_id, guest_name):
        db.execute("UPDATE bookings SET guest_name = ? WHERE trip_id = ? AND member_id = ?",
                   (guest_name, trip["id"], member_id))

    def _delete(self, db, trip_id, member_id):
        reminders.withdraw(db, trip_id, member_id)
        db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", (trip_id, member_id))

    def _placed(self, db, trip, member_id, now):
        for hook in self._app.on_place_given:
            hook(db, trip["id"], member_id, now)

    def _tell(self, db, trip, person, kind, about=None, expires_at=None, **extra):
        """Email `person` (a member or booking row) about this trip."""
        values = {"name": person["name"], "title": trip["title"],
                  "starts_at": parse_iso(trip["starts_at"]), **extra}
        self._app.mailer.queue(db, kind, person["email"], values, about=about, expires_at=expires_at,
                               reply_to=trips.reply_to(db, self._app.config, trip["id"]))

    def _tell_guest_change(self, db, trip, member_id):
        mine = trips.booking_of(trips.bookings(db, trip["id"]), member_id)
        status = self.status(db, trip["id"], member_id)
        text = ("you have a place" if status["status"] == "going"
                else f"on the waiting list, position {status['position']}")
        self._tell(db, trip, mine, "guest", status=text, guest_name=mine["guest_name"] or "none")

    def _notify_contacts(self, db, trip, member_name, what, now):
        """In the late window, tell the trip's contacts so they can phone people."""
        if not trips.in_late_window(trip, now, self._app.config):
            return
        reply_to = trips.reply_to(db, self._app.config, trip["id"])
        names = {row["email"]: row["name"] for row in trips.contacts(db, trip["id"])}
        for address in reply_to:  # the contacts, or the club's address if there are none
            values = {"name": names.get(address, "there"), "member_name": member_name, "status": what,
                      "title": trip["title"], "starts_at": parse_iso(trip["starts_at"])}
            self._app.mailer.queue(db, "contact_notice", address, values, reply_to=reply_to,
                                   expires_at=parse_iso(trip["starts_at"]))
