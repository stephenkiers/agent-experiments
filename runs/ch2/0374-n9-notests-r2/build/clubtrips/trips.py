"""Setting up, changing, cancelling, reopening and showing trips."""
from .clock import club_time, iso, parse
from .db import all_rows, one, record
from .errors import Refused, bad

MAX_PLACES = 10000
MAX_RESERVE_LIMIT = 1_000_000_000  # keeps it within what the database holds


def _title(value):
    title = " ".join(value.split()) if isinstance(value, str) else ""
    if not title or len(title) > 200:
        raise bad("A title is needed, of no more than 200 characters.")
    return title


def _places(value):
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise bad(f"places must be a whole number from 1 to {MAX_PLACES}.")
    return value


def _reserve_limit(value):
    if value is None or (type(value) is int and 0 <= value <= MAX_RESERVE_LIMIT):
        return value
    raise bad(f"reserve_limit must be a whole number from 0 to {MAX_RESERVE_LIMIT}, or null.")


def _text(value, field):
    if not isinstance(value, str) or len(value) > 5000:
        raise bad(f"{field} must be text of no more than 5000 characters.")
    return value


def _meeting_point(value):
    """One line: line breaks and runs of spaces become a single space. Empty clears it."""
    if isinstance(value, str):
        line = " ".join(value.split())
        if len(line) <= 200:
            return line
    raise bad("meeting_point must be text of no more than 200 characters.")


def short_name(name):
    """'Mary Olsen' becomes 'Mary O.', which is all other members see."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


class Trips:
    def __init__(self, clock, config, mailer, bookings):
        self.clock = clock
        self.config = config
        self.mail = mailer
        self.bookings = bookings

    def _start(self, value):
        try:
            starts_at = parse(value)
        except ValueError:
            raise bad("starts_at must be a time like 2027-05-01T08:00:00Z.")
        if starts_at <= self.clock.now():
            raise bad("The start time must be in the future.")
        return starts_at

    def _fields(self, data):
        """The checked values of those trip fields that were given."""
        checks = {
            "title": _title,
            "starts_at": self._start,
            "places": _places,
            "reserve_limit": _reserve_limit,
            "meeting_point": _meeting_point,
            "description": lambda v: _text(v, "description"),
        }
        return {name: check(data[name]) for name, check in checks.items() if name in data}

    def create(self, conn, actor, data):
        missing = [name for name in ("title", "starts_at", "places") if name not in data]
        if missing:
            raise bad(f"A trip needs: {', '.join(missing)}.")
        fields = self._fields(data)
        columns = ", ".join(fields)
        marks = ", ".join("?" * len(fields))
        trip_id = conn.execute(
            f"INSERT INTO trips ({columns}) VALUES ({marks})", tuple(fields.values())
        ).lastrowid
        conn.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, actor["id"]))
        record(conn, self.clock.now(), actor["id"], "trip_created", trip_id=trip_id)
        return trip_id

    def copy(self, conn, actor, trip_id, data):
        """A new trip like an earlier one, at a new time, with nobody booked on it.

        Past and cancelled trips can be copied. The contacts are the original's, not the copier's.
        """
        self.bookings.trip(conn, trip_id)  # 404 before looking at the body
        starts_at = self._start(data.get("starts_at"))
        new_id = conn.execute(
            "INSERT INTO trips"
            " (title, starts_at, places, meeting_point, description, reserve_limit)"
            " SELECT title, ?, places, meeting_point, description, reserve_limit"
            " FROM trips WHERE id = ?",
            (starts_at, trip_id),
        ).lastrowid
        conn.execute(
            "INSERT INTO contacts SELECT ?, member_id FROM contacts WHERE trip_id = ?",
            (new_id, trip_id),
        )
        record(conn, self.clock.now(), actor["id"], "trip_created", trip_id=new_id)
        return new_id

    def change(self, conn, actor, trip_id, data):
        trip = self.bookings.trip(conn, trip_id)
        self.bookings.check_open(trip)
        fields = self._fields_for_change(trip, data)
        changes = {k: v for k, v in fields.items() if trip[k] != v}
        contacts_changed = "contacts" in data and self._set_contacts(conn, trip_id, data["contacts"])
        if not changes and not contacts_changed:
            return

        if changes:
            columns = ", ".join(f"{column} = ?" for column in changes)  # fixed names, from _fields
            conn.execute(f"UPDATE trips SET {columns} WHERE id = ?", (*changes.values(), trip_id))
        record(conn, self.clock.now(), actor["id"], "trip_changed", trip_id=trip_id)

        if "starts_at" in changes:
            # The new time needs a fresh reminder, fresh offers and a fresh empty-place check.
            conn.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))
            conn.execute("UPDATE signups SET offered = 0 WHERE trip_id = ?", (trip_id,))
            conn.execute("UPDATE trips SET empty_checked = 0 WHERE id = ?", (trip_id,))
            old = club_time(trip["starts_at"], self.config["zone"])
            self._email_everyone(conn, trip_id, "time_changed", old_starts_at=old)
        self.bookings.settle(conn, trip_id)

    def _fields_for_change(self, trip, data):
        # Sending back the current start time unchanged is not an attempt to move the trip.
        if "starts_at" in data:
            try:
                if parse(data["starts_at"]) == trip["starts_at"]:
                    data = {k: v for k, v in data.items() if k != "starts_at"}
            except ValueError:
                pass
        # Likewise a meeting point saved when longer text was allowed.
        if "meeting_point" in data and data["meeting_point"] == trip["meeting_point"]:
            data = {k: v for k, v in data.items() if k != "meeting_point"}
        return self._fields(data)

    def _set_contacts(self, conn, trip_id, wanted):
        """Replace the contacts list. Returns whether it changed."""
        if not isinstance(wanted, list) or not all(type(i) is int for i in wanted):
            raise bad("contacts must be a list of organiser member ids.")
        organisers = {
            r["id"] for r in all_rows(conn, "SELECT id FROM members WHERE organiser AND active")
        }
        if set(wanted) - organisers:
            raise bad("Only current organisers can be a trip's contacts.")
        if set(wanted) == set(self._contact_ids(conn, trip_id)):
            return False
        conn.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
        conn.executemany(
            "INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in set(wanted)]
        )
        return True

    def cancel(self, conn, actor, trip_id, reason):
        trip = self.bookings.trip(conn, trip_id)
        if trip["cancelled"]:
            return
        self.bookings.check_open(trip)
        if reason is not None:
            reason = _text(reason, "reason").strip() or None
        conn.execute(
            "UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", (reason, trip_id)
        )
        record(conn, self.clock.now(), actor["id"], "trip_cancelled", trip_id=trip_id)
        self.mail.discard_unsent(conn, trip_id, "reopened")
        self._email_everyone(conn, trip_id, "cancelled", reason=reason or "none given")

    def reopen(self, conn, actor, trip_id):
        """Put a cancelled trip back on, with its bookings as they were."""
        trip = self.bookings.trip(conn, trip_id)
        if not trip["cancelled"]:
            return
        if trip["starts_at"] <= self.clock.now():
            raise Refused("trip_started", "This trip's start time has passed, so it can't be reopened.")
        # Offers made before the cancellation no longer stand, so free places are offered afresh.
        conn.execute(
            "UPDATE trips SET cancelled = 0, cancel_reason = NULL WHERE id = ?", (trip_id,)
        )
        conn.execute("UPDATE signups SET offered = 0 WHERE trip_id = ?", (trip_id,))
        # Earlier versions kept the bookings of members removed while a trip was cancelled.
        conn.execute(
            "DELETE FROM signups WHERE trip_id = ?"
            " AND member_id IN (SELECT id FROM members WHERE NOT active)",
            (trip_id,),
        )
        self.mail.discard_unsent(conn, trip_id, "cancelled")
        record(conn, self.clock.now(), actor["id"], "trip_reopened", trip_id=trip_id)
        self._email_everyone(conn, trip_id, "reopened")
        self.bookings.settle(conn, trip_id)

    def _email_everyone(self, conn, trip_id, kind, **fields):
        """Email all those going or waiting."""
        trip = self.bookings.trip(conn, trip_id)
        for status in ("going", "waiting"):
            for s in self.bookings.signups(conn, trip_id, status):
                member = {"id": s["member_id"], "email": s["email"], "name": s["name"]}
                self.mail.queue(conn, kind, member, trip, **fields)

    # -- numbers for the committee ------------------------------------------

    def stats(self, conn):
        """Totals for the membership and for trips not yet started or cancelled."""
        members = one(conn, "SELECT COUNT(*) AS n FROM members WHERE active")["n"]
        trips = all_rows(
            conn, "SELECT id, places FROM trips WHERE starts_at > ? AND NOT cancelled",
            self.clock.now(),
        )
        return {
            "members": members,
            "upcoming_trips": len(trips),
            "places": sum(t["places"] for t in trips),
            "places_taken": sum(self.bookings.places_taken(conn, t["id"]) for t in trips),
            "waiting": sum(len(self.bookings.signups(conn, t["id"], "waiting")) for t in trips),
        }

    # -- showing trips ------------------------------------------------------

    def listing(self, conn, viewer, include_past):
        after = float("-inf") if include_past else self.clock.now()
        rows = all_rows(conn, "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", after)
        return [self._summary(conn, viewer, row) for row in rows]

    def booked(self, conn, viewer):
        """The viewer's bookings on trips still to come, soonest first."""
        trips = all_rows(
            conn,
            "SELECT t.* FROM trips t JOIN signups s ON s.trip_id = t.id"
            " WHERE s.member_id = ? AND t.starts_at > ? AND NOT t.cancelled"
            " ORDER BY t.starts_at, t.id",
            viewer["id"], self.clock.now(),
        )
        return [self._booked_entry(conn, viewer, trip) for trip in trips]

    def _booked_entry(self, conn, viewer, trip):
        entry = {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": iso(trip["starts_at"]),
            "meeting_point": trip["meeting_point"],
            "status": self._me(conn, viewer, trip)["status"],
        }
        if entry["status"] != "going":
            # Someone offered a place is still on the waiting list until they accept it.
            signup = self.bookings.signup(conn, trip["id"], viewer["id"])
            entry["position"] = self.bookings.position(conn, signup)
        return entry

    def detail(self, conn, viewer, trip_id):
        trip = self.bookings.trip(conn, trip_id)
        view = self._summary(conn, viewer, trip)
        going = self.bookings.signups(conn, trip_id, "going")
        if viewer["organiser"]:
            waiting = self.bookings.signups(conn, trip_id, "waiting")
            view["going"] = [_full_entry(s) for s in going]
            view["waiting"] = [_full_entry(s) for s in waiting]
        elif view["me"]["status"] == "going":
            view["going"] = [
                {"name": short_name(s["name"]) + (" + guest" if s["guest_name"] else "")}
                for s in going
                if not s["hidden"] and s["member_id"] != viewer["id"]
            ]
        return view

    def _summary(self, conn, viewer, trip):
        return {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": iso(trip["starts_at"]),
            "places": trip["places"],
            "reserve_limit": trip["reserve_limit"],
            "places_taken": self.bookings.places_taken(conn, trip["id"]),
            "meeting_point": trip["meeting_point"],
            "description": trip["description"],
            "contacts": self._contact_ids(conn, trip["id"]),
            "cancelled": bool(trip["cancelled"]),
            "cancel_reason": trip["cancel_reason"],
            "me": self._me(conn, viewer, trip),
        }

    def _me(self, conn, viewer, trip):
        signup = self.bookings.signup(conn, trip["id"], viewer["id"])
        if signup is None:
            return {"status": "none"}
        if self.bookings.can_accept(conn, trip, signup):
            return {"status": "offered"}
        if signup["status"] == "waiting":
            return {"status": "waiting", "position": self.bookings.position(conn, signup)}
        return {"status": "going"}

    def _contact_ids(self, conn, trip_id):
        return [r["member_id"] for r in all_rows(
            conn, "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id
        )]


def _full_entry(signup):
    return {
        "member_id": signup["member_id"], "name": signup["name"], "phone": signup["phone"],
        "guest_name": signup["guest_name"],
    }


def read_log(conn):
    """The record of actions, naming people by their current email address."""
    rows = all_rows(
        conn,
        "SELECT l.*, b.email AS by_email, b.erased AS by_erased,"
        " m.email AS member_email, m.erased AS member_erased FROM log l"
        " LEFT JOIN members b ON b.id = l.by_id LEFT JOIN members m ON m.id = l.member_id"
        " ORDER BY l.id",
    )
    return [
        {
            "at": iso(r["at"]),
            "by": "Former member" if r["by_erased"] else r["by_email"],
            "action": r["action"],
            "member": "Former member" if r["member_erased"] else r["member_email"],
            "trip_id": r["trip_id"],
        }
        for r in rows
    ]
