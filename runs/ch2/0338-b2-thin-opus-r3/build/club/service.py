"""The club's rules: members, logging in, trips, places and the waiting list.

Everything here runs under one lock, so requests and the timed-work thread
never see each other half-way. Each public method is one database transaction;
emails are queued during it and only written to the outbox once it commits.

How places work (see README.md for the reasons):
- A booking is one member, optionally with one named guest. With a guest it
  needs two places, and the pair always has a place or waits together.
- When places free up more than `late_window_hours` before the start, waiting
  bookings are moved up automatically, in order, skipping any that do not fit.
- Inside that window nobody is moved up automatically. Everyone waiting whose
  booking fits is emailed, and the first to accept (POST .../accept) gets it.
  A new sign-up that fits a free place also takes it straight away.
- Lowering `places` never removes anyone; the trip just stays over-full.
"""

import re
import secrets
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from . import messages
from .clock import format_time, parse_time

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_TEXT = 2000


class ApiError(Exception):
    """A refused request. `status` is the HTTP status to answer with."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


# ---------------------------------------------------------------- validation

def _text(body, key, required=False, allow_empty=True, max_len=200):
    if key not in body or body[key] is None:
        if required:
            raise ApiError(400, f"'{key}' is required.")
        return None
    value = body[key]
    if not isinstance(value, str):
        raise ApiError(400, f"'{key}' must be text.")
    value = value.strip()
    if not value and not allow_empty:
        raise ApiError(400, f"'{key}' must not be empty.")
    if len(value) > max_len:
        raise ApiError(400, f"'{key}' is too long (at most {max_len} characters).")
    return value


def _email(body, key="email"):
    value = _text(body, key, required=True, allow_empty=False)
    value = value.lower()
    if not EMAIL_RE.match(value):
        raise ApiError(400, f"'{key}' is not a valid email address.")
    return value


def _bool(body, key, default):
    if key not in body or body[key] is None:
        return default
    if not isinstance(body[key], bool):
        raise ApiError(400, f"'{key}' must be true or false.")
    return body[key]


def _whole_number(value, key, minimum):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ApiError(400, f"'{key}' must be a whole number of at least {minimum}.")
    return value


def _time(body, key):
    try:
        return parse_time(body[key])
    except (ValueError, TypeError):
        raise ApiError(400, f"'{key}' must be a time like 2027-05-01T08:00:00Z.") from None


def short_name(name):
    """'Mary O'Brien' -> 'Mary O.'; a single name is shown as it is."""
    parts = name.split()
    if len(parts) < 2:
        return name.strip()
    return f"{parts[0]} {parts[-1][0].upper()}."


def _size(booking):
    return 2 if booking["guest_name"] else 1


# ------------------------------------------------------------------- service

class Club:
    def __init__(self, db, config, clock, outbox):
        self.db = db
        self.config = config
        self.clock = clock
        self.outbox = outbox
        self.tz = ZoneInfo(config["timezone"])
        self.lock = threading.RLock()
        self._mail = []

    # -- plumbing -----------------------------------------------------------

    @contextmanager
    def _transaction(self):
        """Run one unit of work; yields the current time. On success the
        database is committed and queued mail is sent, then timed work is
        caught up (so e.g. a late place gets its reminder at once)."""
        with self.lock:
            self._mail = []
            try:
                now = self.clock.now()
                yield now
                self._timed_work(now)
                self.db.commit()
            except BaseException:
                self.db.rollback()
                self._mail = []
                raise
            mail, self._mail = self._mail, []
            for message in mail:
                self.outbox.send(**message)

    def _send(self, to, kind, subject_and_body):
        if not to:
            print(f"warning: no address for a {kind!r} email; not sent", file=sys.stderr)
            return
        subject, body = subject_and_body
        self._mail.append({"to": to, "subject": subject, "body": body, "kind": kind})

    def _exec(self, sql, *args):
        return self.db.execute(sql, args)

    def _q(self, sql, *args):
        return self._exec(sql, *args).fetchall()

    def _one(self, sql, *args):
        return self._exec(sql, *args).fetchone()

    def _when(self, trip):
        return messages.describe_time(parse_time(trip["starts_at"]).astimezone(self.tz))

    @property
    def _club_name(self):
        return self.config["club_name"]

    def _late_window_start(self, starts):
        return starts - timedelta(hours=self.config["late_window_hours"])

    def reminder_time(self, starts):
        """`reminder_days` before the trip's date, at `reminder_hour`, club time."""
        local_day = starts.astimezone(self.tz).date() - timedelta(days=self.config["reminder_days"])
        local = datetime.combine(local_day, time(int(self.config["reminder_hour"])), tzinfo=self.tz)
        return local.astimezone(timezone.utc)

    # -- lookups ------------------------------------------------------------

    def _member(self, member_id):
        row = self._one("SELECT * FROM members WHERE id = ?", member_id)
        if row is None:
            raise ApiError(404, "No such member.")
        return row

    def _trip(self, trip_id):
        row = self._one("SELECT * FROM trips WHERE id = ?", trip_id)
        if row is None:
            raise ApiError(404, "No such trip.")
        return row

    def _booking(self, trip_id, member_id):
        return self._one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ? "
                         "AND status IN ('going', 'waiting')", trip_id, member_id)

    def _bookings(self, trip_id, status):
        return self._q("SELECT b.*, m.name, m.phone, m.email FROM bookings b "
                       "JOIN members m ON m.id = b.member_id "
                       "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", trip_id, status)

    def _taken(self, trip_id):
        row = self._one("SELECT COALESCE(SUM(CASE WHEN guest_name IS NULL THEN 1 ELSE 2 END), 0) "
                        "FROM bookings WHERE trip_id = ? AND status = 'going'", trip_id)
        return row[0]

    def _position(self, booking):
        row = self._one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' "
                        "AND id <= ?", booking["trip_id"], booking["id"])
        return row[0]

    def _status_reply(self, booking):
        reply = {"status": booking["status"], "guest_name": booking["guest_name"]}
        if booking["status"] == "waiting":
            reply["position"] = self._position(booking)
        return reply

    def _active_organisers(self):
        return self._one("SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1")[0]

    def _require_organiser(self, actor):
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can do this.")

    def _target(self, actor, body):
        """The member an action is for: the caller, or (organisers only) the
        member named by `member_id`, e.g. someone who phoned in."""
        member_id = body.get("member_id")
        if member_id is None or member_id == actor["id"]:
            return actor
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can act for another member.")
        _whole_number(member_id, "member_id", 1)
        member = self._member(member_id)
        if not member["active"]:
            raise ApiError(409, "That member has been removed from the club.")
        return member

    def _open_trip(self, trip_id, now, action):
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            raise ApiError(409, f"This trip has been cancelled, so you cannot {action}.")
        if now >= parse_time(trip["starts_at"]):
            raise ApiError(409, f"This trip has already started, so you cannot {action}.")
        return trip

    # -- logging in -----------------------------------------------------------

    def request_login(self, body):
        email = _email(body)
        with self._transaction() as now:
            self._exec("DELETE FROM login_tokens WHERE expires_at <= ?", format_time(now))
            member = self._one("SELECT * FROM members WHERE email = ? AND active = 1", email)
            # Unknown addresses get the same reply, so this cannot be used to
            # find out who is in the club.
            if member is not None:
                token = secrets.token_urlsafe(24)
                days = self.config["login_link_days"]
                self._exec("INSERT INTO login_tokens VALUES (?, ?, ?)", token, member["id"],
                                format_time(now + timedelta(days=days)))
                link = f"{self.config['login_url']}?token={token}"
                self._send(member["email"], "login",
                           messages.login_link(member["name"], link, days, self._club_name))
        return {"message": "If that address belongs to a member, a login link is on its way."}

    def login(self, body):
        token = _text(body, "token", required=True, allow_empty=False)
        with self._transaction() as now:
            member = self._one("SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
                               "WHERE t.token = ? AND t.expires_at > ? AND m.active = 1",
                               token, format_time(now))
            if member is None:
                raise ApiError(401, "This login link is not valid or has expired. Please ask for a new one.")
            session = secrets.token_urlsafe(32)
            self._exec("DELETE FROM sessions WHERE expires_at <= ?", format_time(now))
            self._exec("INSERT INTO sessions VALUES (?, ?, ?)", session, member["id"],
                            format_time(now + timedelta(days=self.config["session_days"])))
        return {"session": session, "member_id": member["id"],
                "organiser": bool(member["organiser"]), "name": member["name"]}

    def authenticate(self, session):
        with self.lock:
            now = self.clock.now()
            member = self._one("SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
                               "WHERE s.token = ? AND s.expires_at > ? AND m.active = 1",
                               session, format_time(now))
        if member is None:
            raise ApiError(401, "Please log in again.")
        return member

    def logout(self, session):
        with self._transaction():
            self._exec("DELETE FROM sessions WHERE token = ?", session)
        return {}

    # -- members --------------------------------------------------------------

    @staticmethod
    def _member_view(member):
        return {"id": member["id"], "email": member["email"], "name": member["name"],
                "phone": member["phone"], "organiser": bool(member["organiser"]),
                "active": bool(member["active"])}

    def ensure_first_organiser(self, email):
        """Create the first organiser on first start. If the address is already
        known it is left alone, so a later removal is not undone by a restart."""
        if not email:
            return
        email = email.strip().lower()
        with self._transaction() as now:
            if self._one("SELECT id FROM members WHERE email = ?", email) is None:
                self._exec("INSERT INTO members (email, name, phone, organiser, created_at) "
                                "VALUES (?, ?, '', 1, ?)", email, email.split("@")[0], format_time(now))

    def me(self, actor):
        return self._member_view(actor)

    def list_members(self, actor, include_removed):
        self._require_organiser(actor)
        with self.lock:
            rows = self._q("SELECT * FROM members " + ("" if include_removed else "WHERE active = 1 ")
                           + "ORDER BY name COLLATE NOCASE, id")
        return {"members": [self._member_view(m) for m in rows]}

    def get_member(self, actor, member_id):
        if member_id != actor["id"]:
            self._require_organiser(actor)
        with self.lock:
            return self._member_view(self._member(member_id))

    def _add_member(self, body, now):
        email = _email(body)
        name = _text(body, "name", required=True, allow_empty=False)
        phone = _text(body, "phone", max_len=50) or ""
        organiser = _bool(body, "organiser", False)
        existing = self._one("SELECT * FROM members WHERE email = ?", email)
        if existing is not None and existing["active"]:
            raise ApiError(409, "A member with this email address already exists.")
        if existing is not None:
            # Re-joining: switch the old record back on so their trip history
            # stays in one place.
            self._exec("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 "
                            "WHERE id = ?", name, phone, int(organiser), existing["id"])
            return existing["id"]
        cur = self._exec("INSERT INTO members (email, name, phone, organiser, created_at) "
                              "VALUES (?, ?, ?, ?, ?)", email, name, phone, int(organiser),
                              format_time(now))
        return cur.lastrowid

    def add_member(self, actor, body):
        self._require_organiser(actor)
        with self._transaction() as now:
            return {"id": self._add_member(body, now)}

    def import_members(self, actor, body):
        """Add many members at once. Good rows are added; bad rows are reported
        and skipped, so a spreadsheet can be fixed and the import run again."""
        self._require_organiser(actor)
        rows = body.get("members")
        if not isinstance(rows, list):
            raise ApiError(400, "'members' must be a list.")
        created, errors = [], []
        with self._transaction() as now:
            for index, row in enumerate(rows):
                try:
                    if not isinstance(row, dict):
                        raise ApiError(400, "Each member must be an object.")
                    created.append({"index": index, "id": self._add_member(row, now)})
                except ApiError as e:
                    errors.append({"index": index, "email": row.get("email") if isinstance(row, dict)
                                   else None, "error": e.message})
        return {"created": created, "errors": errors}

    def update_member(self, actor, member_id, body):
        self._require_organiser(actor)
        with self._transaction():
            member = self._member(member_id)
            if not member["active"]:
                raise ApiError(409, "That member has been removed. Add them again to switch them back on.")
            name = _text(body, "name", allow_empty=False)
            phone = _text(body, "phone", max_len=50)
            organiser = _bool(body, "organiser", None)
            email = _email(body) if body.get("email") is not None else None
            if email and email != member["email"] and \
                    self._one("SELECT id FROM members WHERE email = ?", email):
                raise ApiError(409, "Another member already has this email address.")
            if organiser is False and member["organiser"] and self._active_organisers() == 1:
                raise ApiError(409, "This is the last organiser; make someone else an organiser first.")
            self._exec(
                "UPDATE members SET name = COALESCE(?, name), phone = COALESCE(?, phone), "
                "email = COALESCE(?, email), organiser = COALESCE(?, organiser) WHERE id = ?",
                name, phone, email, None if organiser is None else int(organiser), member_id)
            if organiser is False:
                # Trip contacts are chosen from organisers.
                self._exec("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
            return self._member_view(self._member(member_id))

    def remove_member(self, actor, member_id):
        """Switch a member off: they cannot log in, their places on future trips
        are passed on, and past trips still show them."""
        self._require_organiser(actor)
        with self._transaction() as now:
            member = self._member(member_id)
            if not member["active"]:
                raise ApiError(404, "No such member.")
            if member["organiser"] and self._active_organisers() == 1:
                raise ApiError(409, "This is the last organiser; make someone else an organiser first.")
            self._exec("UPDATE members SET active = 0 WHERE id = ?", member_id)
            self._exec("DELETE FROM sessions WHERE member_id = ?", member_id)
            self._exec("DELETE FROM login_tokens WHERE member_id = ?", member_id)
            self._exec("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
            bookings = self._q(
                "SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id "
                "WHERE b.member_id = ? AND b.status IN ('going', 'waiting') "
                "AND t.cancelled = 0 AND t.starts_at > ?", member_id, format_time(now))
            for booking in bookings:
                self._set_status(booking["id"], "dropped", now)
                if booking["status"] == "going":
                    self._fill_places(self._trip(booking["trip_id"]), now)
        return {}

    # -- trips ----------------------------------------------------------------

    def _contacts_from(self, body):
        contacts = body["contacts"]
        if not isinstance(contacts, list):
            raise ApiError(400, "'contacts' must be a list of member ids.")
        ids = []
        for member_id in contacts:
            _whole_number(member_id, "contacts", 1)
            member = self._one("SELECT * FROM members WHERE id = ?", member_id)
            if member is None or not member["active"] or not member["organiser"]:
                raise ApiError(400, f"Contact {member_id} is not an organiser.")
            if member_id not in ids:
                ids.append(member_id)
        return ids

    def _set_contacts(self, trip_id, ids):
        self._exec("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
        for member_id in ids:
            self._exec("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)

    def create_trip(self, actor, body):
        self._require_organiser(actor)
        title = _text(body, "title", required=True, allow_empty=False)
        if "starts_at" not in body:
            raise ApiError(400, "'starts_at' is required.")
        starts = _time(body, "starts_at")
        places = _whole_number(body.get("places"), "places", 1)
        description = _text(body, "description", max_len=MAX_TEXT) or ""
        meeting_point = _text(body, "meeting_point") or ""
        with self._transaction() as now:
            if starts <= now:
                raise ApiError(400, "'starts_at' must be in the future.")
            contacts = self._contacts_from(body) if body.get("contacts") is not None else [actor["id"]]
            cur = self._exec(
                "INSERT INTO trips (title, description, meeting_point, starts_at, places, "
                "created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                title, description, meeting_point, format_time(starts), places, actor["id"],
                format_time(now))
            self._set_contacts(cur.lastrowid, contacts)
            return {"id": cur.lastrowid}

    def update_trip(self, actor, trip_id, body):
        self._require_organiser(actor)
        with self._transaction() as now:
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                raise ApiError(409, "This trip has been cancelled and cannot be changed.")
            if now >= parse_time(trip["starts_at"]):
                raise ApiError(409, "This trip has already started and cannot be changed.")

            changes = {}
            if body.get("title") is not None:
                changes["title"] = _text(body, "title", allow_empty=False)
            if body.get("description") is not None:
                changes["description"] = _text(body, "description", max_len=MAX_TEXT)
            if body.get("meeting_point") is not None:
                changes["meeting_point"] = _text(body, "meeting_point")
            if body.get("places") is not None:
                changes["places"] = _whole_number(body["places"], "places", 1)
            if body.get("starts_at") is not None:
                starts = _time(body, "starts_at")
                if starts <= now:
                    raise ApiError(400, "'starts_at' must be in the future.")
                changes["starts_at"] = format_time(starts)
            contacts = self._contacts_from(body) if body.get("contacts") is not None else None
            if not changes and contacts is None:
                raise ApiError(400, "Nothing to change. Send any of title, starts_at, places, "
                                    "description, meeting_point, contacts.")

            changes = {k: v for k, v in changes.items() if v != trip[k]}
            for key, value in changes.items():
                self._exec(f"UPDATE trips SET {key} = ? WHERE id = ?", value, trip_id)
            if contacts is not None:
                self._set_contacts(trip_id, contacts)
            if "starts_at" in changes:
                # Reminders and the empty-place check belong to the new time.
                self._exec("UPDATE bookings SET reminder_sent = 0 WHERE trip_id = ?", trip_id)
                self._exec("UPDATE trips SET empty_alert_sent = 0 WHERE id = ?", trip_id)

            updated = self._trip(trip_id)
            self._tell_about_changes(trip, updated, changes)
            if "starts_at" in changes or changes.get("places", 0) > trip["places"]:
                self._fill_places(updated, now)
            return self._trip_view(updated, actor, now, detail=True)

    def _tell_about_changes(self, old, new, changes):
        """Email everyone on the trip about changes that affect their plans.
        A new title or description alone is not worth an email."""
        notes = []
        if "starts_at" in changes:
            notes.append(f"It now starts on {self._when(new)} (was {self._when(old)}).")
        if "meeting_point" in changes:
            notes.append(f"The meeting point is now: {new['meeting_point'] or 'to be confirmed'}.")
        if not notes:
            return
        for status in ("going", "waiting"):
            for b in self._bookings(new["id"], status):
                self._send(b["email"], "trip_changed", messages.trip_changed(
                    b["name"], new, self._when(new), notes, status, self._club_name))

    def cancel_trip(self, actor, trip_id):
        self._require_organiser(actor)
        with self._transaction() as now:
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                return {}
            if now >= parse_time(trip["starts_at"]):
                raise ApiError(409, "This trip has already started and cannot be cancelled.")
            self._exec("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
            for status in ("going", "waiting"):
                for b in self._bookings(trip_id, status):
                    self._send(b["email"], "cancelled", messages.trip_cancelled(
                        b["name"], trip, self._when(trip), self._club_name))
        return {}

    def list_trips(self, actor, include_past):
        with self.lock:
            now = self.clock.now()
            if include_past:
                rows = self._q("SELECT * FROM trips ORDER BY starts_at, id")
            else:
                rows = self._q("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                               format_time(now))
            return {"trips": [self._trip_view(t, actor, now, detail=False) for t in rows]}

    def get_trip(self, actor, trip_id):
        with self.lock:
            now = self.clock.now()
            return self._trip_view(self._trip(trip_id), actor, now, detail=True)

    def _trip_view(self, trip, viewer, now, detail):
        taken = self._taken(trip["id"])
        waiting_count = self._one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? "
                                  "AND status = 'waiting'", trip["id"])[0]
        view = {
            "id": trip["id"],
            "title": trip["title"],
            "description": trip["description"],
            "meeting_point": trip["meeting_point"],
            "starts_at": trip["starts_at"],
            "places": trip["places"],
            "places_taken": taken,
            "places_free": max(0, trip["places"] - taken),
            "waiting_count": waiting_count,
            "cancelled": bool(trip["cancelled"]),
            "started": now >= parse_time(trip["starts_at"]),
        }
        mine = self._booking(trip["id"], viewer["id"])
        view["my_status"] = mine["status"] if mine else None
        view["my_guest_name"] = mine["guest_name"] if mine else None
        if mine and mine["status"] == "waiting":
            view["my_position"] = self._position(mine)
        if not detail:
            return view

        if viewer["organiser"]:
            def person(b):
                return {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                        "guest_name": b["guest_name"]}
            view["going"] = [person(b) for b in self._bookings(trip["id"], "going")]
            view["waiting"] = [person(b) for b in self._bookings(trip["id"], "waiting")]
            view["contacts"] = [{"member_id": c["id"], "name": c["name"]} for c in self._q(
                "SELECT m.id, m.name FROM trip_contacts c JOIN members m ON m.id = c.member_id "
                "WHERE c.trip_id = ? ORDER BY m.id", trip["id"])]
        elif mine and mine["status"] == "going":
            # Fellow walkers see names only, shortened; never phone numbers.
            view["going"] = [{"name": short_name(b["name"]),
                              "guest_name": short_name(b["guest_name"]) if b["guest_name"] else None}
                             for b in self._bookings(trip["id"], "going")]
        return view

    # -- places ---------------------------------------------------------------

    def _set_status(self, booking_id, status, now):
        self._exec("UPDATE bookings SET status = ?, updated_at = ? WHERE id = ?",
                        status, format_time(now), booking_id)

    def signup(self, actor, trip_id, body):
        """Sign up (or, for organisers, sign up `member_id`). Signing up again
        with `guest_name` adds or renames a guest; `guest_name: null` or "" on
        an existing booking removes the guest."""
        with self._transaction() as now:
            member = self._target(actor, body)
            for_someone_else = member["id"] != actor["id"]
            trip = self._open_trip(trip_id, now, "sign up")
            guest_given = "guest_name" in body
            guest = (_text(body, "guest_name", max_len=100) or None) if guest_given else None
            free = trip["places"] - self._taken(trip_id)
            booking = self._booking(trip_id, member["id"])

            if booking is not None:
                if not guest_given or guest == booking["guest_name"]:
                    return self._status_reply(booking)
                if booking["status"] == "going" and booking["guest_name"] is None and free < 1:
                    raise ApiError(409, "There is no free place for a guest on this trip. "
                                        "Your own place is unchanged.")
                self._exec("UPDATE bookings SET guest_name = ?, updated_at = ? WHERE id = ?",
                                guest, format_time(now), booking["id"])
                if for_someone_else:
                    self._send(member["email"], "booking_changed", messages.booking_changed_for_you(
                        member["name"], trip, self._when(trip), guest, self._club_name))
                if guest is None:
                    self._fill_places(trip, now)
                return self._status_reply(self._one("SELECT * FROM bookings WHERE id = ?", booking["id"]))

            # A new booking takes a place if it fits. Anyone waiting who would
            # fit has already been moved up or offered the place, so this
            # does not jump the queue; see the module notes.
            status = "going" if (2 if guest else 1) <= free else "waiting"
            cur = self._exec(
                "INSERT INTO bookings (trip_id, member_id, guest_name, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)", trip_id, member["id"], guest, status,
                format_time(now), format_time(now))
            booking = self._one("SELECT * FROM bookings WHERE id = ?", cur.lastrowid)
            reply = self._status_reply(booking)
            if for_someone_else:
                self._send(member["email"], "signup", messages.signed_up_for_you(
                    member["name"], trip, self._when(trip), status, reply.get("position"), guest,
                    self._club_name))
            return reply

    def dropout(self, actor, trip_id, body):
        with self._transaction() as now:
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now, "drop out")
            booking = self._booking(trip_id, member["id"])
            if booking is None:
                raise ApiError(409, "Not signed up for this trip.")
            self._set_status(booking["id"], "dropped", now)
            if member["id"] != actor["id"]:
                self._send(member["email"], "dropout", messages.dropped_for_you(
                    member["name"], trip, self._when(trip), self._club_name))
            if booking["status"] == "going":
                self._fill_places(trip, now)
        return {"status": "dropped"}

    def accept(self, actor, trip_id, body):
        """Take a free place from the waiting list (used in the late window,
        when places are offered rather than handed out)."""
        with self._transaction() as now:
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now, "accept a place")
            booking = self._booking(trip_id, member["id"])
            if booking is None:
                raise ApiError(409, "Not on the waiting list for this trip.")
            if booking["status"] == "going":
                return self._status_reply(booking)
            if _size(booking) > trip["places"] - self._taken(trip_id):
                raise ApiError(409, "Sorry, there is no free place for you now; someone may have "
                                    "taken it first. You are still on the waiting list.")
            self._set_status(booking["id"], "going", now)
            if member["id"] != actor["id"]:
                self._send(member["email"], "place_given", messages.accepted_for_you(
                    member["name"], trip, self._when(trip), booking["guest_name"], self._club_name))
            return {"status": "going", "guest_name": booking["guest_name"]}

    def _fill_places(self, trip, now):
        """Pass free places on to the waiting list after places free up."""
        starts = parse_time(trip["starts_at"])
        if trip["cancelled"] or now >= starts:
            return
        free = trip["places"] - self._taken(trip["id"])
        if free <= 0:
            return
        waiting = self._bookings(trip["id"], "waiting")
        when = self._when(trip)
        if now < self._late_window_start(starts):
            for b in waiting:
                if _size(b) <= free:
                    self._set_status(b["id"], "going", now)
                    free -= _size(b)
                    self._send(b["email"], "place_given", messages.place_given(
                        b["name"], trip, when, b["guest_name"], self._club_name))
        else:
            for b in waiting:
                if _size(b) <= free:
                    self._send(b["email"], "place_offer", messages.place_offer(
                        b["name"], trip, when, b["guest_name"], self._club_name))

    # -- timed work -----------------------------------------------------------

    def run_timed_work(self):
        """Called about every half second by the background thread."""
        with self._transaction():
            pass  # _transaction runs _timed_work

    def _timed_work(self, now):
        for trip in self._q("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
                            format_time(now)):
            starts = parse_time(trip["starts_at"])
            if now >= self.reminder_time(starts):
                for b in self._bookings(trip["id"], "going"):
                    if not b["reminder_sent"]:
                        self._send(b["email"], "reminder", messages.reminder(
                            b["name"], trip, self._when(trip), b["guest_name"], self._club_name))
                        self._exec("UPDATE bookings SET reminder_sent = 1 WHERE id = ?", b["id"])

            alert_at = starts - timedelta(hours=self.config["empty_place_alert_hours"])
            if not trip["empty_alert_sent"] and now >= alert_at:
                free = trip["places"] - self._taken(trip["id"])
                if free > 0:
                    self._alert_contacts(trip, free)
                    self._exec("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", trip["id"])

    def _alert_contacts(self, trip, free):
        waiting = self._one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting'",
                            trip["id"])[0]
        addresses = [r["email"] for r in self._q(
            "SELECT m.email FROM trip_contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id", trip["id"])]
        if not addresses:
            addresses = [self.config["club_contact"]]
        for address in addresses:
            self._send(address, "empty_place", messages.empty_place(
                trip, self._when(trip), free, waiting, self._club_name))
