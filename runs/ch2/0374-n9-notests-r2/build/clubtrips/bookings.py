"""Who has a place: signing up, dropping out, the waiting list, offers and reminders.

Every function takes the open connection `conn`, so a change and its emails are saved together.
"""
from .clock import DAY, HOUR, reminder_time
from .db import all_rows, one, record
from .errors import Refused, bad


def need(signup):
    """Places a booking takes: the member, plus a guest if there is one."""
    return 2 if signup["guest_name"] else 1


class Bookings:
    def __init__(self, clock, config, mailer):
        self.clock = clock
        self.config = config
        self.mail = mailer

    # -- reading ------------------------------------------------------------

    def trip(self, conn, trip_id):
        row = one(conn, "SELECT * FROM trips WHERE id = ?", trip_id)
        if row is None:
            raise Refused("not_found", "There is no such trip.")
        return row

    def check_open(self, trip):
        if trip["starts_at"] <= self.clock.now():
            raise Refused("trip_started", "This trip has already started.")
        if trip["cancelled"]:
            raise Refused("trip_cancelled", "This trip has been cancelled.")

    def check_signups_open(self, trip):
        """Refuse anything that would add to the numbers after sign-ups have closed."""
        hours = self.config["signup_closes_hours"]
        if trip["starts_at"] - self.clock.now() < hours * HOUR:
            raise Refused("signups_closed", "Sign-ups for this trip have closed.")

    def _check_waiting_room(self, conn, trip):
        """Refuse a new waiting-list booking once the trip's limit is reached."""
        limit = trip["reserve_limit"]
        if limit is not None and len(self.signups(conn, trip["id"], "waiting")) >= limit:
            raise Refused(
                "waiting_list_full",
                "There is no place for you and the waiting list is full."
                if limit else "There is no place for you and this trip has no waiting list.",
            )

    def signups(self, conn, trip_id, status):
        """Bookings with this status, in the order they were made, with the member's details."""
        return all_rows(
            conn,
            "SELECT s.*, m.name, m.phone, m.email, m.hidden FROM signups s"
            " JOIN members m ON m.id = s.member_id"
            " WHERE s.trip_id = ? AND s.status = ? ORDER BY s.seq",
            trip_id, status,
        )

    def signup(self, conn, trip_id, member_id):
        return one(
            conn, "SELECT * FROM signups WHERE trip_id = ? AND member_id = ?", trip_id, member_id
        )

    def places_taken(self, conn, trip_id):
        return one(
            conn,
            "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) AS n FROM signups"
            " WHERE trip_id = ? AND status = 'going'",
            trip_id,
        )["n"]

    def free(self, conn, trip):
        """Places left. Negative if an organiser has reduced the places below those going."""
        return trip["places"] - self.places_taken(conn, trip["id"])

    def late(self, trip):
        return trip["starts_at"] - self.clock.now() <= self.config["late_window_hours"] * HOUR

    def position(self, conn, signup):
        return one(
            conn,
            "SELECT COUNT(*) AS n FROM signups WHERE trip_id = ? AND status = 'waiting'"
            " AND seq <= ?",
            signup["trip_id"], signup["seq"],
        )["n"]

    def can_accept(self, conn, trip, signup):
        return (
            signup["status"] == "waiting"
            and not trip["cancelled"]
            and trip["starts_at"] > self.clock.now()
            and self.late(trip)
            and need(signup) <= self.free(conn, trip)
        )

    def state(self, conn, trip, member_id):
        """The reply to a sign-up or drop-out: where this member now stands."""
        signup = self.signup(conn, trip["id"], member_id)
        if signup is None:
            return {"status": "not_going"}
        if signup["status"] == "going":
            return {"status": "going"}
        reply = {"status": "waiting", "position": self.position(conn, signup)}
        if self.can_accept(conn, trip, signup):
            reply["place_free"] = True
        return reply

    # -- actions ------------------------------------------------------------

    def sign_up(self, conn, actor, member, trip_id, guest_name):
        trip = self.trip(conn, trip_id)
        self.check_open(trip)
        if guest_name is not None:
            if not isinstance(guest_name, str):
                raise bad("guest_name must be text.")
            guest_name = " ".join(guest_name.split())[:100] or None
        if guest_name and self.config["guest_limit"] < 1:
            raise Refused("guest_limit", "Guests can't be brought on trips.")

        existing = self.signup(conn, trip_id, member["id"])
        if existing is not None:
            if guest_name:
                self._add_guest(conn, actor, member, trip, existing, guest_name)
            return self.state(conn, trip, member["id"])

        self.check_signups_open(trip)
        wanted = 2 if guest_name else 1
        # In the late window a free place belongs to the waiting list while anyone is on it.
        queue_first = self.late(trip) and self.signups(conn, trip_id, "waiting")
        status = "going" if not queue_first and wanted <= self.free(conn, trip) else "waiting"
        if status == "waiting":
            self._check_waiting_room(conn, trip)
        conn.execute(
            "INSERT INTO signups (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            (trip_id, member["id"], status, guest_name),
        )
        self._record(conn, actor, "signed_up", member["id"], trip_id)
        if status == "going":
            self.mail.queue(conn, "going", member, trip)
        else:
            position = self.position(conn, self.signup(conn, trip_id, member["id"]))
            self.mail.queue(conn, "waiting", member, trip, position=position)
        self.settle(conn, trip_id)
        return self.state(conn, trip, member["id"])

    def _add_guest(self, conn, actor, member, trip, signup, guest_name):
        if signup["guest_name"]:
            if signup["guest_name"].casefold() == guest_name.casefold():
                return
            raise Refused("guest_limit", "You can bring only one guest on a trip.")
        self.check_signups_open(trip)
        if signup["status"] == "going":
            reserved = self.late(trip) and self.signups(conn, trip["id"], "waiting")
            if reserved or self.free(conn, trip) < 1:
                raise Refused(
                    "no_room_for_guest",
                    "There is no room for a guest. Your own booking has not changed.",
                )
        conn.execute(
            "UPDATE signups SET guest_name = ?, offered = 0 WHERE seq = ?",
            (guest_name, signup["seq"]),
        )
        self._record(conn, actor, "guest_added", member["id"], trip["id"])
        self.mail.queue(conn, "guest_added", member, trip)
        self.settle(conn, trip["id"])

    def drop_out(self, conn, actor, member, trip_id, guest_only):
        """Succeeds even if there is nothing to drop, so that clicking twice does no harm."""
        trip = self.trip(conn, trip_id)
        self.check_open(trip)
        signup = self.signup(conn, trip_id, member["id"])
        if signup is None or (guest_only and not signup["guest_name"]):
            return self.state(conn, trip, member["id"])
        if guest_only:
            conn.execute("UPDATE signups SET guest_name = NULL WHERE seq = ?", (signup["seq"],))
            action, kind, what = "guest_removed", "guest_removed", "is no longer bringing a guest"
        else:
            conn.execute("DELETE FROM signups WHERE seq = ?", (signup["seq"],))
            action, kind, what = "dropped_out", "dropped_out", "has dropped out"
        self._record(conn, actor, action, member["id"], trip_id)
        self.mail.queue(conn, kind, member, trip)
        if signup["status"] == "going":
            self.tell_contacts(conn, trip, f"{member['name']} {what}.", member["id"])
        self.settle(conn, trip_id)
        return self.state(conn, trip, member["id"])

    def accept(self, conn, actor, member, trip_id):
        trip = self.trip(conn, trip_id)
        self.check_open(trip)
        signup = self.signup(conn, trip_id, member["id"])
        if signup is None:
            raise Refused("not_waiting", "You are not on the waiting list for this trip.")
        if signup["status"] == "going":
            return {"status": "going"}
        if not self.can_accept(conn, trip, signup):
            raise Refused(
                "place_gone",
                "There is no place free for you now. You are still on the waiting list.",
            )
        conn.execute(
            "UPDATE signups SET status = 'going', offered = 0 WHERE seq = ?", (signup["seq"],)
        )
        self._record(conn, actor, "accepted", member["id"], trip_id)
        self.mail.queue(conn, "going", member, trip)
        self.tell_contacts(
            conn, trip, f"{member['name']} has taken a place from the waiting list.", member["id"]
        )
        self.settle(conn, trip_id)
        return {"status": "going"}

    def release_member(self, conn, actor, member):
        """Free a removed member's places on trips still to come, without emailing them.

        That includes cancelled trips, which may yet be reopened.
        """
        trips = all_rows(
            conn,
            "SELECT t.*, s.status AS booking FROM trips t JOIN signups s ON s.trip_id = t.id"
            " WHERE s.member_id = ? AND t.starts_at > ?",
            member["id"], self.clock.now(),
        )
        for trip in trips:
            conn.execute(
                "DELETE FROM signups WHERE trip_id = ? AND member_id = ?",
                (trip["id"], member["id"]),
            )
            self._record(conn, actor, "dropped_out", member["id"], trip["id"])
            if trip["booking"] == "going" and not trip["cancelled"]:
                self.tell_contacts(
                    conn, trip, f"{member['name']} has left the club and so lost their place.",
                    member["id"],
                )
            self.settle(conn, trip["id"])

    # -- the rules that keep places filled ----------------------------------

    def settle(self, conn, trip_id):
        """Hand out or offer any free places. Safe to call at any time."""
        trip = self.trip(conn, trip_id)
        if trip["cancelled"] or trip["starts_at"] <= self.clock.now():
            return
        if self.late(trip):
            self._offer(conn, trip)
        else:
            self._promote(conn, trip)

    def _promote(self, conn, trip):
        """First come, first served; a pair that doesn't fit is passed over but keeps its spot."""
        conn.execute("UPDATE signups SET offered = 0 WHERE trip_id = ?", (trip["id"],))
        free = self.free(conn, trip)
        for signup in self.signups(conn, trip["id"], "waiting"):
            if need(signup) > free:
                continue
            free -= need(signup)
            conn.execute("UPDATE signups SET status = 'going' WHERE seq = ?", (signup["seq"],))
            self._record(conn, None, "promoted", signup["member_id"], trip["id"])
            self.mail.queue(conn, "promoted", _recipient(signup), trip)
            self.tell_contacts(
                conn, trip, f"{signup['name']} has moved up from the waiting list.",
                signup["member_id"],
            )

    def _offer(self, conn, trip):
        """Email everyone who could take a free place, and those whose offer has gone."""
        free = self.free(conn, trip)
        newly_offered = 0
        for signup in self.signups(conn, trip["id"], "waiting"):
            fits = need(signup) <= free
            if fits == bool(signup["offered"]):
                continue
            conn.execute("UPDATE signups SET offered = ? WHERE seq = ?", (fits, signup["seq"]))
            kind = "place_offered" if fits else "place_taken"
            self.mail.queue(conn, kind, _recipient(signup), trip)
            newly_offered += fits
        if newly_offered:
            self.tell_contacts(
                conn, trip,
                f"A place is free and has been offered to {newly_offered} on the waiting list.",
            )

    # -- news for organisers and timed work ---------------------------------

    def contacts_of(self, conn, trip):
        """The trip's contacts, or the club contact if it has none."""
        rows = all_rows(
            conn,
            "SELECT m.id, m.email, m.name FROM contacts c JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? AND m.active ORDER BY m.id",
            trip["id"],
        )
        if not rows and self.config["club_contact"]:
            rows = [{"id": None, "email": self.config["club_contact"], "name": "organiser"}]
        return rows

    def tell_contacts(self, conn, trip, news, about_id=None):
        if trip["starts_at"] - self.clock.now() > self.config["contact_notice_days"] * DAY:
            return
        for contact in self.contacts_of(conn, trip):
            self.mail.queue(conn, "contact_news", contact, trip, about_id=about_id, news=news)

    def run_timed_work(self, conn):
        """Everything that falls due by the clock alone, for every trip still to come."""
        now = self.clock.now()
        upcoming = all_rows(
            conn, "SELECT id FROM trips WHERE starts_at > ? AND NOT cancelled", now
        )
        for row in upcoming:
            self.settle(conn, row["id"])
            trip = self.trip(conn, row["id"])
            self._send_reminders(conn, trip, now)
            self._check_empty_place(conn, trip, now)

    def _send_reminders(self, conn, trip, now):
        due = reminder_time(
            trip["starts_at"], self.config["reminder_days"], self.config["reminder_hour"],
            self.config["zone"],
        )
        if now < due:
            return
        for signup in self.signups(conn, trip["id"], "going"):
            added = conn.execute(
                "INSERT OR IGNORE INTO reminders (trip_id, member_id) VALUES (?, ?)",
                (trip["id"], signup["member_id"]),
            ).rowcount
            if added:
                self.mail.queue(conn, "reminder", _recipient(signup), trip)

    def _check_empty_place(self, conn, trip, now):
        """Once, shortly before the start: tell the contacts if a wanted place is still empty."""
        due = trip["starts_at"] - self.config["empty_place_alert_hours"] * HOUR
        if trip["empty_checked"] or now < due:
            return
        conn.execute("UPDATE trips SET empty_checked = 1 WHERE id = ?", (trip["id"],))
        if self.free(conn, trip) > 0 and self.signups(conn, trip["id"], "waiting"):
            for contact in self.contacts_of(conn, trip):
                self.mail.queue(conn, "empty_place", contact, trip)

    def _record(self, conn, actor, action, member_id, trip_id):
        record(conn, self.clock.now(), actor["id"] if actor else None, action, member_id, trip_id)


def _recipient(signup):
    return {"id": signup["member_id"], "email": signup["email"], "name": signup["name"]}
