"""Setting up, changing, cancelling and showing trips."""
from . import journal
from .clock import from_iso, to_iso
from .errors import Refused, bad
from .validate import email_key, text

MOST_PLACES = 10_000


def _title(value):
    return text(value, "title")


def _places(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MOST_PLACES:
        raise bad("Places must be a whole number, at least 1.")
    return value


def _start(value, now):
    try:
        moment = from_iso(value)
    except (ValueError, AttributeError, TypeError, OverflowError):
        raise bad("Please give a start time like 2027-05-15T09:00:00Z.") from None
    if moment <= now:
        raise bad("The start time must be in the future.")
    return to_iso(moment)


def display_name(member):
    """What other members see, such as 'Mary O.'."""
    if member["erased"]:
        return "Former member"
    words = member["name"].split()
    if not words:
        return "Organiser"
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


class Trips:
    def __init__(self, db, config, bookings, mailbox):
        self.db, self.config, self.bookings, self.mailbox = db, config, bookings, mailbox

    def _contact_ids(self, value):
        """Contacts may be given as member ids or email addresses."""
        if not isinstance(value, list):
            raise bad("Contacts must be a list of organisers.")
        ids = []
        for item in value:
            if isinstance(item, str):
                row = self.db.one("SELECT * FROM members WHERE email_key = ?", email_key(item))
            elif isinstance(item, int) and not isinstance(item, bool) and 0 < item < 2**62:
                row = self.db.one("SELECT * FROM members WHERE id = ?", item)
            else:
                row = None
            if row is None or not (row["organiser"] and row["active"]):
                raise bad("Only current organisers can be contacts.")
            if row["id"] not in ids:
                ids.append(row["id"])
        return ids

    def contacts(self, trip_id):
        rows = self.db.all("SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)
        return [row["member_id"] for row in rows]

    def create(self, body, by, now):
        title = _title(body.get("title"))
        starts_at = _start(body.get("starts_at"), now)
        places = _places(body.get("places"))
        trip_id = self.db.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                              title, starts_at, places).lastrowid
        self.db.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, by)
        journal.record(self.db, now, by, "create_trip", trip=trip_id, title=title, starts_at=starts_at, places=places)
        return trip_id

    def change(self, trip_id, body, by, now):
        trip = self.bookings.open_trip(trip_id, now)
        # Check everything before changing anything.
        changes = {}
        if "title" in body:
            changes["title"] = _title(body["title"])
        if "starts_at" in body:
            # Sending the current time back unchanged is not a change.
            changes["starts_at"] = _start(body["starts_at"], now)
        if "places" in body:
            changes["places"] = _places(body["places"])
        contacts = self._contact_ids(body["contacts"]) if "contacts" in body else None

        changes = {key: value for key, value in changes.items() if value != trip[key]}
        details = {}
        for column, value in changes.items():
            self.db.run(f"UPDATE trips SET {column} = ? WHERE id = ?", value, trip_id)
            details[f"{column}_from"], details[f"{column}_to"] = trip[column], value
        if contacts is not None and sorted(contacts) != self.contacts(trip_id):
            details["contacts_from"], details["contacts_to"] = self.contacts(trip_id), contacts
            self.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
            for member_id in contacts:
                self.db.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)
        if not details:
            return
        journal.record(self.db, now, by, "change_trip", trip=trip_id, **details)
        if "starts_at" in changes:
            self._moved(trip_id, from_iso(trip["starts_at"]), now)
        self.bookings.settle(trip_id, now)
        self.bookings.remind(trip_id, now)

    def _moved(self, trip_id, old_start, now):
        # A new start time means a new reminder, even if one has gone.
        self.db.run("UPDATE trips SET time_version = time_version + 1 WHERE id = ?", trip_id)
        self.mailbox.discard(topic="reminder", trip_id=trip_id)
        trip = self.bookings.trip(trip_id)
        for row in self.db.all("SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY id", trip_id):
            self.bookings.mail("time_changed", trip, row["member_id"], now, topic="time",
                               old_when=self.bookings.when(old_start))

    def cancel(self, trip_id, by, now):
        self.bookings.open_trip(trip_id, now)
        self.db.run("UPDATE trips SET cancelled = 1, hold_member = NULL, hold_until = NULL WHERE id = ?", trip_id)
        self.mailbox.discard(trip_id=trip_id)
        trip = self.bookings.trip(trip_id)
        for row in self.db.all("SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY id", trip_id):
            self.bookings.mail("cancelled", trip, row["member_id"], now, topic="cancel")
        journal.record(self.db, now, by, "cancel_trip", trip=trip_id)

    def listing(self, viewer, now, include_past):
        sql = "SELECT * FROM trips"
        args = []
        if not include_past:
            sql += " WHERE starts_at > ?"
            args.append(to_iso(now))
        return [self._view(trip, viewer) for trip in self.db.all(sql + " ORDER BY starts_at, id", *args)]

    def show(self, trip_id, viewer):
        trip = self.bookings.trip(trip_id)
        view = self._view(trip, viewer)
        going = self.bookings.bookings(trip_id, "going")
        if viewer["organiser"]:
            view["going"] = [self._person(b) for b in going]
            view["waiting"] = [self._person(b) for b in self.bookings.bookings(trip_id, "waiting")]
            view["contacts"] = self.contacts(trip_id)
        elif view["my_status"] == "going":
            view["going"] = [
                display_name(self.bookings.member(b["member_id"])) + (" + guest" if b["guest_name"] else "")
                for b in going if b["member_id"] != viewer["id"]
            ]
        return view

    def _person(self, booking):
        """For organisers only: it has the phone number."""
        member = self.bookings.member(booking["member_id"])
        return {"member_id": member["id"], "name": member["name"] or member["email"],
                "phone": member["phone"], "guest_name": booking["guest_name"]}

    def _view(self, trip, viewer):
        starts_at = from_iso(trip["starts_at"])
        view = {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "starts_at_local": f"{starts_at.astimezone(self.config.zone):%Y-%m-%d %H:%M}",
            "places": trip["places"],
            "places_taken": self.bookings.places_taken(trip["id"]),
            "cancelled": bool(trip["cancelled"]),
            "my_status": None,
        }
        booking = self.bookings.booking(trip["id"], viewer["id"])
        if booking:
            view.update({"my_status": booking["status"], "guest_name": booking["guest_name"]})
            if booking["status"] == "waiting":
                view["position"] = self.bookings.status(trip["id"], viewer["id"])["position"]
        if trip["hold_member"] == viewer["id"]:
            view["held_for_you_until"] = trip["hold_until"]
        return view
