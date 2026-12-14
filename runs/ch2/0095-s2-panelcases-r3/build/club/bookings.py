"""Places, the waiting list and reminders: the club's booking rules.

A booking takes one place, or two with a guest, and a member and guest always
wait together. Outside the late window free places go to the waiting list by
themselves; inside it everyone waiting is emailed and the first to accept wins.

`settle` applies those rules and is safe to call at any time. It is called after
every change and also on a timer, because time alone can change the answer.

Every function here must be called inside a database transaction.
"""
from datetime import timedelta

from . import journal
from .clock import from_iso, local_text, reminder_due, to_iso
from .errors import Refused

NEED_TWO = "There is only one place and you need two."


def size(booking):
    return 2 if booking["guest_name"] else 1


def first_name(member):
    return member["name"].split()[0] if member["name"] else "there"


def full_name(member):
    return member["name"] or member["email"]


class Bookings:
    def __init__(self, db, config, mailbox):
        self.db, self.config, self.mailbox = db, config, mailbox

    # ---- looking things up

    def trip(self, trip_id):
        trip = self.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
        if trip is None:
            raise Refused("There is no such walk.", 404)
        return trip

    def open_trip(self, trip_id, now):
        """The trip, if it can still be changed, joined or left."""
        trip = self.trip(trip_id)
        if trip["cancelled"]:
            raise Refused("This walk has been cancelled.")
        if now >= from_iso(trip["starts_at"]):
            raise Refused("This walk has already started.")
        return trip

    def booking(self, trip_id, member_id):
        return self.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)

    def bookings(self, trip_id, status):
        return self.db.all("SELECT * FROM bookings WHERE trip_id = ? AND status = ? ORDER BY id", trip_id, status)

    def places_taken(self, trip_id):
        return sum(size(b) for b in self.bookings(trip_id, "going"))

    def free(self, trip):
        """Negative when the organiser has cut the places below the number going."""
        return trip["places"] - self.places_taken(trip["id"])

    def member(self, member_id):
        return self.db.one("SELECT * FROM members WHERE id = ?", member_id)

    def status(self, trip_id, member_id):
        waiting = [b["member_id"] for b in self.bookings(trip_id, "waiting")]
        if member_id in waiting:
            return {"status": "waiting", "position": waiting.index(member_id) + 1}
        return {"status": "going"}

    def late_from(self, trip):
        return from_iso(trip["starts_at"]) - timedelta(hours=self.config.late_window_hours)

    def is_late(self, trip, now):
        return now >= self.late_from(trip)

    # ---- email

    def when(self, moment):
        return local_text(moment, self.config.zone)

    def mail(self, kind, trip, member_id, now, topic="place", **extra):
        """Email a member about their booking."""
        member = self.member(member_id)
        booking = self.booking(trip["id"], member_id)
        guest = booking["guest_name"] if booking else None
        values = {
            "title": trip["title"],
            "when": self.when(from_iso(trip["starts_at"])),
            "first_name": first_name(member),
            "guest_name": guest or "",
            "guest_line": "",
            "standing": "",
            "position": "",
        }
        if booking:
            state = self.status(trip["id"], member_id)
            values["position"] = state.get("position", "")
            if state["status"] == "going":
                values["standing"] = "You both have a place." if guest else "You have a place."
                values["guest_line"] = f"{guest} is coming with you." if guest else ""
            else:
                who = "You are both" if guest else "You are"
                values["standing"] = f"{who} on the waiting list, at position {state['position']}."
                values["guest_line"] = f"{guest} is waiting with you." if guest else ""
        values.update(extra)
        self.mailbox.queue(kind, values, now, topic=topic, to_member=member_id, about=member_id, trip=trip)

    def tell_contacts(self, trip, member_id, news, now):
        """Late drop-outs: someone may need to phone round."""
        member = self.member(member_id)
        values = {"title": trip["title"], "when": self.when(from_iso(trip["starts_at"])),
                  "news": news, "phone": member["phone"] or "not known"}
        ids = [row["member_id"] for row in self.db.all("SELECT member_id FROM contacts WHERE trip_id = ?", trip["id"])]
        recipients = [{"to_member": i} for i in ids] or [{"to_address": self.mailbox.club_contact()}]
        for to in recipients:
            self.mailbox.queue("late_dropout", values, now, topic="notice", about=member_id, trip=trip, **to)

    # ---- the rules

    def settle(self, trip_id, now, actor=None):
        """Give out, hold or announce free places.

        `actor` is whoever made the change that led here. They get their own
        confirmation from the caller, so they are not told twice.
        """
        trip = self.trip(trip_id)
        if trip["cancelled"] or now >= from_iso(trip["starts_at"]):
            return
        if self.is_late(trip, now):
            self._announce(trip, now, actor)
        else:
            self._hand_out(trip, now, actor)

    def _set_hold(self, trip_id, member_id=None, until=None):
        self.db.run("UPDATE trips SET hold_member = ?, hold_until = ? WHERE id = ?",
                    member_id, to_iso(until) if until else None, trip_id)

    def _announce(self, trip, now, actor):
        """Late window: email everyone waiting when more places come free."""
        if trip["hold_member"] is not None:
            self._set_hold(trip["id"])
        free = self.free(trip)
        waiting = self.bookings(trip["id"], "waiting")
        if free <= 0:
            self.mailbox.discard(topic="offer", trip_id=trip["id"])
        if free <= 0 or not waiting:
            tell, free = [], 0
        elif free > trip["announced"]:
            tell = [b["member_id"] for b in waiting]
        else:
            # Someone who has just joined the list still needs to hear of the free place.
            tell = [b["member_id"] for b in waiting
                    if b["member_id"] == actor and not self._was_offered(trip, actor)]
        if free != trip["announced"]:
            self.db.run("UPDATE trips SET announced = ? WHERE id = ?", free, trip["id"])
        phrase = "is 1 free place" if free == 1 else f"are {free} free places"
        for member_id in tell:
            self.mail("place_free", trip, member_id, now, topic="offer", free_places=phrase)

    def _was_offered(self, trip, member_id):
        booking = self.booking(trip["id"], member_id)
        return self.db.one(
            "SELECT 1 FROM mail WHERE trip_id = ? AND about_member = ? AND kind = 'place_free'"
            " AND state != 'discarded' AND id > ?",
            trip["id"], member_id, booking["offer_floor"]) is not None

    def _hand_out(self, trip, now, actor):
        """Before the late window: first come, first served.

        Someone with a guest who does not fit is passed over, but keeps their
        place in the queue. If nobody who is waiting fits, the lone free place
        is held for the first of them, to take without the guest.
        """
        trip_id = trip["id"]
        if trip["announced"]:
            # The walk has been moved out of the late window.
            self.db.run("UPDATE trips SET announced = 0 WHERE id = ?", trip_id)
            self.mailbox.discard(topic="offer", trip_id=trip_id)
        hold, until = trip["hold_member"], trip["hold_until"]
        while True:
            free = self.free(trip)
            waiting = self.bookings(trip_id, "waiting")
            if hold is not None:
                held = next((b for b in waiting if b["member_id"] == hold), None)
                if held is not None and 0 < free < size(held):
                    if now < from_iso(until):
                        return
                    self.db.run("UPDATE bookings SET lapsed = 1 WHERE id = ?", held["id"])
                    waiting = self.bookings(trip_id, "waiting")
                hold = None
                self._set_hold(trip_id)
                self.mailbox.discard(topic="offer", trip_id=trip_id)
            if free <= 0:
                self.db.run("UPDATE bookings SET lapsed = 0 WHERE trip_id = ? AND lapsed", trip_id)
                self.mailbox.discard(topic="offer", trip_id=trip_id)
                return
            fits = next((b for b in waiting if size(b) <= free), None)
            if fits is not None:
                self._give_place(fits)
                if fits["member_id"] != actor:
                    self.mail("promoted", trip, fits["member_id"], now)
                continue
            next_up = next((b for b in waiting if not b["lapsed"]), None)
            if next_up is not None:
                deadline = min(now + timedelta(hours=self.config.claim_hours), self.late_from(trip))
                self._set_hold(trip_id, next_up["member_id"], deadline)
                self.mail("place_offered", trip, next_up["member_id"], now, topic="offer",
                          deadline=self.when(deadline))
            return

    def _give_place(self, booking):
        self.db.run("UPDATE bookings SET status = 'going', lapsed = 0 WHERE id = ?", booking["id"])
        for topic in ("offer", "reminder"):
            self.mailbox.discard(topic=topic, about=booking["member_id"], trip_id=booking["trip_id"])

    def remind(self, trip_id, now):
        """Each member with a place gets one reminder per start time."""
        trip = self.trip(trip_id)
        starts_at = from_iso(trip["starts_at"])
        due = reminder_due(starts_at, self.config.zone, self.config.reminder_days, self.config.reminder_hour)
        if trip["cancelled"] or not due <= now < starts_at:
            return
        unreminded = self.db.all(
            "SELECT member_id FROM bookings b WHERE trip_id = ? AND status = 'going' AND NOT EXISTS ("
            " SELECT 1 FROM mail WHERE trip_id = b.trip_id AND about_member = b.member_id"
            " AND kind = 'reminder' AND time_version = ? AND state != 'discarded') ORDER BY id",
            trip_id, trip["time_version"])
        for row in unreminded:
            self.mail("reminder", trip, row["member_id"], now, topic="reminder")

    def run_due(self, now):
        """All timed work. Safe to repeat."""
        self.db.run("UPDATE trips SET hold_member = NULL, hold_until = NULL"
                    " WHERE hold_member IS NOT NULL AND starts_at <= ?", to_iso(now))
        for row in self.db.all("SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?", to_iso(now)):
            self.settle(row["id"], now)
            self.remind(row["id"], now)

    # ---- what people do. `by` is the person acting, `member_id` the person booked.

    def sign_up(self, trip_id, member_id, by, now, change_guest=False, guest=None):
        """Join a trip, or change the guest on an existing booking."""
        trip = self.open_trip(trip_id, now)
        booking = self.booking(trip_id, member_id)
        if booking is None:
            self._join(trip, member_id, by, now, guest)
        elif change_guest and guest != booking["guest_name"]:
            self._change_guest(trip, booking, by, now, guest)
        self.remind(trip_id, now)
        return self.status(trip_id, member_id)

    def _check_guest_allowed(self):
        if self.config.guests_per_member < 1:
            raise Refused("The club does not allow guests at the moment.")

    def _join(self, trip, member_id, by, now, guest):
        if guest:
            self._check_guest_allowed()
        status = "waiting"
        if self.is_late(trip, now):
            # Straight in only if nobody already waiting could use a free place.
            free = self.free(trip)
            waiting = self.bookings(trip["id"], "waiting")
            if (2 if guest else 1) <= free and not any(size(b) <= free for b in waiting):
                status = "going"
        self.db.run("INSERT INTO bookings (trip_id, member_id, status, guest_name, offer_floor)"
                    " VALUES (?, ?, ?, ?, (SELECT COALESCE(MAX(id), 0) FROM mail))",
                    trip["id"], member_id, status, guest)
        journal.record(self.db, now, by, "signup", member_id, trip["id"], guest_name=guest)
        self.settle(trip["id"], now, actor=member_id)
        kind = "signed_up" if self.booking(trip["id"], member_id)["status"] == "going" else "waiting"
        if by != member_id:
            kind += "_by_organiser"
        self.mail(kind, trip, member_id, now)

    def _change_guest(self, trip, booking, by, now, guest):
        trip_id, member_id, old = trip["id"], booking["member_id"], booking["guest_name"]
        was_going = booking["status"] == "going"
        if guest and not old:
            self._check_guest_allowed()
            if was_going:
                free = self.free(trip)
                queued = any(size(b) <= free for b in self.bookings(trip_id, "waiting"))
                if free < 1 or trip["hold_member"] is not None or queued:
                    raise Refused("There is no free place for a guest. Your booking is unchanged.")
        self.db.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
        action = "add_guest" if not old else "rename_guest" if guest else "remove_guest"
        journal.record(self.db, now, by, action, member_id, trip_id, guest_name=guest, old_guest_name=old)
        self.mailbox.discard(topic="reminder", about=member_id, trip_id=trip_id)
        if was_going and not guest and self.is_late(trip, now):
            done = "dropped out" if by == member_id else "been taken off"
            name = full_name(self.member(member_id))
            self.tell_contacts(trip, member_id, f"{name}'s guest {old} has {done}", now)
        self.settle(trip_id, now, actor=member_id)
        promoted = not was_going and self.booking(trip_id, member_id)["status"] == "going"
        kind = {"add_guest": "guest_added", "rename_guest": "guest_renamed", "remove_guest": "guest_removed"}[action]
        if promoted:
            kind = "guest_removed_promoted"
        self.mail(kind, trip, member_id, now, old_guest_name=old or "")

    def accept(self, trip_id, member_id, by, now):
        """Take a free place that was offered by email."""
        trip = self.open_trip(trip_id, now)
        booking = self.booking(trip_id, member_id)
        if booking is None:
            raise Refused("You are not on the waiting list for this walk.")
        if booking["status"] == "going":
            return {"status": "going"}
        free = self.free(trip)
        dropped_guest = None
        if self.is_late(trip, now):
            if free <= 0:
                raise Refused("That place has already been taken. You are still on the waiting list.")
            if free < size(booking):
                raise Refused(NEED_TWO)
        elif trip["hold_member"] == member_id:
            # A held place is a single one, so the guest cannot come.
            dropped_guest = booking["guest_name"]
            self.db.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        elif trip["hold_member"] is not None:
            raise Refused("The free place is being held for someone else.")
        else:
            raise Refused("There is no free place to accept. You are still on the waiting list.")
        self._give_place(booking)
        journal.record(self.db, now, by, "accept", member_id, trip_id, old_guest_name=dropped_guest)
        self.settle(trip_id, now, actor=member_id)
        if dropped_guest:
            self.mail("guest_removed_promoted", trip, member_id, now, old_guest_name=dropped_guest)
        else:
            self.mail("signed_up" if by == member_id else "signed_up_by_organiser", trip, member_id, now)
        self.remind(trip_id, now)
        return {"status": "going"}

    def drop_out(self, trip_id, member_id, by, now):
        trip = self.open_trip(trip_id, now)
        booking = self.booking(trip_id, member_id)
        if booking is None:
            message = "You are not signed up for this walk." if by == member_id else "They are not signed up for this walk."
            raise Refused(message)
        self._remove(trip, booking)
        journal.record(self.db, now, by, "dropout", member_id, trip_id, guest_name=booking["guest_name"])
        self.mail("dropped_out" if by == member_id else "dropped_out_by_organiser", trip, member_id, now)
        if booking["status"] == "going" and self.is_late(trip, now):
            self._tell_of_leaver(trip, booking, now, taken_off=by != member_id)
        self.settle(trip_id, now, actor=member_id)

    def _tell_of_leaver(self, trip, booking, now, taken_off):
        name = full_name(self.member(booking["member_id"]))
        guest = booking["guest_name"]
        who, has = (f"{name} and their guest {guest}", "have") if guest else (name, "has")
        done = "been taken off" if taken_off else "dropped out"
        self.tell_contacts(trip, booking["member_id"], f"{who} {has} {done}", now)

    def _remove(self, trip, booking):
        self.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        for topic in ("place", "offer", "reminder", "time"):
            self.mailbox.discard(topic=topic, about=booking["member_id"], trip_id=trip["id"])

    def take_off_everything(self, member_id, by, now):
        """For a member being switched off. They are not emailed."""
        rows = self.db.all(
            "SELECT b.trip_id FROM bookings b JOIN trips t ON t.id = b.trip_id"
            " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?", member_id, to_iso(now))
        for row in rows:
            trip = self.trip(row["trip_id"])
            booking = self.booking(trip["id"], member_id)
            guest = booking["guest_name"]
            self._remove(trip, booking)
            journal.record(self.db, now, by, "taken_off", member_id, trip["id"], guest_name=guest)
            if booking["status"] == "going" and self.is_late(trip, now):
                self._tell_of_leaver(trip, booking, now, taken_off=True)
            self.settle(trip["id"], now, actor=member_id)
