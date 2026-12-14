"""Trips, bookings, the waiting list and reminders.

The rules, in one place:

* A booking is a member plus at most one guest.  It goes, or waits, as a whole.
* Normally a free place goes straight to the first waiting booking that fits.
* In the "late window" before the start nobody is moved automatically.  When a
  place frees, everyone waiting is emailed and the first to accept gets it.  A
  waiting booking is "offered" whenever it fits in the free places then.
* Once a trip has started, or is cancelled, its list is frozen.
* Lowering the number of places never removes anyone.
"""

from datetime import datetime, time, timedelta, timezone

from . import fields
from .clock import format_time, parse_time
from .errors import Refused


class Trips:
    def __init__(self, db, mailer, members, config):
        self.db = db
        self.mailer = mailer
        self.members = members
        self.config = config

    # -- reading ------------------------------------------------------------

    def _trip(self, trip_id):
        row = None
        if 0 < trip_id < 2**63:
            row = self.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        if row is None:
            raise Refused(404, "no such trip")
        return row

    def _bookings(self, trip_id, status=None):
        """In sign-up order, which for waiting bookings is the queue order."""
        return self.db.execute(
            "SELECT b.*, m.name, m.phone, m.email FROM bookings b"
            " JOIN members m ON m.id = b.member_id"
            " WHERE b.trip_id = ? AND (? IS NULL OR b.status = ?) ORDER BY b.id",
            (trip_id, status, status)).fetchall()

    def _booking(self, trip_id, member_id):
        return self.db.execute(
            "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
            (trip_id, member_id)).fetchone()

    def _taken(self, trip_id):
        return sum(_size(b) for b in self._bookings(trip_id, "going"))

    def _free(self, trip):
        return max(0, trip["places"] - self._taken(trip["id"]))

    def _position(self, trip_id, member_id):
        queue = [b["member_id"] for b in self._bookings(trip_id, "waiting")]
        return queue.index(member_id) + 1

    def _started(self, trip, now):
        return parse_time(trip["starts_at"]) <= now

    def _late(self, trip, now):
        window = timedelta(hours=self.config.late_window_hours)
        return parse_time(trip["starts_at"]) - now <= window

    def _claimed(self, trip):
        """Is there someone waiting who could take the free places right now?"""
        free = self._free(trip)
        return any(_size(b) <= free for b in self._bookings(trip["id"], "waiting"))

    def list_all(self, viewer, now, include_past):
        rows = self.db.execute(
            "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
            (include_past, format_time(now))).fetchall()
        return {"trips": [self._view(t, viewer, now) for t in rows]}

    def show(self, trip_id, viewer, now):
        trip = self._trip(trip_id)
        view = self._view(trip, viewer, now)
        if viewer["organiser"]:
            for status in ("going", "waiting"):
                view[status] = [_full_entry(b) for b in self._bookings(trip_id, status)]
            view["contacts"] = [
                {"member_id": c["id"], "name": c["name"]} for c in self.mailer.contacts(trip_id)]
        elif view["me"]["status"] == "going":
            view["going"] = [
                {"name": _short_name(b["name"])}
                for b in self._bookings(trip_id, "going") if b["member_id"] != viewer["id"]]
        return view

    def _view(self, trip, viewer, now):
        """What anyone logged in may know about a trip, plus their own state."""
        local = parse_time(trip["starts_at"]).astimezone(self.config.timezone)
        return {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "starts_at_local": f"{local:%Y-%m-%d %H:%M}",
            "timezone": self.config.timezone.key,
            "places": trip["places"],
            "places_taken": self._taken(trip["id"]),
            "details": trip["details"],
            "cancelled": bool(trip["cancelled"]),
            "me": self._own_state(trip, viewer["id"], now),
        }

    def _own_state(self, trip, member_id, now):
        booking = self._booking(trip["id"], member_id)
        if booking is None:
            return {"status": "none"}
        state = {"status": booking["status"]}
        if booking["status"] == "waiting":
            open_to_offers = not trip["cancelled"] and not self._started(trip, now)
            if open_to_offers and self._late(trip, now) and _size(booking) <= self._free(trip):
                state["status"] = "offered"
            else:
                state["position"] = self._position(trip["id"], member_id)
        if booking["guest_name"]:
            state["guest_name"] = booking["guest_name"]
        return state

    # -- organising ---------------------------------------------------------

    def create(self, body, organiser, now):
        title = fields.text(body, "title")
        starts_at = format_time(fields.future_time(body, "starts_at", now))
        places = fields.places(body)
        details = fields.text(body, "details", required=False, limit=2000, multiline=True)
        contacts = self._contact_ids(body) if "contacts" in body else [organiser["id"]]
        trip_id = self.db.execute(
            "INSERT INTO trips (title, starts_at, places, details) VALUES (?, ?, ?, ?)",
            (title, starts_at, places, details)).lastrowid
        self._set_contacts(trip_id, contacts)
        return {"id": trip_id}

    def change(self, trip_id, body, now):
        old = self._open_trip(trip_id, now)
        title = fields.text(body, "title") if "title" in body else old["title"]
        starts_at = old["starts_at"]
        if "starts_at" in body:
            starts_at = format_time(fields.future_time(body, "starts_at", now))
        places = fields.places(body) if "places" in body else old["places"]
        details = old["details"]
        if "details" in body:
            details = fields.text(body, "details", required=False, limit=2000, multiline=True)
        if "contacts" in body:
            self._set_contacts(trip_id, self._contact_ids(body))

        free_before = self._free(old)
        self.db.execute(
            "UPDATE trips SET title = ?, starts_at = ?, places = ?, details = ? WHERE id = ?",
            (title, starts_at, places, details, trip_id))
        trip = self._trip(trip_id)

        moved = starts_at != old["starts_at"]
        # A new date earns a new reminder, unless it is already due: the
        # "trip changed" email then says all a second reminder would.
        if moved and self._reminder_time(trip) > now:
            self.db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))
        if moved or title != old["title"] or details != old["details"]:
            for booking in self._bookings(trip_id):
                self.mailer.trip_changed(booking, trip, old, booking["status"])
        self._pass_on_places(trip, free_before, now)
        return {}

    def cancel(self, trip_id, now):
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            return {}
        if self._started(trip, now):
            raise Refused(409, "that trip has already started")
        self.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
        for booking in self._bookings(trip_id):
            self.mailer.cancelled(booking, trip)
        return {}

    def _contact_ids(self, body):
        ids = body["contacts"]
        if not isinstance(ids, list):
            raise Refused(400, "contacts must be a list of member ids")
        return [self.members.active(i)["id"] for i in ids]

    def _set_contacts(self, trip_id, member_ids):
        self.db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
        for member_id in set(member_ids):
            self.db.execute("INSERT INTO trip_contacts VALUES (?, ?)", (trip_id, member_id))

    # -- booking ------------------------------------------------------------

    def sign_up(self, trip_id, body, actor, now):
        trip = self._open_trip(trip_id, now)
        member = self._subject(body, actor)
        guest = None
        if body.get("guest_name") is not None:
            guest = fields.text(body, "guest_name", limit=100)
        by_organiser = member["id"] != actor["id"]
        booking = self._booking(trip_id, member["id"])

        if booking is None:
            size = 2 if guest else 1
            fits = size <= self._free(trip) and not self._claimed(trip)
            status = "going" if fits else "waiting"
            self.db.execute(
                "INSERT INTO bookings (trip_id, member_id, status, guest_name)"
                " VALUES (?, ?, ?, ?)", (trip_id, member["id"], status, guest))
            if fits:
                self.mailer.going(member, trip, guest, by_organiser)
            else:
                position = self._position(trip_id, member["id"])
                self.mailer.waiting(member, trip, guest, position, by_organiser)
        elif guest and guest != booking["guest_name"]:
            if not booking["guest_name"]:
                self._check_room_for_guest(trip, booking)
            self._set_guest(booking, guest)
            self.mailer.guest_changed(member, trip, guest, by_organiser)
            self._pass_on_places(trip, self._free(trip), now)

        status = self._booking(trip_id, member["id"])["status"]
        if status == "going":
            return {"status": "going"}
        return {"status": "waiting", "position": self._position(trip_id, member["id"])}

    def _check_room_for_guest(self, trip, booking):
        """A guest is only added when there is a free place for them."""
        full = self._free(trip) < 1
        # Someone with a place must not take, for a guest, one on offer to others.
        if full or (booking["status"] == "going" and self._claimed(trip)):
            raise Refused(409, "there's no free place for a guest; your own booking is unchanged")

    def accept(self, trip_id, body, actor, now):
        trip = self._open_trip(trip_id, now)
        member = self._subject(body, actor)
        booking = self._booking(trip_id, member["id"])
        if booking is None:
            raise Refused(409, "you are not on the waiting list for this trip")
        if booking["status"] == "waiting":
            if _size(booking) > self._free(trip):
                raise Refused(409, "sorry, there isn't a free place for you any more")
            self.db.execute(
                "UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
            self.mailer.going(member, trip, booking["guest_name"], member["id"] != actor["id"])
        return {"status": "going"}

    def drop_out(self, trip_id, body, actor, now):
        trip = self._open_trip(trip_id, now)
        member = self._subject(body, actor)
        guest_only = fields.flag(body, "guest_only")
        booking = self._booking(trip_id, member["id"])
        if booking is None:
            raise Refused(409, "you are not signed up for this trip")
        by_organiser = member["id"] != actor["id"]
        free_before = self._free(trip)

        if guest_only:
            if not booking["guest_name"]:
                raise Refused(409, "there is no guest on this booking")
            self._set_guest(booking, None)
            self.mailer.guest_changed(member, trip, None, by_organiser)
        else:
            self.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
            self.mailer.dropped_out(member, trip, by_organiser)

        if booking["status"] == "going" and self._late(trip, now):
            gone = member if not guest_only else {"name": f"{member['name']}'s guest"}
            self.mailer.late_dropout(trip, gone, actor["id"])
        self._pass_on_places(trip, free_before, now)
        return {}

    def release_member(self, member, now):
        """A removed member gives up every upcoming place, without being emailed."""
        upcoming = self.db.execute(
            "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
            " WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled",
            (member["id"], format_time(now))).fetchall()
        for trip in upcoming:
            booking = self._booking(trip["id"], member["id"])
            free_before = self._free(trip)
            self.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
            if booking["status"] == "going" and self._late(trip, now):
                self.mailer.late_dropout(trip, member, None)
            self._pass_on_places(trip, free_before, now)
        self.db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member["id"],))

    def _open_trip(self, trip_id, now):
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            raise Refused(409, "that trip has been cancelled")
        if self._started(trip, now):
            raise Refused(409, "that trip has already started")
        return trip

    def _subject(self, body, actor):
        """The member a booking call is about: organisers may name someone else."""
        member_id = body.get("member_id")
        if member_id is None or member_id == actor["id"]:
            return actor
        if not actor["organiser"]:
            raise Refused(403, "only organisers can do that for someone else")
        return self.members.active(member_id)

    def _set_guest(self, booking, guest):
        self.db.execute(
            "UPDATE bookings SET guest_name = ? WHERE id = ?", (guest, booking["id"]))

    def _pass_on_places(self, trip, free_before, now):
        """Call after anything that might have freed places on a trip."""
        trip = self._trip(trip["id"])
        if trip["cancelled"] or self._started(trip, now):
            return
        free = self._free(trip)
        waiting = self._bookings(trip["id"], "waiting")
        if self._late(trip, now):
            if free > free_before:
                for booking in waiting:
                    self.mailer.offer(booking, trip, booking["guest_name"], free)
            return
        for booking in waiting:
            # A pair that doesn't fit stays first in line; a single may pass it.
            if _size(booking) <= free:
                free -= _size(booking)
                self.db.execute(
                    "UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
                self.mailer.promoted(booking, trip, booking["guest_name"])

    # -- reminders ----------------------------------------------------------

    def _reminder_time(self, trip):
        """reminder_hour, club time, reminder_days before the day of the trip."""
        zone = self.config.timezone
        starts = parse_time(trip["starts_at"])
        day = starts.astimezone(zone).date() - timedelta(days=self.config.reminder_days)
        while True:
            due = datetime.combine(day, time(self.config.reminder_hour), zone)
            due = due.astimezone(timezone.utc)
            if due < starts:
                return due
            day -= timedelta(days=1)  # e.g. reminder_days 0 and an early start

    def send_due_reminders(self, now):
        """Safe to call as often as liked: each person is reminded once."""
        upcoming = self.db.execute(
            "SELECT * FROM trips WHERE starts_at > ? AND NOT cancelled",
            (format_time(now),)).fetchall()
        for trip in upcoming:
            if self._reminder_time(trip) > now:
                continue
            for booking in self._bookings(trip["id"], "going"):
                first = self.db.execute(
                    "INSERT OR IGNORE INTO reminders VALUES (?, ?)",
                    (trip["id"], booking["member_id"])).rowcount
                if first:
                    self.mailer.reminder(booking, trip, booking["guest_name"])


def _size(booking):
    return 2 if booking["guest_name"] else 1


def _full_entry(booking):
    entry = {key: booking[key] for key in ("member_id", "name", "phone")}
    if booking["guest_name"]:
        entry["guest_name"] = booking["guest_name"]
    return entry


def _short_name(name):
    """'Mary Jane Olsen' is shown to other members as 'Mary O.'."""
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."
