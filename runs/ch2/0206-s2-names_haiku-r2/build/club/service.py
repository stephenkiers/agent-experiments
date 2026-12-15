"""The club's rules: members, login, trips, waiting lists, mail and the action log.

Every operation that changes data is wrapped by `_mutating`. It runs under one
lock, rolls the data back if it fails, runs the time-based rules, sends the
mail it queued, and saves. Reads take the lock only.

Data layout (the JSON in DATA_DIR/state.json):
  members        list of member records (see `_new_member`)
  trips          list of trip records; each has a list of bookings
  sessions       logged-in sessions, stored as SHA-256 digests of their tokens
  login_links    emailed login links, likewise stored as digests
  login_requests email -> ISO times of recent login requests (for the rate limit)
  log            the action log, oldest first
  mail_failures  messages that could not be sent, kept for retry
  counters       the last id given out for members, trips and booking order

A booking is a member's place or spot on a trip:
  state        "going" or "waiting"
  guest_name   the guest's name, or None
  seq          join order; the waiting list is kept in this order
  reminded_for the trip start time the reminder was sent for, or None
  offered      True once a late free place has been emailed to this waiting person
"""

import functools
import hashlib
import json
import logging
import os
import secrets
import threading
from collections import namedtuple
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .clock import UTC, format_time, parse_time
from .config import EMAIL_RE
from .errors import ApiError, StartupError
from .store import Store
from .wording import PLACEHOLDERS

log = logging.getLogger("club")

Viewer = namedtuple("Viewer", "member_id organiser")

GOING = "going"
WAITING = "waiting"
FORMER_MEMBER = "Former member"
FIRST_RETRY_SECONDS = 60
MAX_RETRY_SECONDS = 2 * 60 * 60

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")


# ---------------------------------------------------------------- helpers

def _bad(message):
    return ApiError("bad_request", message)


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _retry_delay(attempts):
    return min(FIRST_RETRY_SECONDS * 2 ** (attempts - 1), MAX_RETRY_SECONDS)


def normalise_email(value):
    """Lower-case, with spaces removed. Returns None if it does not look like an address."""
    if not isinstance(value, str):
        return None
    text = "".join(value.split()).lower()
    if len(text) > 254 or not EMAIL_RE.match(text):
        return None
    return text


def display_name(member):
    """How other members see someone: first name and last initial, e.g. "Mary O."."""
    if member["erased"]:
        return FORMER_MEMBER
    parts = member["name"].split()
    if len(parts) < 2:
        return member["name"]
    return f"{parts[0]} {parts[-1][0]}."


def _text(body, key, *, max_len, required=False):
    value = body.get(key)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise _bad(f"{key} must be text.")
    value = value.strip()
    label = key.replace("_", " ")
    if required and not value:
        raise _bad(f"Please give a {label}.")
    if len(value) > max_len:
        raise _bad(f"The {label} is too long (at most {max_len} characters).")
    return value


def _flag(body, key, default=None):
    if key not in body:
        return default
    value = body[key]
    if not isinstance(value, bool):
        raise _bad(f"{key} must be true or false.")
    return value


def _whole(body, key, *, minimum, maximum, required=True):
    if body.get(key) is None:
        if required:
            raise _bad(f"Please give {key.replace('_', ' ')}.")
        return None
    value = body[key]
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise _bad(f"{key.replace('_', ' ').capitalize()} must be a whole number from {minimum} to {maximum}.")
    return value


def _when(body, key):
    if body.get(key) is None:
        raise _bad(f"Please give {key.replace('_', ' ')}.")
    try:
        return parse_time(body[key])
    except ValueError as exc:
        raise _bad(f"{key} must be an ISO 8601 time in UTC, such as 2027-05-01T08:00:00Z ({exc}).") from exc


def _email_field(body):
    email = normalise_email(body.get("email"))
    if email is None:
        raise _bad("Please give a valid email address.")
    return email


def _new_state():
    return {
        "counters": {"member": 0, "trip": 0, "seq": 0},
        "members": [],
        "trips": [],
        "sessions": [],
        "login_links": [],
        "login_requests": {},
        "log": [],
        "mail_failures": [],
    }


def _reading(method):
    """Run a read-only operation under the lock."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper


def _mutating(method):
    """Run a changing operation as a transaction: all or nothing, then timed work, mail and save."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            try:
                result = method(self, *args, **kwargs)
                self._run_due()
            except BaseException:
                self._abandon()
                raise
            self._dispatch()
            self._store.write(self._data)
            return result
    return wrapper


# ---------------------------------------------------------------- the service

class Club:
    """The whole service. Public methods are what the web layer calls."""

    def __init__(self, data_dir, config, sender, wording, clock, organiser_email):
        self._config = config
        self._sender = sender
        self._wording = wording
        self._clock = clock
        self._zone = ZoneInfo(config.timezone)
        self._store = Store(os.path.join(data_dir, "state.json"))
        self._lock = threading.RLock()
        self._pending = []
        if self._store.exists():
            self._data = self._store.read()
        else:
            email = normalise_email(organiser_email)
            if email is None:
                raise StartupError("ORGANISER_EMAIL must hold the first organiser's email address "
                                   "the first time the server starts.")
            self._data = _new_state()
            self._new_member(email, "Organiser", "", True, clock.now())
            self._store.write(self._data)

    # ------------------------------------------------ transactions and timed work

    def tick(self):
        """Run the time-based rules and send any mail they produce. Called every half second."""
        with self._lock:
            before = json.dumps(self._data, sort_keys=True)
            try:
                self._run_due()
            except Exception:
                log.exception("Timed work failed; it will be tried again")
                self._abandon()
                return
            self._dispatch()
            if json.dumps(self._data, sort_keys=True) != before:
                self._store.write(self._data)

    def _abandon(self):
        """Throw away an unfinished change: drop queued mail and reload the saved data."""
        self._pending.clear()
        self._data = self._store.read()

    def _run_due(self):
        """Apply the time-based rules to every trip, then retry failed mail."""
        now = self._clock.now()
        for trip in self._data["trips"]:
            if trip["cancelled"] or self._started(trip, now):
                continue
            self._settle(trip, now)
            self._send_reminders(trip, now)
            self._send_empty_place_alert(trip, now)
        self._retry_failed_mail(now)

    # ------------------------------------------------ logging in

    @_mutating
    def request_login(self, body):
        now = self._clock.now()
        email = normalise_email(body.get("email"))
        if email is None:
            raise _bad("Please give a valid email address.")
        cutoff = now - timedelta(hours=1)
        requests = self._data["login_requests"]
        recent = [t for t in requests.get(email, []) if parse_time(t) > cutoff]
        allowed = len(recent) < self._config.login_links_per_hour
        recent.append(format_time(now))
        requests[email] = recent
        self._prune_login_requests(cutoff)

        # The same reply whether or not the address is a member, so nobody can find out who is.
        member = self._member_by_email(email)
        if member is None or not member["active"] or not allowed:
            return {}
        token = secrets.token_urlsafe(32)
        self._data["login_links"] = [link for link in self._data["login_links"]
                                     if parse_time(link["expires_at"]) > now]
        self._data["login_links"].append({
            "hash": _digest(token),
            "member_id": member["id"],
            "expires_at": format_time(now + timedelta(days=self._config.login_link_days)),
        })
        link = f"{self._config.login_url}?token={token}"
        self._queue("login", member["email"], self._values(name=member["name"], link=link),
                    self._club_reply())
        return {}

    @_mutating
    def login(self, body):
        now = self._clock.now()
        token = _text(body, "token", max_len=200, required=True)
        digest = _digest(token)
        link = next((l for l in self._data["login_links"]
                     if l["hash"] == digest and parse_time(l["expires_at"]) > now), None)
        member = self._member(link["member_id"]) if link else None
        if member is None or not member["active"]:
            raise ApiError("not_logged_in",
                           "That login link has expired or is no longer valid. Please ask for a new one.")
        self._prune_sessions(now)
        session = secrets.token_urlsafe(32)
        self._data["sessions"].append({
            "hash": _digest(session),
            "member_id": member["id"],
            "expires_at": format_time(now + timedelta(days=self._config.session_days)),
        })
        return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}

    @_reading
    def authenticate(self, token):
        """Return the Viewer for a session token, or refuse."""
        now = self._clock.now()
        if not token:
            raise ApiError("not_logged_in", "Please log in first.")
        digest = _digest(token)
        session = next((s for s in self._data["sessions"]
                        if s["hash"] == digest and parse_time(s["expires_at"]) > now), None)
        member = self._member(session["member_id"]) if session else None
        if member is None or not member["active"]:
            raise ApiError("not_logged_in", "Please log in again.")
        return Viewer(member["id"], member["organiser"])

    @_mutating
    def logout(self, token):
        digest = _digest(token)
        self._data["sessions"] = [s for s in self._data["sessions"] if s["hash"] != digest]
        return {}

    @_mutating
    def logout_all(self, viewer):
        self._data["sessions"] = [s for s in self._data["sessions"] if s["member_id"] != viewer.member_id]
        return {}

    @_reading
    def me(self, viewer):
        member = self._member(viewer.member_id)
        return {"member_id": member["id"], "name": member["name"], "email": member["email"],
                "phone": member["phone"], "organiser": member["organiser"]}

    # ------------------------------------------------ members

    @_reading
    def list_members(self):
        return {"members": [
            {"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": m["organiser"], "active": m["active"], "hidden": m["hidden"]}
            for m in self._data["members"]
        ]}

    @_mutating
    def add_member(self, viewer, body):
        now = self._clock.now()
        email = _email_field(body)
        name = _text(body, "name", max_len=100, required=True)
        phone = _text(body, "phone", max_len=40)
        organiser = _flag(body, "organiser", False)
        existing = self._member_by_email(email)
        if existing is not None and existing["active"]:
            raise ApiError("duplicate_email", "Another member already has that email address.")
        if existing is not None:
            existing.update(name=name, phone=phone, organiser=organiser, active=True)
            member, details = existing, {"reactivated": True}
        else:
            member, details = self._new_member(email, name, phone, organiser, now), {}
        self._queue("welcome", email, self._values(name=name), self._club_reply())
        self._log(now, "member_added", viewer.member_id, member["id"], None, details)
        return {"id": member["id"]}

    @_mutating
    def change_member(self, viewer, member_id, body):
        now = self._clock.now()
        member = self._active_member(member_id)
        if not viewer.organiser:
            if viewer.member_id != member_id:
                raise ApiError("not_allowed", "Only organisers can change other members.")
            if any(key in body for key in ("email", "organiser", "hidden")):
                raise ApiError("not_allowed", "Members can change only their own name and phone number.")

        changes = {}
        if "name" in body:
            changes["name"] = _text(body, "name", max_len=100, required=True)
        if "phone" in body:
            changes["phone"] = _text(body, "phone", max_len=40)
        if "email" in body:
            email = _email_field(body)
            other = self._member_by_email(email)
            if other is not None and other is not member:
                raise ApiError("duplicate_email", "Another member already has that email address.")
            changes["email"] = email
        if "hidden" in body:
            changes["hidden"] = _flag(body, "hidden")
        if "organiser" in body:
            wanted = _flag(body, "organiser")
            if member["organiser"] and not wanted and self._organiser_count() <= 1:
                raise ApiError("last_organiser", "There must always be at least one organiser.")
            changes["organiser"] = wanted
        if not changes:
            return {}

        demoted = member["organiser"] and changes.get("organiser") is False
        member.update(changes)
        if demoted:
            self._remove_contact(member_id)
        self._log(now, "member_changed", viewer.member_id, member_id, None, {"fields": sorted(changes)})
        return {}

    @_mutating
    def remove_member(self, viewer, member_id):
        member = self._member_or_404(member_id)
        if member["active"]:
            self._switch_off(member, viewer, self._clock.now(), "member_removed")
        return {}

    @_mutating
    def erase_member(self, viewer, member_id):
        member = self._member_or_404(member_id)
        if member["erased"]:
            return {}
        self._switch_off(member, viewer, self._clock.now(), "member_erased")
        old_email = member["email"]
        member.update(name=FORMER_MEMBER, email=None, phone="", erased=True, hidden=False)
        self._data["mail_failures"] = [r for r in self._data["mail_failures"]
                                       if r["message"]["to"] != old_email]
        self._data["login_requests"].pop(old_email, None)
        return {}

    def _switch_off(self, member, viewer, now, action):
        """Stop a member logging in and take them off future trips. Nothing is deleted."""
        member_id = member["id"]
        if member["active"]:
            if member["organiser"] and self._organiser_count() <= 1:
                raise ApiError("last_organiser", "There must always be at least one organiser, "
                                                 "so this person can't be removed.")
            member["active"] = False
            member["organiser"] = False
            self._data["sessions"] = [s for s in self._data["sessions"] if s["member_id"] != member_id]
            self._data["login_links"] = [l for l in self._data["login_links"] if l["member_id"] != member_id]
            for trip in self._data["trips"]:
                booking = self._booking(trip, member_id)
                if booking is None or trip["cancelled"] or self._started(trip, now):
                    continue
                state = booking["state"]
                trip["bookings"].remove(booking)
                if state == GOING:
                    text = f"{member['name']} has been removed from the club, so a place is free."
                else:
                    text = f"{member['name']} has been removed from the club and is off the waiting list."
                self._news(trip, text, now, member_name=member["name"])
        for trip in self._data["trips"]:
            trip["contacts"] = [c for c in trip["contacts"] if c != member_id]
        self._log(now, action, viewer.member_id, member_id, None)

    def _remove_contact(self, member_id):
        for trip in self._data["trips"]:
            trip["contacts"] = [c for c in trip["contacts"] if c != member_id]

    # ------------------------------------------------ trips

    @_mutating
    def create_trip(self, viewer, body):
        now = self._clock.now()
        title = _text(body, "title", max_len=200, required=True)
        starts = _when(body, "starts_at")
        if starts <= now:
            raise _bad("A trip must start in the future.")
        places = _whole(body, "places", minimum=1, maximum=1000)
        trip = {
            "id": self._next("trip"),
            "title": title,
            "starts_at": format_time(starts),
            "places": places,
            "meeting_point": _text(body, "meeting_point", max_len=200),
            "description": _text(body, "description", max_len=5000),
            "contacts": [viewer.member_id],
            "cancelled": False,
            "cancel_reason": None,
            "empty_alert_for": None,
            "bookings": [],
        }
        self._data["trips"].append(trip)
        self._log(now, "trip_created", viewer.member_id, None, trip["id"])
        return {"id": trip["id"]}

    @_mutating
    def change_trip(self, viewer, trip_id, body):
        now = self._clock.now()
        trip = self._trip_or_404(trip_id)
        if trip["cancelled"]:
            raise ApiError("trip_cancelled", "This trip has been cancelled, so it can't be changed. "
                                             "Create a new trip instead.")
        if self._started(trip, now):
            raise ApiError("trip_started", "This trip has already started, so it can't be changed.")

        updates = {}
        if "title" in body:
            updates["title"] = _text(body, "title", max_len=200, required=True)
        if "meeting_point" in body:
            updates["meeting_point"] = _text(body, "meeting_point", max_len=200)
        if "description" in body:
            updates["description"] = _text(body, "description", max_len=5000)
        if "places" in body:
            updates["places"] = _whole(body, "places", minimum=1, maximum=1000)
        if "starts_at" in body:
            starts = _when(body, "starts_at")
            if starts <= now:
                raise _bad("A trip must start in the future.")
            updates["starts_at"] = format_time(starts)
        if "contacts" in body:
            updates["contacts"] = self._contact_list(body["contacts"])

        changed = sorted(key for key, value in updates.items() if trip.get(key) != value)
        if not changed:
            return {}
        old_start = self._start(trip)
        trip.update(updates)
        self._log(now, "trip_changed", viewer.member_id, None, trip["id"], {"fields": changed})
        if "starts_at" in changed:
            for booking in trip["bookings"]:
                member = self._member(booking["member_id"])
                self._queue("time_changed", member["email"],
                            self._values(trip=trip, name=member["name"], old_start=old_start),
                            self._reply_to(trip))
        return {}

    def _contact_list(self, value):
        if not isinstance(value, list) or any(isinstance(i, bool) or not isinstance(i, int) for i in value):
            raise _bad("contacts must be a list of organiser member ids, such as [1, 4].")
        ids = list(dict.fromkeys(value))
        for member_id in ids:
            member = self._member(member_id)
            if member is None or not member["active"] or not member["organiser"]:
                raise _bad(f"Member {member_id} is not an organiser, so can't be a trip contact.")
        return ids

    @_mutating
    def cancel_trip(self, viewer, trip_id, body):
        now = self._clock.now()
        trip = self._trip_or_404(trip_id)
        if trip["cancelled"]:
            return {}
        if self._started(trip, now):
            raise ApiError("trip_started", "This trip has already started, so it can't be cancelled.")
        reason = _text(body, "reason", max_len=500) or None
        trip["cancelled"] = True
        trip["cancel_reason"] = reason
        self._log(now, "trip_cancelled", viewer.member_id, None, trip["id"], {"reason": reason})
        reason_line = f"Reason given: {reason}" if reason else ""
        for booking in trip["bookings"]:
            member = self._member(booking["member_id"])
            self._queue("cancelled", member["email"],
                        self._values(trip=trip, name=member["name"], reason=reason_line),
                        self._reply_to(trip))
        return {}

    @_reading
    def list_trips(self, viewer, past=False):
        now = self._clock.now()
        trips = sorted(self._data["trips"], key=lambda t: (self._start(t), t["id"]))
        if not past:
            trips = [t for t in trips if not self._started(t, now)]
        return {"trips": [self._trip_view(t, viewer, now) for t in trips]}

    @_reading
    def get_trip(self, viewer, trip_id):
        return self._trip_view(self._trip_or_404(trip_id), viewer, self._clock.now())

    # ------------------------------------------------ signing up, dropping out, accepting

    @_mutating
    def signup(self, viewer, trip_id, body):
        now = self._clock.now()
        trip = self._trip_or_404(trip_id)
        member = self._target_member(viewer, body)
        self._ensure_open(trip, now, "sign up")
        guest = _text(body, "guest_name", max_len=100) or None
        booking = self._booking(trip, member["id"])
        if booking is None:
            self._join(trip, member, guest, viewer, now)
        elif guest is not None:
            self._add_guest(trip, booking, guest, viewer, now)
        self._run_due()
        return self._status_reply(trip, member["id"], now)

    def _join(self, trip, member, guest, viewer, now):
        if guest is not None and self._config.guest_limit < 1:
            raise ApiError("guest_limit", "Guests are not allowed on this club's trips.")
        needed = 2 if guest else 1
        waiting = self._waiting(trip)
        free = self._free(trip)
        # A free place is kept for the waiting list in the late window, and nobody
        # jumps a waiting person who could take it.
        blocked = bool(waiting) and (self._late(trip, now) or any(self._needed(b) <= free for b in waiting))
        state = GOING if free >= needed and not blocked else WAITING
        booking = {
            "member_id": member["id"],
            "guest_name": guest,
            "state": state,
            "seq": self._next("seq"),
            "reminded_for": None,
            "offered": False,
        }
        trip["bookings"].append(booking)
        self._log(now, "signed_up", viewer.member_id, member["id"], trip["id"], {"status": state})
        if state == GOING:
            self._queue("going", member["email"], self._values(trip=trip, name=member["name"]),
                        self._reply_to(trip))
        else:
            self._queue("waiting", member["email"],
                        self._values(trip=trip, name=member["name"], position=self._position(trip, booking)),
                        self._reply_to(trip))

    def _add_guest(self, trip, booking, guest, viewer, now):
        if booking["guest_name"] is not None:
            if booking["guest_name"].lower() == guest.lower():
                return
            raise ApiError("guest_limit", "You already have a guest on this booking. "
                                          "Take them off before adding another.")
        if self._config.guest_limit < 1:
            raise ApiError("guest_limit", "Guests are not allowed on this club's trips.")
        if booking["state"] == GOING and self._free(trip) < 1:
            raise ApiError("no_room_for_guest", "There is no room for a guest on this trip, "
                                                "so your booking is unchanged.")
        booking["guest_name"] = guest
        self._log(now, "guest_added", viewer.member_id, booking["member_id"], trip["id"])
        member = self._member(booking["member_id"])
        self._queue("guest_added", member["email"], self._values(trip=trip, name=member["name"]),
                    self._reply_to(trip))

    @_mutating
    def dropout(self, viewer, trip_id, body):
        now = self._clock.now()
        trip = self._trip_or_404(trip_id)
        member = self._target_member(viewer, body)
        guest_only = _flag(body, "guest_only", False)
        self._ensure_open(trip, now, "drop out")
        booking = self._booking(trip, member["id"])
        if booking is None:
            return {"status": "not_going"}

        if guest_only:
            if booking["guest_name"] is not None:
                booking["guest_name"] = None
                self._log(now, "guest_removed", viewer.member_id, member["id"], trip["id"])
                self._queue("guest_removed", member["email"],
                            self._values(trip=trip, name=member["name"]), self._reply_to(trip))
        else:
            state = booking["state"]
            trip["bookings"].remove(booking)
            self._log(now, "dropped_out", viewer.member_id, member["id"], trip["id"], {"status": state})
            self._queue("dropped_out", member["email"], self._values(trip=trip, name=member["name"]),
                        self._reply_to(trip))
            if state == GOING:
                text = f"{member['name']} has dropped out, so a place is free."
            else:
                text = f"{member['name']} has left the waiting list."
            self._news(trip, text, now, member_name=member["name"])
        self._run_due()
        if guest_only:
            return self._status_reply(trip, member["id"], now)
        return {"status": "not_going"}

    @_mutating
    def accept(self, viewer, trip_id, body):
        now = self._clock.now()
        trip = self._trip_or_404(trip_id)
        member = self._target_member(viewer, body)
        self._ensure_open(trip, now, "accept a place")
        booking = self._booking(trip, member["id"])
        if booking is not None and booking["state"] == GOING:
            return {"status": "going"}
        if booking is None:
            raise ApiError("not_waiting", "You are not on the waiting list for this trip.")
        free = self._free(trip)
        if free < 1:
            raise ApiError("place_gone", "Sorry, that place has gone. You are still on the waiting list.")
        if free < self._needed(booking):
            raise ApiError("no_room_for_guest", "There is only one place free and your guest needs one too, "
                                                "so you stay on the waiting list until two places are free.")
        self._promote(trip, booking, now, viewer.member_id, "accepted")
        self._run_due()
        return {"status": "going"}

    def _target_member(self, viewer, body):
        """The member an action is for: the caller, or member_id if an organiser gives one."""
        if body.get("member_id") is None:
            return self._member(viewer.member_id)
        member_id = _whole(body, "member_id", minimum=1, maximum=10 ** 9)
        if member_id != viewer.member_id and not viewer.organiser:
            raise ApiError("not_allowed", "Only organisers can sign other members up or drop them out.")
        member = self._member(member_id)
        if member is None or not member["active"]:
            raise ApiError("not_found", "There is no such member.")
        return member

    def _ensure_open(self, trip, now, action):
        if trip["cancelled"]:
            raise ApiError("trip_cancelled", f"This trip has been cancelled, so you can't {action}.")
        if self._started(trip, now):
            raise ApiError("trip_started", f"This trip has already started, so you can't {action}.")

    def _status_reply(self, trip, member_id, now):
        booking = self._booking(trip, member_id)
        if booking is None:
            return {"status": "not_going"}
        if booking["state"] == GOING:
            return {"status": GOING}
        reply = {"status": WAITING, "position": self._position(trip, booking)}
        if self._offer_open(trip, booking, now):
            reply["place_free"] = True
        return reply

    # ------------------------------------------------ the waiting list

    def _settle(self, trip, now):
        """Give free places out by the rule for this stage of the trip."""
        if self._late(trip, now):
            self._offer_late_places(trip, now)
        else:
            self._promote_in_order(trip, now)

    def _promote_in_order(self, trip, now):
        """Outside the late window, the first waiting person who fits gets a free place."""
        while True:
            free = self._free(trip)
            fit = next((b for b in self._waiting(trip) if self._needed(b) <= free), None)
            if fit is None:
                break
            self._promote(trip, fit, now, None, "promoted")
        for booking in self._waiting(trip):
            booking["offered"] = False

    def _offer_late_places(self, trip, now):
        """In the late window nobody is moved up automatically: free places are offered to everyone waiting."""
        free = self._free(trip)
        waiting = self._waiting(trip)
        if free <= 0:
            for booking in waiting:
                if booking["offered"]:
                    booking["offered"] = False
                    member = self._member(booking["member_id"])
                    self._queue("place_taken", member["email"],
                                self._values(trip=trip, name=member["name"]), self._reply_to(trip))
            return
        offered_now = False
        for booking in waiting:
            if booking["offered"] or self._needed(booking) > free:
                continue
            booking["offered"] = True
            member = self._member(booking["member_id"])
            guard = {"trip_id": trip["id"], "member_id": member["id"], "state": WAITING}
            self._queue("place_offered", member["email"], self._values(trip=trip, name=member["name"]),
                        self._reply_to(trip), guard)
            offered_now = True
        if offered_now:
            self._news(trip, "A place is free and has been offered to people on the waiting list.", now)

    def _promote(self, trip, booking, now, actor_id, action):
        booking["state"] = GOING
        booking["offered"] = False
        member = self._member(booking["member_id"])
        self._log(now, action, actor_id, member["id"], trip["id"])
        self._queue("promoted", member["email"], self._values(trip=trip, name=member["name"]),
                    self._reply_to(trip))
        self._news(trip, f"{member['name']} has been given a place from the waiting list.", now,
                   member_name=member["name"])

    # ------------------------------------------------ timed mail

    def _send_reminders(self, trip, now):
        if now < self._reminder_time(trip):
            return
        for booking in self._going(trip):
            if booking["reminded_for"] == trip["starts_at"]:
                continue
            booking["reminded_for"] = trip["starts_at"]
            member = self._member(booking["member_id"])
            guard = {"trip_id": trip["id"], "member_id": member["id"], "state": GOING}
            self._queue("reminder", member["email"], self._values(trip=trip, name=member["name"]),
                        self._reply_to(trip), guard)

    def _send_empty_place_alert(self, trip, now):
        if trip["empty_alert_for"] == trip["starts_at"]:
            return
        if now < self._start(trip) - timedelta(hours=self._config.empty_place_alert_hours):
            return
        trip["empty_alert_for"] = trip["starts_at"]
        free = self._free(trip)
        if free:
            text = f"{free} {'place is' if free == 1 else 'places are'} still free."
            self._notify_contacts(trip, "empty_place", text)

    def _reminder_time(self, trip):
        """Reminder_hour o'clock in club time, reminder_days before the trip's local date."""
        local_start = self._start(trip).astimezone(self._zone)
        day = local_start.date() - timedelta(days=self._config.reminder_days)
        local = datetime(day.year, day.month, day.day, self._config.reminder_hour, tzinfo=self._zone)
        return local.astimezone(UTC)

    def _news(self, trip, text, now, member_name=""):
        """Tell the trip's contacts about a change, but only in the notice window before the trip."""
        if now >= self._start(trip) - timedelta(days=self._config.contact_notice_days):
            self._notify_contacts(trip, "contact_news", text, member_name)

    def _notify_contacts(self, trip, kind, text, member_name=""):
        reply_to = self._reply_to(trip)
        if not reply_to:
            log.error("No one to send %s to for trip %s: it has no contacts and no club contact is set",
                      kind, trip["id"])
            return
        for address in reply_to:
            self._queue(kind, address, self._values(trip=trip, news=text, member_name=member_name), reply_to)

    def _retry_failed_mail(self, now):
        kept = []
        for record in self._data["mail_failures"]:
            if not record["retrying"] or now < parse_time(record["next_attempt_at"]):
                kept.append(record)
                continue
            guard = record.get("guard")
            if guard is not None and not self._guard_holds(guard, now):
                log.info("Dropped a queued %s email: it is no longer wanted", record["message"]["kind"])
                continue
            error = self._try_send(record["message"])
            if error is None:
                continue
            record["attempts"] += 1
            record["last_error"] = error
            deadline = parse_time(record["first_failed_at"]) + timedelta(hours=self._config.mail_retry_hours)
            if now >= deadline:
                record["retrying"] = False
            else:
                record["next_attempt_at"] = format_time(now + timedelta(seconds=_retry_delay(record["attempts"])))
            kept.append(record)
        self._data["mail_failures"] = kept

    def _guard_holds(self, guard, now):
        """Whether a queued reminder or offer is still wanted: the trip is open and the person still has that state."""
        trip = self._trip(guard["trip_id"])
        if trip is None or trip["cancelled"] or self._started(trip, now):
            return False
        booking = self._booking(trip, guard["member_id"])
        return booking is not None and booking["state"] == guard["state"]

    def _queue(self, kind, to, values, reply_to, guard=None):
        """Prepare an email now and send it when the change is saved."""
        subject, body = self._wording.render(kind, values)
        message = {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": list(reply_to)}
        self._pending.append({"message": message, "guard": guard})

    def _dispatch(self):
        """Send the queued mail. Anything that fails is kept for retry."""
        now = self._clock.now()
        while self._pending:
            item = self._pending.pop(0)
            error = self._try_send(item["message"])
            if error is not None:
                self._data["mail_failures"].append({
                    "message": item["message"],
                    "guard": item["guard"],
                    "attempts": 1,
                    "first_failed_at": format_time(now),
                    "next_attempt_at": format_time(now + timedelta(seconds=_retry_delay(1))),
                    "last_error": error,
                    "retrying": True,
                })

    def _try_send(self, message):
        """Returns None if the message went, or a description of the failure."""
        try:
            self._sender.send(dict(message))
            return None
        except Exception as exc:  # any failure means "not sent"; the message is kept for retry
            log.error("Email %r to %s was not sent: %s", message["kind"], message["to"], exc)
            return f"{type(exc).__name__}: {exc}"

    def _values(self, trip=None, name="", link="", position=None, reason="", member_name="",
                news="", old_start=None):
        values = dict.fromkeys(PLACEHOLDERS, "")
        values.update(name=name, link=link, reason=reason, member_name=member_name, news=news)
        if position is not None:
            values["position"] = str(position)
        if trip is not None:
            values["trip_title"] = trip["title"]
            values["starts_at"] = self._format_local(self._start(trip))
            values["meeting_point"] = trip["meeting_point"] or "To be confirmed"
        if old_start is not None:
            values["old_starts_at"] = self._format_local(old_start)
        return values

    def _format_local(self, moment):
        local = moment.astimezone(self._zone)
        return f"{WEEKDAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} {local.year} at {local:%H:%M}"

    def _reply_to(self, trip):
        """The trip's contacts' addresses, or the club contact if there are none left."""
        emails = []
        for member_id in trip["contacts"]:
            member = self._member(member_id)
            if member and member["active"] and member["organiser"] and member["email"]:
                emails.append(member["email"])
        return emails or self._club_reply()

    def _club_reply(self):
        return [self._config.club_contact] if self._config.club_contact else []

    # ------------------------------------------------ the log and mail failures

    @_reading
    def get_log(self):
        return {"log": [
            {"at": e["at"], "by": self._email_of(e["actor_id"]), "action": e["action"],
             "member": self._email_of(e["member_id"]), "trip_id": e["trip_id"]}
            for e in self._data["log"]
        ]}

    @_reading
    def mail_failures(self):
        return {"failures": [
            {"to": r["message"]["to"], "subject": r["message"]["subject"], "kind": r["message"]["kind"],
             "attempts": r["attempts"], "first_failed_at": r["first_failed_at"],
             "last_error": r["last_error"], "retrying": r["retrying"]}
            for r in self._data["mail_failures"]
        ]}

    def _log(self, now, action, actor_id, member_id, trip_id, details=None):
        self._data["log"].append({
            "at": format_time(now),
            "actor_id": actor_id,
            "action": action,
            "member_id": member_id,
            "trip_id": trip_id,
            "details": details or {},
        })

    # ------------------------------------------------ views

    def _trip_view(self, trip, viewer, now):
        view = {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "places": trip["places"],
            "places_taken": self._seats(trip),
            "meeting_point": trip["meeting_point"],
            "description": trip["description"],
            "contacts": list(trip["contacts"]),
            "cancelled": trip["cancelled"],
            "cancel_reason": trip["cancel_reason"],
            "me": self._my_state(trip, viewer.member_id, now),
        }
        if viewer.organiser:
            view["going"] = [self._person(b) for b in self._going(trip)]
            view["waiting"] = [self._person(b) for b in self._waiting(trip)]
        else:
            mine = self._booking(trip, viewer.member_id)
            if mine is not None and mine["state"] == GOING:
                view["going"] = [
                    self._public_entry(b) for b in self._going(trip)
                    if b["member_id"] != viewer.member_id and not self._member(b["member_id"])["hidden"]
                ]
        return view

    def _my_state(self, trip, member_id, now):
        booking = self._booking(trip, member_id)
        if booking is None:
            return {"status": "none"}
        if booking["state"] == GOING:
            return {"status": GOING, "guest_name": booking["guest_name"]}
        status = "offered" if self._offer_open(trip, booking, now) else WAITING
        return {"status": status, "position": self._position(trip, booking),
                "guest_name": booking["guest_name"]}

    def _person(self, booking):
        member = self._member(booking["member_id"])
        return {"member_id": member["id"], "name": member["name"], "phone": member["phone"],
                "guest_name": booking["guest_name"]}

    def _public_entry(self, booking):
        member = self._member(booking["member_id"])
        name = display_name(member)
        if booking["guest_name"]:
            name += " + guest"
        return {"name": name}

    # ------------------------------------------------ lookups and small rules

    def _next(self, counter):
        self._data["counters"][counter] += 1
        return self._data["counters"][counter]

    def _new_member(self, email, name, phone, organiser, now):
        member = {
            "id": self._next("member"),
            "email": email,
            "name": name,
            "phone": phone,
            "organiser": organiser,
            "active": True,
            "hidden": False,
            "erased": False,
            "created_at": format_time(now),
        }
        self._data["members"].append(member)
        return member

    def _member(self, member_id):
        return next((m for m in self._data["members"] if m["id"] == member_id), None)

    def _member_or_404(self, member_id):
        member = self._member(member_id)
        if member is None:
            raise ApiError("not_found", "There is no member with that number.")
        return member

    def _active_member(self, member_id):
        member = self._member(member_id)
        if member is None or not member["active"]:
            raise ApiError("not_found", "There is no current member with that number.")
        return member

    def _member_by_email(self, email):
        return next((m for m in self._data["members"] if m["email"] == email), None)

    def _email_of(self, member_id):
        member = self._member(member_id) if member_id is not None else None
        return member["email"] if member else None

    def _organiser_count(self):
        return sum(1 for m in self._data["members"] if m["active"] and m["organiser"])

    def _trip(self, trip_id):
        return next((t for t in self._data["trips"] if t["id"] == trip_id), None)

    def _trip_or_404(self, trip_id):
        trip = self._trip(trip_id)
        if trip is None:
            raise ApiError("not_found", "There is no trip with that number.")
        return trip

    def _booking(self, trip, member_id):
        return next((b for b in trip["bookings"] if b["member_id"] == member_id), None)

    def _going(self, trip):
        return sorted((b for b in trip["bookings"] if b["state"] == GOING), key=lambda b: b["seq"])

    def _waiting(self, trip):
        return sorted((b for b in trip["bookings"] if b["state"] == WAITING), key=lambda b: b["seq"])

    def _position(self, trip, booking):
        return self._waiting(trip).index(booking) + 1

    def _seats(self, trip):
        return sum(self._needed(b) for b in self._going(trip))

    def _free(self, trip):
        return max(0, trip["places"] - self._seats(trip))

    @staticmethod
    def _needed(booking):
        return 2 if booking["guest_name"] else 1

    def _start(self, trip):
        return parse_time(trip["starts_at"])

    def _started(self, trip, now):
        return now >= self._start(trip)

    def _late(self, trip, now):
        start = self._start(trip)
        return start - timedelta(hours=self._config.late_window_hours) <= now < start

    def _offer_open(self, trip, booking, now):
        return (booking["state"] == WAITING and self._late(trip, now)
                and self._free(trip) >= self._needed(booking))

    def _prune_sessions(self, now):
        self._data["sessions"] = [s for s in self._data["sessions"] if parse_time(s["expires_at"]) > now]

    def _prune_login_requests(self, cutoff):
        requests = self._data["login_requests"]
        for email in list(requests):
            kept = [t for t in requests[email] if parse_time(t) > cutoff]
            if kept:
                requests[email] = kept
            else:
                del requests[email]
