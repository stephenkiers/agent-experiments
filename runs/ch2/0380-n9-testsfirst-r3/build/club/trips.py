"""Trips and bookings: the rules for places, the waiting list, guests and reminders.

Every change ends in settle(), the one place that hands out free places and sends reminders.
The timer calls it too, so rules that depend on the time need no request.
"""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from . import clock
from .accounts import clean_text, short_name
from .errors import Refused, invalid


def size(booking):
    """Places a booking takes: the member, plus their guest if they have one."""
    return 2 if booking["guest_name"] else 1


class Trips:
    def __init__(self, db, config, mailer, accounts, history):
        self.db, self.config, self.mailer = db, config, mailer
        self.accounts, self.history = accounts, history
        self.zone = ZoneInfo(config["timezone"])

    # Reading

    def get(self, trip_id):
        row = None
        if 0 < trip_id < 2**62:
            row = self.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
        if row is None:
            raise Refused(404, "not_found", "There is no such trip.")
        return row

    def bookings(self, trip_id, status):
        return self.db.all(
            "SELECT b.*, m.name, m.phone, m.email FROM bookings b "
            "JOIN members m ON m.id = b.member_id WHERE trip_id = ? AND status = ? "
            "ORDER BY b.id", trip_id, status)

    def booking(self, trip_id, member_id):
        return self.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                           trip_id, member_id)

    def taken(self, trip_id):
        return sum(size(b) for b in self.bookings(trip_id, "going"))

    def free(self, trip):
        """Negative when an organiser has cut places below the number going."""
        return trip["places"] - self.taken(trip["id"])

    def contact_ids(self, trip_id):
        return [r["member_id"] for r in self.db.all(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]

    def standing(self, trip_id, member_id):
        """The reply to sign-up and drop-out: going, waiting with a position, or none."""
        booking = self.booking(trip_id, member_id)
        if booking is None:
            return {"status": "none"}
        if booking["status"] == "going":
            return {"status": "going"}
        position = self.db.one(
            "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
            trip_id, booking["id"])[0]
        return {"status": "waiting", "position": position}

    def current(self, trip, member_id, now):
        """standing(), except that someone who can take a place now is "offered"."""
        booking = self.booking(trip["id"], member_id)
        if (booking and booking["offered"] and not trip["cancelled"]
                and now < clock.parse(trip["starts_at"]) and self.free(trip) > 0):
            return {"status": "offered"}
        return self.standing(trip["id"], member_id)

    def describe(self, trip, viewer, now, detail=False):
        booking = self.booking(trip["id"], viewer["id"])
        me = self.current(trip, viewer["id"], now)
        result = {
            "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
            "places": trip["places"], "places_taken": self.taken(trip["id"]),
            "meeting_point": trip["meeting_point"],
            "reserve_limit": trip["reserve_limit"],
            "cancelled": bool(trip["cancelled"]), "contacts": self.contact_ids(trip["id"]),
            "me": me, "my_guest_name": booking["guest_name"] if booking else None}
        if detail and viewer["organiser"]:
            for status in ("going", "waiting"):
                result[status] = [
                    {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                     "guest_name": b["guest_name"]}
                    for b in self.bookings(trip["id"], status)]
        elif detail and me["status"] == "going":
            names = []
            for other in self.bookings(trip["id"], "going"):
                names.append({"name": short_name(other["name"])})
                if other["guest_name"]:
                    names.append({"name": short_name(other["name"]) + " + guest"})
            result["going"] = names
        return result

    def listing(self, viewer, now, include_past):
        rows = self.db.all("SELECT * FROM trips ORDER BY starts_at, id")
        return [self.describe(t, viewer, now) for t in rows
                if include_past or clock.parse(t["starts_at"]) > now]

    def booked(self, member_id, now):
        """The trips still to come that a member is on or waiting for, soonest first."""
        rows = self.db.all(
            "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
            "WHERE b.member_id = ? AND NOT t.cancelled ORDER BY t.starts_at, t.id", member_id)
        entries = []
        for trip in rows:
            if clock.parse(trip["starts_at"]) <= now:
                continue
            entry = {key: trip[key] for key in ("id", "title", "starts_at", "meeting_point")}
            entry["status"] = self.current(trip, member_id, now)["status"]
            if entry["status"] != "going":  # an offer does not take away the place in line
                entry["position"] = self.standing(trip["id"], member_id)["position"]
            entries.append(entry)
        return entries

    def totals(self, now):
        """Added up over the trips that have not started and are not cancelled."""
        trips = [t for t in self.db.all("SELECT * FROM trips WHERE NOT cancelled")
                 if clock.parse(t["starts_at"]) > now]
        return {"upcoming_trips": len(trips),
                "places": sum(t["places"] for t in trips),
                "places_taken": sum(self.taken(t["id"]) for t in trips),
                "waiting": sum(len(self.bookings(t["id"], "waiting")) for t in trips)}

    # Mail

    def when(self, stamp):
        local = clock.parse(stamp).astimezone(self.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def reply_to(self, trip_id):
        emails = [self.accounts.get(i)["email"] for i in self.contact_ids(trip_id)]
        return emails or [self.accounts.club_contact()]

    def tell(self, kind, trip, member_id, **extra):
        member = self.accounts.get(member_id)
        if not member["active"]:
            return
        booking = self.booking(trip["id"], member_id)
        values = {"name": member["name"], "trip_title": trip["title"],
                  "trip_time": self.when(trip["starts_at"]),
                  "guest_name": (booking and booking["guest_name"]) or "no guest", **extra}
        self.mailer.queue(kind, member["email"], values, self.reply_to(trip["id"]),
                          trip["id"], member_id)

    def tell_contacts_of_late_dropout(self, trip, member):
        waiting = [f"- {b['name']} ({b['phone'] or 'no phone number'})"
                   + (f", with guest {b['guest_name']}" if b["guest_name"] else "")
                   for b in self.bookings(trip["id"], "waiting")]
        reply_to = self.reply_to(trip["id"])
        for address in reply_to:
            values = {"name": "organiser", "trip_title": trip["title"],
                      "trip_time": self.when(trip["starts_at"]), "dropped_name": member["name"],
                      "waiting_list": "\n".join(waiting) or "Nobody."}
            self.mailer.queue("late_dropout", address, values, reply_to, trip["id"])

    # The rules

    def is_late(self, trip, now):
        window = timedelta(hours=self.config["late_window_hours"])
        return now >= clock.parse(trip["starts_at"]) - window

    def _check_signups_open(self, trip, now):
        # In seconds, because a huge setting would overflow a timedelta.
        left = (clock.parse(trip["starts_at"]) - now).total_seconds()
        if left < self.config["signup_closes_hours"] * 3600:
            raise Refused(409, "signups_closed", "Sign-ups for this trip have closed.")

    def reminder_due(self, trip):
        day = clock.parse(trip["starts_at"]).astimezone(self.zone).date()
        day -= timedelta(days=self.config["reminder_days"])
        local = datetime.combine(day, time(self.config["reminder_hour"]), self.zone)
        return local.astimezone(timezone.utc)

    def settle(self, trip_id, now, freed=False):
        """Hand out or offer free places and send due reminders.

        freed says a place has just come free, so in the last hours everyone is told again.
        """
        trip = self.get(trip_id)
        if trip["cancelled"] or now >= clock.parse(trip["starts_at"]):
            return
        late = self.is_late(trip, now)
        if not late or self.free(trip) <= 0:
            self.db.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip_id)
            self.mailer.withdraw(["offer"], trip_id=trip_id)
        if not late:
            self._promote(trip, now)
        elif self.free(trip) > 0:
            for waiting in self.bookings(trip_id, "waiting"):
                if freed or not waiting["offered"]:
                    self.db.run("UPDATE bookings SET offered = 1 WHERE id = ?", waiting["id"])
                    self.tell("offer", trip, waiting["member_id"])
        self._remind(trip, now)

    def _promote(self, trip, now):
        """First come, first served; a pair that does not fit is passed over, not moved."""
        free = self.free(trip)
        for waiting in self.bookings(trip["id"], "waiting"):
            if size(waiting) <= free:
                free -= size(waiting)
                self.db.run("UPDATE bookings SET status = 'going' WHERE id = ?", waiting["id"])
                self.history.record(now, None, "promoted",
                                    self.accounts.get(waiting["member_id"]), trip["id"])
                self.mailer.withdraw(["waiting"], trip["id"], waiting["member_id"])
                self.tell("promoted", trip, waiting["member_id"])

    def _remind(self, trip, now):
        if now < self.reminder_due(trip):
            return
        for going in self.bookings(trip["id"], "going"):
            fresh = self.db.run("INSERT OR IGNORE INTO reminded VALUES (?,?,?)", trip["id"],
                                going["member_id"], trip["time_version"]).rowcount
            if fresh:
                self.tell("reminder", trip, going["member_id"])

    def settle_all(self, now):
        for row in self.db.all("SELECT id FROM trips WHERE NOT cancelled AND starts_at > ?",
                               clock.stamp(now)):
            self.settle(row["id"], now)

    # What members do (or organisers do for them)

    def open_trip(self, trip_id, now):
        trip = self.get(trip_id)
        if now >= clock.parse(trip["starts_at"]):
            raise Refused(409, "trip_started", "This trip has already started.")
        if trip["cancelled"]:
            raise Refused(409, "trip_cancelled", "This trip has been cancelled.")
        return trip

    def sign_up(self, trip_id, member, actor, guest, now):
        self.open_trip(trip_id, now)
        if guest is not None:
            guest = clean_text(guest, "guest's name")
        self.settle(trip_id, now)
        trip = self.get(trip_id)
        booking = self.booking(trip_id, member["id"])
        if booking:
            if guest and guest != booking["guest_name"]:
                self._set_guest(trip, booking, member, actor, guest, now)
            return self.standing(trip_id, member["id"])
        self._check_signups_open(trip, now)
        if guest:
            self._check_guests_allowed()
        need = 2 if guest else 1
        # In the last hours a free place goes to whoever accepts, so newcomers queue behind
        # anyone already waiting.
        queue_first = self.is_late(trip, now) and self.bookings(trip_id, "waiting")
        status = "going" if need <= self.free(trip) and not queue_first else "waiting"
        limit = trip["reserve_limit"]
        if (status == "waiting" and limit is not None
                and len(self.bookings(trip_id, "waiting")) >= limit):
            raise Refused(409, "waiting_list_full",
                          "There is no room on this trip or its waiting list for this booking.")
        self.db.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) "
                    "VALUES (?,?,?,?)", trip_id, member["id"], status, guest)
        self.history.record(now, actor, "signed_up", member, trip_id)
        if guest:
            self.history.record(now, actor, "guest_added", member, trip_id)
        if status == "going":
            self.tell("signed_up", trip, member["id"])
        else:
            position = self.standing(trip_id, member["id"])["position"]
            self.tell("waiting", trip, member["id"], position=position)
        self.settle(trip_id, now)
        return self.standing(trip_id, member["id"])

    def _check_guests_allowed(self):
        if self.config["guest_limit"] < 1:
            raise Refused(409, "guests_not_allowed", "Guests cannot be booked.")

    def _set_guest(self, trip, booking, member, actor, guest, now):
        """Add or rename the guest on an existing booking."""
        if not booking["guest_name"]:  # a new guest is a new sign-up; a new name is not
            self._check_signups_open(trip, now)
            self._check_guests_allowed()
            if booking["status"] == "going":
                late = self.is_late(trip, now)
                wanted = any(late or size(b) <= self.free(trip)
                             for b in self.bookings(trip["id"], "waiting"))
                if self.free(trip) < 1 or wanted:
                    raise Refused(409, "no_place_free", "There is no place free for a guest. "
                                  "Your booking has not changed.")
            elif self.free(trip) < 2:
                raise Refused(409, "no_place_free", "There are not two places free. "
                              "Your place on the waiting list has not changed.")
        self.db.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
        action = "guest_changed" if booking["guest_name"] else "guest_added"
        self.history.record(now, actor, action, member, trip["id"])
        self.tell("guest_changed", trip, member["id"])
        self.settle(trip["id"], now)

    def remove_guest(self, trip_id, member, actor, now):
        trip = self.open_trip(trip_id, now)
        booking = self.booking(trip_id, member["id"])
        if booking and booking["guest_name"]:
            self.db.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
            self.history.record(now, actor, "guest_removed", member, trip_id)
            self.tell("guest_changed", trip, member["id"])
            self.settle(trip_id, now, freed=booking["status"] == "going")
        return self.standing(trip_id, member["id"])

    def drop_out(self, trip_id, member, actor, now):
        trip = self.get(trip_id)
        if self.booking(trip_id, member["id"]) or now >= clock.parse(trip["starts_at"]):
            self.open_trip(trip_id, now)
            freed = self._leave(trip, member, actor, now)
            self.tell("dropped_out", trip, member["id"])
            self.settle(trip_id, now, freed=freed)
        return {"status": "none"}

    def _leave(self, trip, member, actor, now):
        """Take a member off a trip; True if that gave up a place (not just a queue spot)."""
        booking = self.booking(trip["id"], member["id"])
        if booking is None:
            return False
        self.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        self.history.record(now, actor, "dropped_out", member, trip["id"])
        self.mailer.withdraw(trip_id=trip["id"], member_id=member["id"])
        if booking["status"] == "going" and self.is_late(trip, now):
            self.tell_contacts_of_late_dropout(trip, member)
        return booking["status"] == "going"

    def release(self, member, actor, now):
        """Free a switched-off member's places on trips still to come, without emailing them."""
        # On a cancelled trip there is no place to hand on and nobody to warn: just forget the
        # booking, so that reopening the trip does not bring it back.
        for row in self.db.all(
                "SELECT t.id FROM trips t JOIN bookings b ON b.trip_id = t.id "
                "WHERE b.member_id = ? AND t.cancelled AND t.starts_at > ?",
                member["id"], clock.stamp(now)):
            self._forget(row["id"], member, actor, now)
        rows = self.db.all(
            "SELECT t.id FROM trips t JOIN bookings b ON b.trip_id = t.id "
            "WHERE b.member_id = ? AND NOT t.cancelled AND t.starts_at > ?",
            member["id"], clock.stamp(now))
        for row in rows:
            freed = self._leave(self.get(row["id"]), member, actor, now)
            self.settle(row["id"], now, freed=freed)

    def _forget(self, trip_id, member, actor, now):
        self.db.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                    trip_id, member["id"])
        self.history.record(now, actor, "dropped_out", member, trip_id)

    def accept(self, trip_id, member, actor, now):
        self.open_trip(trip_id, now)
        self.settle(trip_id, now)
        trip = self.get(trip_id)
        booking = self.booking(trip_id, member["id"])
        if booking is None:
            raise Refused(409, "not_waiting", "You are not on the waiting list for this trip.")
        if booking["status"] == "going":
            return {"status": "going"}
        free = self.free(trip)
        if not self.is_late(trip, now) or free < 1:
            raise Refused(409, "no_place_free", "There is no place free. "
                          "You are still on the waiting list.")
        if size(booking) > free:  # one place for a pair: the member goes, the guest cannot
            self.db.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
            self.history.record(now, actor, "guest_removed", member, trip_id)
        self.db.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?",
                    booking["id"])
        self.history.record(now, actor, "accepted", member, trip_id)
        self.mailer.withdraw(["offer", "waiting"], trip_id, member["id"])
        self.tell("signed_up", trip, member["id"])
        self.settle(trip_id, now)
        return {"status": "going"}

    # What organisers do to trips

    def _title(self, value):
        return clean_text(value, "title", 200)

    def _meeting_point(self, value):
        if not isinstance(value, str):
            raise invalid("The meeting point must be text.")
        return clean_text(value, "meeting point", 200, required=False)

    def _places(self, value):
        if type(value) is not int or not 1 <= value <= 10000:
            raise invalid("places must be a whole number, 1 or more.")
        return value

    def _reserve_limit(self, value):
        # The upper bound is only what the database can hold.
        if value is not None and (type(value) is not int or not 0 <= value < 2**62):
            raise invalid("reserve_limit must be a whole number, 0 or more, or null.")
        return value

    def _start(self, value, now):
        try:
            moment = clock.parse(value)
        except (AttributeError, ValueError, OverflowError):
            raise invalid("starts_at must be a time such as 2027-05-01T08:00:00Z.")
        if not now < moment or not 2000 <= moment.year <= 9000:
            raise invalid("starts_at must be in the future.")
        return clock.stamp(moment)

    def create(self, body, actor, now):
        title = self._title(body.get("title"))
        starts_at = self._start(body.get("starts_at"), now)
        places = self._places(body.get("places"))
        meeting_point = self._meeting_point(body.get("meeting_point", ""))
        reserve_limit = self._reserve_limit(body.get("reserve_limit"))
        trip_id = self.db.run(
            "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit) "
            "VALUES (?,?,?,?,?)",
            title, starts_at, places, meeting_point, reserve_limit).lastrowid
        self.db.run("INSERT INTO contacts VALUES (?,?)", trip_id, actor["id"])
        self.history.record(now, actor, "trip_created", trip_id=trip_id)
        return trip_id

    def copy(self, trip_id, body, actor, now):
        """A new trip like an old one (even a past or cancelled one), with nobody booked."""
        old = self.get(trip_id)
        starts_at = self._start(body.get("starts_at"), now)
        new_id = self.db.run(
            "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit) "
            "VALUES (?,?,?,?,?)", old["title"], starts_at, old["places"], old["meeting_point"],
            old["reserve_limit"]).lastrowid
        self.db.run("INSERT INTO contacts SELECT ?, member_id FROM contacts WHERE trip_id = ?",
                    new_id, trip_id)
        self.history.record(now, actor, "trip_created", trip_id=new_id)
        return new_id

    def _set_contacts(self, trip_id, ids):
        if not isinstance(ids, list):
            raise invalid("contacts must be a list of organiser ids.")
        self.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in ids:
            member = self.accounts.get(member_id)
            if not (member["organiser"] and member["active"]):
                raise invalid("Only organisers can be contacts for a trip.")
            self.db.run("INSERT OR IGNORE INTO contacts VALUES (?,?)", trip_id, member_id)

    def change(self, trip_id, body, actor, now):
        old = self.open_trip(trip_id, now)
        title = self._title(body["title"]) if "title" in body else old["title"]
        places = self._places(body["places"]) if "places" in body else old["places"]
        meeting_point = (self._meeting_point(body["meeting_point"])
                         if "meeting_point" in body else old["meeting_point"])
        reserve_limit = (self._reserve_limit(body["reserve_limit"])
                         if "reserve_limit" in body else old["reserve_limit"])
        starts_at = old["starts_at"]
        # Sending the current time back unchanged is not a change.
        if "starts_at" in body and body["starts_at"] != starts_at:
            starts_at = self._start(body["starts_at"], now)
        moved = starts_at != old["starts_at"]
        if "contacts" in body:
            self._set_contacts(trip_id, body["contacts"])
        self.db.run("UPDATE trips SET title = ?, places = ?, starts_at = ?, meeting_point = ?, "
                    "reserve_limit = ?, time_version = time_version + ? WHERE id = ?",
                    title, places, starts_at, meeting_point, reserve_limit, int(moved), trip_id)
        self.history.record(now, actor, "trip_changed", trip_id=trip_id)
        if moved:
            self.mailer.withdraw(["reminder", "time_changed"], trip_id=trip_id)
            trip = self.get(trip_id)
            for status in ("going", "waiting"):
                for booking in self.bookings(trip_id, status):
                    self.tell("time_changed", trip, booking["member_id"],
                              old_time=self.when(old["starts_at"]))
        self.settle(trip_id, now, freed=places > old["places"])

    def cancel(self, trip_id, actor, now):
        if self.get(trip_id)["cancelled"]:
            return  # a second click
        trip = self.open_trip(trip_id, now)
        self.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
        self.db.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip_id)
        self.history.record(now, actor, "trip_cancelled", trip_id=trip_id)
        # A reminder that has not gone yet is owed again if the trip is reopened.
        self.db.run("DELETE FROM reminded WHERE trip_id = ? AND time_version = ? AND member_id IN "
                    "(SELECT member_id FROM mail WHERE trip_id = ? AND kind = 'reminder' "
                    "AND retrying)", trip_id, trip["time_version"], trip_id)
        self.mailer.withdraw(trip_id=trip_id)
        for status in ("going", "waiting"):
            for booking in self.bookings(trip_id, status):
                self.tell("cancelled", trip, booking["member_id"])

    def reopen(self, trip_id, actor, now):
        """Put a cancelled trip back on, with the bookings it had."""
        trip = self.get(trip_id)
        if not trip["cancelled"]:
            return  # nothing to do, or a second click
        if now >= clock.parse(trip["starts_at"]):
            raise Refused(409, "trip_started",
                          "This trip's start time has passed, so it cannot be reopened.")
        self.db.run("UPDATE trips SET cancelled = 0 WHERE id = ?", trip_id)
        self.history.record(now, actor, "trip_reopened", trip_id=trip_id)
        self.mailer.withdraw(["cancelled"], trip_id=trip_id)
        for status in ("going", "waiting"):
            for booking in self.bookings(trip_id, status):
                member = self.accounts.get(booking["member_id"])
                if member["active"]:
                    self.tell("reopened", trip, member["id"])
                else:  # removed by an earlier version, which kept bookings on cancelled trips
                    self._forget(trip_id, member, actor, now)
        self.settle(trip_id, now)
