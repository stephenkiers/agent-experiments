"""The club's rules: members, logging in, trips, bookings, waiting lists and timed mail.

Every public method takes the lock, reads the clock once, does its work and saves.
Validation happens before anything is changed, so a refused call leaves no trace.

Bookings
--------
A booking is one member plus, optionally, one named guest. Member and guest are one unit:
they hold places together or wait together. `status` is "going" or "waiting"; the waiting
order is the `seq` order (a new booking always goes to the back).

Places freeing up (see `_settle`)
---------------------------------
* Outside the late window, waiting bookings are moved up in order as places allow. A booking
  that needs two places when only one is free is skipped and keeps its place in the queue.
* Inside the late window (the last `late_window_hours` before the start) nobody is moved up.
  Everyone waiting who would fit is emailed, and the first to `accept` gets the place. Anyone
  else signing up while a place is free also gets it straight away: first come, first served.
"""

import contextlib
import logging
import re
import secrets
import threading
from datetime import datetime, time, timedelta

from .messages import Messages
from .timeutil import format_time, parse_time

log = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_TEXT = 200
MAX_LONG_TEXT = 4000


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def _bad(message):
    return ApiError(400, message)


# --- small validation helpers ------------------------------------------------------------------

def _text(body, key, required=False, limit=MAX_TEXT, default=None):
    if key not in body or body[key] is None:
        if required:
            raise _bad(f"'{key}' is required")
        return default
    value = body[key]
    if not isinstance(value, str):
        raise _bad(f"'{key}' must be text")
    value = value.strip()
    if required and not value:
        raise _bad(f"'{key}' must not be empty")
    if len(value) > limit:
        raise _bad(f"'{key}' is too long (at most {limit} characters)")
    return value


def _email(body, key="email"):
    value = (_text(body, key, required=True) or "").lower()
    if not EMAIL_RE.match(value):
        raise _bad(f"'{key}' is not a valid email address")
    return value


def _bool(body, key, default=False):
    value = body.get(key, default)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise _bad(f"'{key}' must be true or false")
    return value


def _places(body):
    value = body.get("places")
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise _bad("'places' must be a whole number of at least 1")
    return value


def _time(body, key):
    try:
        return parse_time(body.get(key))
    except (ValueError, TypeError):
        raise _bad(f"'{key}' must be an ISO 8601 time, e.g. 2027-05-01T08:00:00Z") from None


def _id(value, what):
    if isinstance(value, bool):
        raise _bad(f"'{what}' must be a whole number")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise _bad(f"'{what}' must be a whole number") from None


def short_name(name):
    """'Mary O'Brien' -> 'Mary O.'; a single name is shown as it is."""
    parts = (name or "").split()
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."


def _size(booking):
    return 2 if booking.get("guest_name") else 1


class Club:
    def __init__(self, config, store, outbox, clock, organiser_email=None):
        self.config = config
        self.store = store
        self.outbox = outbox
        self.clock = clock
        self.messages = Messages(config)
        self.lock = threading.RLock()
        self.state = store.load()
        if organiser_email:
            self._ensure_first_organiser(organiser_email.strip().lower())
        store.save(self.state)

    # === plumbing ==================================================================================

    @contextlib.contextmanager
    def _transaction(self, save=True):
        with self.lock:
            yield self.clock.now()
            if save:
                self.store.save(self.state)

    def _next_id(self, kind):
        value = self.state["next_id"][kind]
        self.state["next_id"][kind] = value + 1
        return value

    def _mail(self, to, message, now):
        kind, subject, body = message
        if not to:
            log.warning("No address to send %r email to", kind)
            return
        self.outbox.send(to, subject, body, kind, now)

    def _ensure_first_organiser(self, email):
        if self._member_by_email(email) is None:
            self._create_member(email, name=email.split("@")[0], phone="", organiser=True,
                                now=self.clock.now())

    # === members ===================================================================================

    def _member_by_email(self, email):
        for member in self.state["members"].values():
            if member["email"] == email:
                return member
        return None

    def _member(self, member_id):
        member = self.state["members"].get(str(member_id))
        if member is None:
            raise ApiError(404, "No such member")
        return member

    def _actor(self, actor_id):
        member = self.state["members"].get(str(actor_id))
        if member is None or not member["active"]:
            raise ApiError(401, "Please log in again")
        return member

    def _organiser(self, actor_id):
        actor = self._actor(actor_id)
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can do that")
        return actor

    def _active_organiser_count(self):
        return sum(1 for m in self.state["members"].values() if m["active"] and m["organiser"])

    def _create_member(self, email, name, phone, organiser, now):
        member_id = self._next_id("member")
        member = {"id": member_id, "email": email, "name": name, "phone": phone,
                  "organiser": organiser, "active": True, "created_at": format_time(now)}
        self.state["members"][str(member_id)] = member
        return member

    @staticmethod
    def _member_view(member):
        return {key: member[key] for key in ("id", "email", "name", "phone", "organiser", "active")}

    def _add_member(self, body, now):
        """Add a member, or switch a removed member with the same email back on."""
        if not isinstance(body, dict):
            raise _bad("Each member must be a JSON object")
        email = _email(body)
        name = _text(body, "name", required=True)
        phone = _text(body, "phone", default="")
        organiser = _bool(body, "organiser")
        existing = self._member_by_email(email)
        if existing is not None and existing["active"]:
            raise ApiError(409, f"{email} is already a member")
        if existing is not None:
            existing.update(name=name, phone=phone, organiser=organiser, active=True)
            return existing
        return self._create_member(email, name, phone, organiser, now)

    def me(self, actor_id):
        with self._transaction(save=False):
            return self._member_view(self._actor(actor_id))

    def add_member(self, actor_id, body):
        with self._transaction() as now:
            self._organiser(actor_id)
            return {"id": self._add_member(body, now)["id"]}

    def import_members(self, actor_id, body):
        """Bulk add. Each row is handled on its own; problems are reported, not fatal."""
        with self._transaction() as now:
            self._organiser(actor_id)
            rows = body.get("members")
            if not isinstance(rows, list):
                raise _bad("'members' must be a list")
            created, errors = [], []
            for index, row in enumerate(rows):
                try:
                    created.append(self._add_member(row, now)["id"])
                except ApiError as error:
                    errors.append({"index": index, "error": error.message})
            return {"created": created, "errors": errors}

    def list_members(self, actor_id, include_removed=False):
        with self._transaction(save=False):
            self._organiser(actor_id)
            members = [self._member_view(m) for m in self.state["members"].values()
                       if include_removed or m["active"]]
            return {"members": sorted(members, key=lambda m: m["name"].lower())}

    def get_member(self, actor_id, member_id):
        with self._transaction(save=False):
            self._organiser(actor_id)
            return self._member_view(self._member(member_id))

    def update_member(self, actor_id, member_id, body):
        with self._transaction() as now:
            self._organiser(actor_id)
            member = self._member(member_id)
            changes = {}
            if "email" in body:
                email = _email(body)
                other = self._member_by_email(email)
                if other is not None and other is not member:
                    raise ApiError(409, f"{email} belongs to another member")
                changes["email"] = email
            if "name" in body:
                changes["name"] = _text(body, "name", required=True)
            if "phone" in body:
                changes["phone"] = _text(body, "phone", default="")
            if "organiser" in body:
                changes["organiser"] = _bool(body, "organiser")
                if (member["organiser"] and not changes["organiser"] and member["active"]
                        and self._active_organiser_count() == 1):
                    raise ApiError(409, "The club must keep at least one organiser")
            member.update(changes)
            if not member["organiser"]:
                self._drop_from_contacts(member["id"])
            return self._member_view(member)

    def remove_member(self, actor_id, member_id):
        """Switch a member off: logged out, no logins, places on trips not yet started freed.

        Their records on past trips stay, so the club keeps its history.
        """
        with self._transaction() as now:
            self._organiser(actor_id)
            member = self._member(member_id)
            if not member["active"]:
                return {}
            if member["organiser"] and self._active_organiser_count() == 1:
                raise ApiError(409, "The club must keep at least one organiser")
            member["active"] = False
            for table in ("sessions", "login_tokens"):
                self.state[table] = {token: entry for token, entry in self.state[table].items()
                                     if entry["member_id"] != member["id"]}
            self._drop_from_contacts(member["id"])
            for trip in self.state["trips"].values():
                if trip["cancelled"] or now >= self._start(trip):
                    continue
                before = len(trip["bookings"])
                trip["bookings"] = [b for b in trip["bookings"] if b["member_id"] != member["id"]]
                if len(trip["bookings"]) != before:
                    self._settle(trip, now)
            return {}

    def _drop_from_contacts(self, member_id):
        for trip in self.state["trips"].values():
            if member_id in trip["contacts"]:
                trip["contacts"].remove(member_id)

    # === logging in ================================================================================

    def request_login(self, body):
        """Email a login link. The reply is the same whether or not the address is known."""
        with self._transaction() as now:
            email = _email(body)
            member = self._member_by_email(email)
            self._prune_tokens(now)
            if member is None or not member["active"]:
                log.info("Login requested for unknown or removed address")
                return {}
            token = secrets.token_urlsafe(24)
            expires = now + timedelta(days=self.config.login_link_days)
            self.state["login_tokens"][token] = {"member_id": member["id"],
                                                 "expires_at": format_time(expires)}
            self._mail(member["email"], self.messages.login(member, token), now)
            return {}

    def login(self, body):
        """Swap a login-link token for a session. A link can be used many times until it expires."""
        with self._transaction() as now:
            token = body.get("token")
            entry = self.state["login_tokens"].get(token) if isinstance(token, str) else None
            if entry is None or parse_time(entry["expires_at"]) <= now:
                raise ApiError(401, "This login link is not valid or has expired")
            member = self._actor(entry["member_id"])
            session = secrets.token_urlsafe(32)
            expires = now + timedelta(days=self.config.session_days)
            self.state["sessions"][session] = {"member_id": member["id"],
                                               "expires_at": format_time(expires)}
            return {"session": session, "member_id": member["id"],
                    "organiser": member["organiser"]}

    def logout(self, session):
        with self._transaction():
            self.state["sessions"].pop(session, None)
            return {}

    def authenticate(self, session):
        """Return the member id for a session token, or raise 401."""
        with self._transaction(save=False) as now:
            entry = self.state["sessions"].get(session) if session else None
            if entry is None or parse_time(entry["expires_at"]) <= now:
                raise ApiError(401, "Please log in")
            return self._actor(entry["member_id"])["id"]

    def _prune_tokens(self, now):
        for table in ("sessions", "login_tokens"):
            self.state[table] = {token: entry for token, entry in self.state[table].items()
                                 if parse_time(entry["expires_at"]) > now}

    # === trips: reading ============================================================================

    def _trip(self, trip_id):
        trip = self.state["trips"].get(str(trip_id))
        if trip is None:
            raise ApiError(404, "No such trip")
        return trip

    @staticmethod
    def _start(trip):
        return parse_time(trip["starts_at"])

    @staticmethod
    def _going(trip):
        return [b for b in trip["bookings"] if b["status"] == "going"]

    @staticmethod
    def _waiting(trip):
        return sorted((b for b in trip["bookings"] if b["status"] == "waiting"),
                      key=lambda b: b["seq"])

    def _taken(self, trip):
        return sum(_size(b) for b in self._going(trip))

    def _free(self, trip):
        return max(0, trip["places"] - self._taken(trip))

    @staticmethod
    def _booking_for(trip, member_id):
        for booking in trip["bookings"]:
            if booking["member_id"] == member_id:
                return booking
        return None

    def _position(self, trip, booking):
        return self._waiting(trip).index(booking) + 1

    def _booking_status(self, trip, booking):
        result = {"status": booking["status"], "guest_name": booking.get("guest_name")}
        if booking["status"] == "waiting":
            result["position"] = self._position(trip, booking)
        return result

    def _trip_summary(self, trip, actor):
        booking = self._booking_for(trip, actor["id"])
        return {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "places": trip["places"],
            "places_taken": self._taken(trip),
            "waiting_count": len(self._waiting(trip)),
            "cancelled": trip["cancelled"],
            "description": trip.get("description", ""),
            "meeting_point": trip.get("meeting_point", ""),
            "my_booking": self._booking_status(trip, booking) if booking else None,
        }

    def _person(self, booking, full):
        member = self.state["members"][str(booking["member_id"])]
        if full:
            return {"member_id": member["id"], "name": member["name"], "phone": member["phone"],
                    "guest_name": booking.get("guest_name")}
        guest = booking.get("guest_name")
        return {"member_id": member["id"], "name": short_name(member["name"]),
                "guest_name": short_name(guest) if guest else None}

    def _trip_detail(self, trip, actor):
        """Organisers see full names and phones; members with a place see 'Mary O.' only."""
        view = self._trip_summary(trip, actor)
        mine = self._booking_for(trip, actor["id"])
        going = sorted(self._going(trip), key=lambda b: b["seq"])
        if actor["organiser"]:
            view["going"] = [self._person(b, full=True) for b in going]
            view["waiting"] = [self._person(b, full=True) for b in self._waiting(trip)]
            view["contacts"] = [{"member_id": m["id"], "name": m["name"], "email": m["email"]}
                                for m in self._contact_members(trip)]
        elif mine is not None and mine["status"] == "going":
            view["going"] = [self._person(b, full=False) for b in going]
        return view

    def list_trips(self, actor_id, include_past=False):
        with self._transaction(save=False) as now:
            actor = self._actor(actor_id)
            trips = [t for t in self.state["trips"].values()
                     if include_past or self._start(t) > now]
            trips.sort(key=lambda t: (self._start(t), t["id"]))
            return {"trips": [self._trip_summary(t, actor) for t in trips]}

    def get_trip(self, actor_id, trip_id):
        with self._transaction(save=False):
            actor = self._actor(actor_id)
            return self._trip_detail(self._trip(trip_id), actor)

    # === trips: organiser changes ==================================================================

    def _contacts(self, body):
        value = body.get("contacts")
        if not isinstance(value, list):
            raise _bad("'contacts' must be a list of organiser member ids")
        ids = []
        for item in value:
            member_id = _id(item, "contacts")
            member = self.state["members"].get(str(member_id))
            if member is None or not member["active"] or not member["organiser"]:
                raise _bad(f"Contact {member_id} is not an organiser")
            if member_id not in ids:
                ids.append(member_id)
        return ids

    def _contact_members(self, trip):
        members = (self.state["members"].get(str(i)) for i in trip["contacts"])
        return [m for m in members if m and m["active"] and m["organiser"]]

    def _require_future(self, start, now):
        if start <= now:
            raise _bad("'starts_at' must be in the future")

    def create_trip(self, actor_id, body):
        with self._transaction() as now:
            actor = self._organiser(actor_id)
            title = _text(body, "title", required=True)
            start = _time(body, "starts_at")
            self._require_future(start, now)
            places = _places(body)
            contacts = self._contacts(body) if "contacts" in body else [actor["id"]]
            trip_id = self._next_id("trip")
            trip = {
                "id": trip_id, "title": title, "starts_at": format_time(start), "places": places,
                "description": _text(body, "description", limit=MAX_LONG_TEXT, default=""),
                "meeting_point": _text(body, "meeting_point", default=""),
                "contacts": contacts, "created_by": actor["id"], "cancelled": False,
                "bookings": [], "empty_alert_sent": False, "late_offer_free": 0,
            }
            self.state["trips"][str(trip_id)] = trip
            return {"id": trip_id}

    def update_trip(self, actor_id, trip_id, body):
        with self._transaction() as now:
            actor = self._organiser(actor_id)
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                raise ApiError(409, "This trip has been cancelled")
            if now >= self._start(trip):
                raise ApiError(409, "This trip has already started")

            # Validate everything first, then apply.
            updates = {}
            if "title" in body:
                updates["title"] = _text(body, "title", required=True)
            if "starts_at" in body:
                start = _time(body, "starts_at")
                self._require_future(start, now)
                updates["starts_at"] = format_time(start)
            if "places" in body:
                updates["places"] = _places(body)
            if "description" in body:
                updates["description"] = _text(body, "description", limit=MAX_LONG_TEXT, default="")
            if "meeting_point" in body:
                updates["meeting_point"] = _text(body, "meeting_point", default="")
            if "contacts" in body:
                updates["contacts"] = self._contacts(body)

            old = {key: trip.get(key) for key in updates}
            old_start = self._start(trip)
            trip.update(updates)

            changes = []
            if "title" in updates and updates["title"] != old["title"]:
                changes.append(f"The trip is now called {trip['title']} (was {old['title']}).")
            if "starts_at" in updates and updates["starts_at"] != old["starts_at"]:
                self._restart_timers(trip, now)
                changes.append("The start time has changed from "
                               f"{self.messages.when(old_start)} to "
                               f"{self.messages.when(self._start(trip))}.")
            if "meeting_point" in updates and updates["meeting_point"] != old["meeting_point"]:
                changes.append(f"The meeting point is now {trip['meeting_point'] or 'to be confirmed'}.")
            if changes:
                start = self._start(trip)
                for booking in trip["bookings"]:
                    member = self.state["members"][str(booking["member_id"])]
                    self._mail(member["email"],
                               self.messages.trip_changed(member, trip, start, changes), now)

            self._settle(trip, now)
            return self._trip_detail(trip, actor)

    def _restart_timers(self, trip, now):
        """After a new start time, timed mail that is now in the future will go out again."""
        if self._reminder_at(trip) > now:
            for booking in trip["bookings"]:
                booking["reminder_sent"] = False
        if self._alert_at(trip) > now:
            trip["empty_alert_sent"] = False
        if not self._in_late_window(trip, now):
            trip["late_offer_free"] = 0

    def cancel_trip(self, actor_id, trip_id):
        with self._transaction() as now:
            self._organiser(actor_id)
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                return {}
            if now >= self._start(trip):
                raise ApiError(409, "This trip has already started")
            trip["cancelled"] = True
            start = self._start(trip)
            for booking in trip["bookings"]:
                member = self.state["members"][str(booking["member_id"])]
                self._mail(member["email"], self.messages.trip_cancelled(member, trip, start), now)
            return {}

    # === bookings ==================================================================================

    def _target(self, actor, body):
        """The member a booking call is about: the caller, or `member_id` if an organiser sends it."""
        if body.get("member_id") is None:
            return actor
        member_id = _id(body["member_id"], "member_id")
        if member_id == actor["id"]:
            return actor
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can act for another member")
        member = self._member(member_id)
        if not member["active"]:
            raise ApiError(409, "That member has been removed from the club")
        return member

    def _open_trip(self, trip_id, now):
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            raise ApiError(409, "This trip has been cancelled")
        if now >= self._start(trip):
            raise ApiError(409, "This trip has already started")
        return trip

    def signup(self, actor_id, trip_id, body):
        """Book a place, join the waiting list, or add/rename a guest on an existing booking."""
        with self._transaction() as now:
            actor = self._actor(actor_id)
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now)
            guest = _text(body, "guest_name", default=None) or None
            by_organiser = member is not actor
            start = self._start(trip)
            booking = self._booking_for(trip, member["id"])

            if booking is None:
                booking = {"member_id": member["id"], "guest_name": guest, "status": "waiting",
                           "seq": self._next_id("booking"), "joined_at": format_time(now),
                           "reminder_sent": False}
                if self._free(trip) >= _size(booking):
                    booking["status"] = "going"
                trip["bookings"].append(booking)
                if booking["status"] == "going":
                    message = self.messages.signed_up(member, trip, start, booking, by_organiser)
                else:
                    message = self.messages.waiting_list(member, trip, start, booking,
                                                         self._position(trip, booking), by_organiser)
                self._mail(member["email"], message, now)
            elif guest and guest != booking.get("guest_name"):
                adding = not booking.get("guest_name")
                if adding and booking["status"] == "going" and self._free(trip) < 1:
                    raise ApiError(409, "Sorry, the trip is full, so there is no place for a guest. "
                                        "Your own place is unchanged.")
                booking["guest_name"] = guest
                self._mail(member["email"],
                           self.messages.booking_changed(member, trip, start, booking, by_organiser),
                           now)
            # Otherwise: already booked, nothing to change; report the booking as it stands.

            self._settle(trip, now)
            return self._booking_status(trip, booking)

    def dropout(self, actor_id, trip_id, body):
        """Leave a trip (or its waiting list). With `guest_only: true`, only the guest leaves."""
        with self._transaction() as now:
            actor = self._actor(actor_id)
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now)
            guest_only = _bool(body, "guest_only")
            by_organiser = member is not actor
            start = self._start(trip)
            booking = self._booking_for(trip, member["id"])
            if booking is None:
                raise ApiError(409, "Not signed up for this trip")
            if guest_only:
                if not booking.get("guest_name"):
                    raise ApiError(409, "There is no guest on this booking")
                booking["guest_name"] = None
                message = self.messages.booking_changed(member, trip, start, booking, by_organiser)
            else:
                trip["bookings"].remove(booking)
                message = self.messages.dropped_out(member, trip, start, by_organiser)
            self._mail(member["email"], message, now)
            self._settle(trip, now)
            return {}

    def accept(self, actor_id, trip_id, body):
        """Take a free place from the waiting list (used in the late window)."""
        with self._transaction() as now:
            actor = self._actor(actor_id)
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now)
            booking = self._booking_for(trip, member["id"])
            if booking is None:
                raise ApiError(409, "Not on the waiting list for this trip")
            if booking["status"] == "going":
                return self._booking_status(trip, booking)
            if self._free(trip) < _size(booking):
                raise ApiError(409, "Sorry, there is no free place for you any more")
            booking["status"] = "going"
            self._mail(member["email"],
                       self.messages.place_confirmed(member, trip, self._start(trip), booking,
                                                     member is not actor), now)
            self._settle(trip, now)
            return self._booking_status(trip, booking)

    # === timing ====================================================================================

    def _reminder_at(self, trip):
        """`reminder_days` before the trip's day, at `reminder_hour`:00 club time."""
        tz = self.config.tz
        day = self._start(trip).astimezone(tz).date() - timedelta(days=self.config.reminder_days)
        return datetime.combine(day, time(self.config.reminder_hour), tzinfo=tz)

    def _alert_at(self, trip):
        return self._start(trip) - timedelta(hours=self.config.empty_place_alert_hours)

    def _in_late_window(self, trip, now):
        start = self._start(trip)
        return start - timedelta(hours=self.config.late_window_hours) <= now < start

    def _settle(self, trip, now):
        """Bring a trip up to date: fill or offer free places, and send any timed mail now due.

        Safe to call at any time; it only does what is outstanding. Returns True if it changed
        anything.
        """
        if trip["cancelled"] or now >= self._start(trip):
            return False
        changed = self._fill_places(trip, now)
        changed |= self._send_reminders(trip, now)
        changed |= self._send_empty_place_alert(trip, now)
        return changed

    def _fill_places(self, trip, now):
        start = self._start(trip)
        free = self._free(trip)
        if self._in_late_window(trip, now):
            # Remember how many free places were last announced, so each newly freed place
            # is announced once and not on every clock tick.
            if free < trip["late_offer_free"]:
                trip["late_offer_free"] = free
                return True
            if free == trip["late_offer_free"]:
                return False
            fitting = [b for b in self._waiting(trip) if _size(b) <= free]
            if not fitting:
                return False
            trip["late_offer_free"] = free
            for booking in fitting:
                member = self.state["members"][str(booking["member_id"])]
                self._mail(member["email"], self.messages.place_offer(member, trip, start, free), now)
            return True

        changed = False
        for booking in self._waiting(trip):
            if _size(booking) <= free:
                booking["status"] = "going"
                free -= _size(booking)
                member = self.state["members"][str(booking["member_id"])]
                self._mail(member["email"], self.messages.moved_up(member, trip, start, booking), now)
                changed = True
        return changed

    def _send_reminders(self, trip, now):
        if now < self._reminder_at(trip):
            return False
        start = self._start(trip)
        changed = False
        for booking in self._going(trip):
            if not booking["reminder_sent"]:
                booking["reminder_sent"] = True
                member = self.state["members"][str(booking["member_id"])]
                self._mail(member["email"], self.messages.reminder(member, trip, start, booking), now)
                changed = True
        return changed

    def _send_empty_place_alert(self, trip, now):
        if trip["empty_alert_sent"] or now < self._alert_at(trip):
            return False
        free = self._free(trip)
        if free == 0:
            return False
        trip["empty_alert_sent"] = True
        message = self.messages.empty_place_alert(trip, self._start(trip), free,
                                                  len(self._waiting(trip)))
        addresses = [m["email"] for m in self._contact_members(trip)] or [self.config.club_contact]
        for address in addresses:
            self._mail(address, message, now)
        return True

    def tick(self):
        """Called about twice a second by the scheduler: sends whatever timed mail is due."""
        with self.lock:
            now = self.clock.now()
            changed = False
            for trip in self.state["trips"].values():
                changed |= self._settle(trip, now)
            if changed:
                self.store.save(self.state)
