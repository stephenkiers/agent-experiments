"""Trips, bookings, the waiting list, and what each person may see.

A place is "free" when `places` exceeds the places taken (a guest takes one).
Whenever free places or the start time change, `settle` applies the waiting-list
rules.
"""

from datetime import datetime, timedelta

from . import clock, members, validate
from .errors import Refused


class Trips:
    def __init__(self, config, mailer, fallback_contact):
        self.config = config
        self.mailer = mailer
        self.fallback_contact = config.club_contact or fallback_contact

    # ---- reading ---------------------------------------------------------

    def find(self, conn, trip_id):
        row = None
        if 0 < trip_id < 2**63:
            row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        if row is None:
            raise Refused(404, "There is no such trip.")
        return row

    def bookings(self, conn, trip_id, status=None):
        """Bookings in queue order, each with the member's details."""
        rows = conn.execute(
            "SELECT bookings.*, email, name, phone FROM bookings "
            "JOIN members ON members.id = bookings.member_id "
            "WHERE trip_id = ? ORDER BY bookings.id", (trip_id,),
        ).fetchall()
        return [r for r in rows if status in (None, r["status"])]

    def booking(self, conn, trip_id, member_id):
        for row in self.bookings(conn, trip_id):
            if row["member_id"] == member_id:
                return row
        return None

    def taken(self, conn, trip_id):
        return sum(size(b) for b in self.bookings(conn, trip_id, "going"))

    def free(self, conn, trip):
        """Free places; never negative, even when a trip is over-full."""
        return max(trip["places"] - self.taken(conn, trip["id"]), 0)

    def is_late(self, trip, now):
        window = timedelta(hours=self.config.late_window_hours)
        return now >= clock.parse(trip["starts_at"]) - window

    def contact_ids(self, conn, trip_id):
        return [r[0] for r in conn.execute(
            "SELECT member_id FROM contacts JOIN members ON members.id = member_id "
            "WHERE trip_id = ? AND active AND organiser ORDER BY member_id", (trip_id,))]

    def contact_emails(self, conn, trip_id, excluding=None):
        ids = self.contact_ids(conn, trip_id)
        if not ids:
            return [self.fallback_contact] if self.fallback_contact else []
        return [members.find(conn, i)["email"] for i in ids if i != excluding]

    def summary(self, conn, trip, viewer):
        data = {
            key: trip[key]
            for key in ("id", "title", "starts_at", "places", "description", "meeting_point")
        }
        data["places_taken"] = self.taken(conn, trip["id"])
        data["cancelled"] = bool(trip["cancelled"])
        mine = self.booking(conn, trip["id"], viewer["id"])
        data["my_status"] = mine["status"] if mine else None
        data["my_guest_name"] = mine["guest_name"] if mine else None
        if mine and mine["status"] == "waiting":
            data["my_position"] = self.position(conn, mine)
        return data

    def listing(self, conn, viewer, now, include_past):
        rows = conn.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
        return [
            self.summary(conn, trip, viewer) for trip in rows
            if include_past or trip["starts_at"] > clock.stamp(now)
        ]

    def detail(self, conn, trip_id, viewer):
        """One trip. Phone numbers and full names are for organisers only."""
        data = self.summary(conn, self.find(conn, trip_id), viewer)
        going = self.bookings(conn, trip_id, "going")
        if viewer["organiser"]:
            def entry(b):
                return {"member_id": b["member_id"], "name": b["name"],
                        "phone": b["phone"], "guest_name": b["guest_name"]}
            data["going"] = [entry(b) for b in going]
            data["waiting"] = [entry(b) for b in self.bookings(conn, trip_id, "waiting")]
            data["contacts"] = self.contact_ids(conn, trip_id)
        elif data["my_status"] == "going":
            data["going"] = [
                {"name": short_name(b["name"]),
                 "guest_name": short_name(b["guest_name"]) if b["guest_name"] else None}
                for b in going if b["member_id"] != viewer["id"]
            ]
        return data

    def position(self, conn, booking):
        queue = self.bookings(conn, booking["trip_id"], "waiting")
        return [b["id"] for b in queue].index(booking["id"]) + 1

    # ---- organisers setting trips up -------------------------------------

    def create(self, conn, organiser, body, now):
        trip_id = conn.execute(
            "INSERT INTO trips (title, starts_at, places, description, meeting_point) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                validate.text(body.get("title"), "title"),
                validate.future_time(body.get("starts_at"), now),
                validate.places(body.get("places")),
                validate.text(body.get("description"), "description", False, 5000),
                validate.text(body.get("meeting_point"), "meeting_point", False),
            ),
        ).lastrowid
        conn.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, organiser["id"]))
        return trip_id

    def change(self, conn, trip_id, body, now):
        old = self.find(conn, trip_id)
        if old["cancelled"]:
            raise Refused(409, "That trip has been cancelled.")
        started = old["starts_at"] <= clock.stamp(now)
        if started and ("starts_at" in body or "places" in body):
            raise Refused(409, "That trip has already started.")
        free_before = self.free(conn, old)

        new = dict(old)
        if "title" in body:
            new["title"] = validate.text(body["title"], "title")
        if "description" in body:
            new["description"] = validate.text(body["description"], "description", False, 5000)
        if "meeting_point" in body:
            new["meeting_point"] = validate.text(body["meeting_point"], "meeting_point", False)
        if "places" in body:
            new["places"] = validate.places(body["places"])
        if "starts_at" in body:
            new["starts_at"] = validate.future_time(body["starts_at"], now)
        if "contacts" in body:
            self.set_contacts(conn, trip_id, body["contacts"])
        conn.execute(
            "UPDATE trips SET title = :title, description = :description, "
            "meeting_point = :meeting_point, places = :places, starts_at = :starts_at "
            "WHERE id = :id", new,
        )

        moved = new["starts_at"] != old["starts_at"]
        if moved and now < self.reminder_time(new):
            conn.execute("DELETE FROM reminded WHERE trip_id = ?", (trip_id,))
        changes = []
        if new["title"] != old["title"]:
            changes.append(f"The name has changed from \"{old['title']}\".")
        if moved:
            changes.append(f"It now starts at a different time; it was {self.mailer.when(old['starts_at'])}.")
        if new["meeting_point"] != old["meeting_point"]:
            changes.append("The meeting point has changed.")
        if changes and not started:
            for b in self.bookings(conn, trip_id):
                self.mailer.about_trip(
                    conn, b, new, "trip_changed", "Trip changed", "\n".join(changes))
        self.settle(conn, trip_id, free_before, now)

    def set_contacts(self, conn, trip_id, ids):
        if not isinstance(ids, list):
            raise Refused(400, "'contacts' must be a list of organisers' member ids.")
        for member_id in ids:
            if not members.find(conn, member_id)["organiser"]:
                raise Refused(400, "Trip contacts must be organisers.")
        conn.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
        conn.executemany(
            "INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in set(ids)])

    def cancel(self, conn, trip_id, now):
        trip = self.find(conn, trip_id)
        if trip["cancelled"]:
            return
        if trip["starts_at"] <= clock.stamp(now):
            raise Refused(409, "That trip has already started.")
        conn.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
        for b in self.bookings(conn, trip_id):
            self.mailer.about_trip(
                conn, b, trip, "cancelled", "Trip cancelled", "This trip has been cancelled.")

    # ---- signing up and dropping out -------------------------------------

    def open_trip(self, conn, trip_id, now):
        trip = self.find(conn, trip_id)
        if trip["cancelled"]:
            raise Refused(409, "That trip has been cancelled.")
        if trip["starts_at"] <= clock.stamp(now):
            raise Refused(409, "That trip has already started.")
        return trip

    def signup(self, conn, trip_id, member, actor, body, now):
        """Book a place, or add, rename or remove the guest on a booking.

        Leaving `guest_name` out keeps the guest as it is; null removes them.
        """
        trip = self.open_trip(conn, trip_id, now)
        guest = body.get("guest_name")
        if guest is not None:
            guest = validate.text(guest, "guest_name")
        existing = self.booking(conn, trip_id, member["id"])
        if existing:
            if "guest_name" in body and guest != existing["guest_name"]:
                self.change_guest(conn, trip, existing, guest, actor, now)
        else:
            self.book(conn, trip, member, guest, actor, now)

        booking = self.booking(conn, trip_id, member["id"])
        if booking["status"] == "going":
            return {"status": "going"}
        return {"status": "waiting", "position": self.position(conn, booking)}

    def book(self, conn, trip, member, guest, actor, now):
        wanted = 2 if guest else 1
        fits = self.free(conn, trip) >= wanted
        # Late on, a free place may be on offer to people already waiting. A
        # newcomer then joins them, on the same first-to-accept terms.
        offered = fits and self.is_late(trip, now) and self.someone_fits(conn, trip)
        status = "going" if fits and not offered else "waiting"
        conn.execute(
            "INSERT INTO bookings (trip_id, member_id, guest_name, status) VALUES (?, ?, ?, ?)",
            (trip["id"], member["id"], guest, status),
        )
        booking = self.booking(conn, trip["id"], member["id"])
        who = f"You and {guest}" if guest else "You"
        by = "" if actor["id"] == member["id"] else " An organiser did this for you."
        if status == "going":
            self.mailer.about_trip(
                conn, booking, trip, "signup", "You're going",
                f"{who} have a place on this trip.{by}")
        elif offered:
            self.send_offer(conn, trip, booking)
        else:
            self.mailer.about_trip(
                conn, booking, trip, "waiting", "You're on the waiting list",
                f"{who} are number {self.position(conn, booking)} on the waiting list.{by}")

    def change_guest(self, conn, trip, booking, guest, actor, now):
        free_before = self.free(conn, trip)
        adding = guest is not None and booking["guest_name"] is None
        if adding and booking["status"] == "going":
            offered = self.is_late(trip, now) and self.someone_fits(conn, trip)
            if free_before < 1 or offered:
                raise Refused(
                    409, "There is no place free for a guest. Your own booking has not changed.")
        conn.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest, booking["id"]))
        message = f"Your guest is now {guest}." if guest else "Your guest has been taken off."
        if actor["id"] != booking["member_id"]:
            message += " An organiser did this for you."
        self.mailer.about_trip(conn, booking, trip, "guest", "Guest updated", message)
        self.settle(conn, trip["id"], free_before, now)
        # Without their guest, a waiting member may now fit a place already on
        # offer. `settle` has moved them up unless this is the late window.
        if (guest is None and booking["status"] == "waiting"
                and self.is_late(trip, now) and free_before == 1):
            self.send_offer(conn, trip, booking)

    def dropout(self, conn, trip_id, member, actor, now):
        trip = self.open_trip(conn, trip_id, now)
        booking = self.booking(conn, trip_id, member["id"])
        if booking is None:
            raise Refused(409, "There is no booking on this trip to drop.")
        by = "" if actor["id"] == member["id"] else " An organiser did this for you."
        self.mailer.about_trip(
            conn, booking, trip, "dropout", "You've dropped out",
            f"Your booking has been removed.{by}")
        self.release(conn, trip, booking, actor, now)

    def release(self, conn, trip, booking, actor, now):
        """Remove a booking and pass its places on."""
        free_before = self.free(conn, trip)
        conn.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
        if booking["status"] == "going" and not trip["cancelled"] and self.is_late(trip, now):
            self.mailer.to_organisers(
                conn, self.contact_emails(conn, trip["id"], excluding=actor["id"]),
                trip, "late_dropout", "Late drop-out",
                f"{booking['name']} is no longer coming, {size(booking)} place(s) given up.")
        self.settle(conn, trip["id"], free_before, now)

    def accept(self, conn, trip_id, member, actor, now):
        """Take a free place from the waiting list."""
        trip = self.open_trip(conn, trip_id, now)
        booking = self.booking(conn, trip_id, member["id"])
        if booking is None:
            raise Refused(409, "You are not on the waiting list for this trip.")
        if booking["status"] == "waiting":
            if self.free(conn, trip) < size(booking):
                raise Refused(409, "Sorry, there is no longer room. You are still on the waiting list.")
            message = "You have taken the free place."
            if actor["id"] != member["id"]:
                message = "An organiser has taken the free place for you."
            self.give_place(conn, trip, booking, "signup", "You're going", message)
        return {"status": "going"}

    def remove_member(self, conn, member_id, actor, now):
        """Switch a member off. Past trips keep their record."""
        member = members.find(conn, member_id)
        if member["organiser"]:
            members.require_another_organiser(conn, member_id)
        conn.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
        conn.execute("DELETE FROM tokens WHERE member_id = ?", (member_id,))
        conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
        upcoming = conn.execute(
            "SELECT trips.* FROM trips JOIN bookings ON trip_id = trips.id "
            "WHERE member_id = ? AND starts_at > ?", (member_id, clock.stamp(now)),
        ).fetchall()
        for trip in upcoming:
            self.release(conn, trip, self.booking(conn, trip["id"], member_id), actor, now)

    # ---- waiting list ----------------------------------------------------

    def someone_fits(self, conn, trip):
        free = self.free(conn, trip)
        return any(size(b) <= free for b in self.bookings(conn, trip["id"], "waiting"))

    def settle(self, conn, trip_id, free_before, now):
        """Apply the waiting-list rules after a change.

        Normally, waiting bookings move up in order; one too big for the space
        is passed over and keeps its position. In the late window nobody is
        moved: when more places come free, everyone who would fit is offered them.
        """
        trip = self.find(conn, trip_id)
        if trip["cancelled"] or trip["starts_at"] <= clock.stamp(now):
            return
        free = self.free(conn, trip)
        waiting = self.bookings(conn, trip_id, "waiting")
        if self.is_late(trip, now):
            if free > free_before:
                for b in waiting:
                    if size(b) <= free:
                        self.send_offer(conn, trip, b)
            return
        for b in waiting:
            if size(b) <= free:
                self.give_place(
                    conn, trip, b, "moved_up", "You have a place",
                    "A place came free and you have moved up from the waiting list.")
                free -= size(b)

    def give_place(self, conn, trip, booking, kind, subject, message):
        conn.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
        self.mailer.about_trip(conn, booking, trip, kind, subject, message)

    def send_offer(self, conn, trip, booking):
        self.mailer.about_trip(
            conn, booking, trip, "offer", "A place is free",
            "A place is free on this trip. The first person on the waiting list to "
            "accept it gets it. Log in to accept.")

    # ---- timed work ------------------------------------------------------

    def reminder_time(self, trip):
        day = clock.parse(trip["starts_at"]).astimezone(self.config.tz).date()
        day -= timedelta(days=self.config.reminder_days)
        return datetime(
            day.year, day.month, day.day, self.config.reminder_hour, tzinfo=self.config.tz)

    def run_due(self, conn, now):
        """Send whatever has fallen due. Safe to call as often as you like."""
        upcoming = conn.execute(
            "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", (clock.stamp(now),)
        ).fetchall()
        for trip in upcoming:
            if now >= self.reminder_time(trip):
                self.send_reminders(conn, trip)
            self.check_empty_places(conn, trip, now)

    def send_reminders(self, conn, trip):
        for b in self.bookings(conn, trip["id"], "going"):
            fresh = conn.execute(
                "INSERT OR IGNORE INTO reminded VALUES (?, ?)", (trip["id"], b["member_id"])
            ).rowcount
            if fresh:
                self.mailer.about_trip(
                    conn, b, trip, "reminder", "Reminder",
                    "This is a reminder that you have a place on this trip.")

    def check_empty_places(self, conn, trip, now):
        """Once, at the set time before the start, tell contacts of empty places."""
        ahead = timedelta(hours=self.config.empty_place_alert_hours)
        if (trip["alert_sent"] or trip["alert_checked_for"] == trip["starts_at"]
                or now < clock.parse(trip["starts_at"]) - ahead):
            return
        free = self.free(conn, trip)
        if free:
            waiting = len(self.bookings(conn, trip["id"], "waiting"))
            self.mailer.to_organisers(
                conn, self.contact_emails(conn, trip["id"]), trip,
                "empty_place", "Empty places",
                f"{free} place(s) still empty. Bookings on the waiting list: {waiting}.")
        conn.execute(
            "UPDATE trips SET alert_checked_for = ?, alert_sent = ? WHERE id = ?",
            (trip["starts_at"], bool(free), trip["id"]))


def size(booking):
    return 2 if booking["guest_name"] else 1


def short_name(name):
    """'Mary O'Brien' -> 'Mary O.'"""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else parts[0]
