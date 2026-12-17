"""The club's rules: members, logins, trips, places and the waiting list.

Everything here is independent of HTTP. Each public method takes the lock,
checks its inputs, changes the in-memory state, saves it, and only then
writes any emails the change caused. A refused request raises ApiError and
changes nothing.
"""

import hashlib
import logging
import secrets
import threading
from datetime import timedelta

from .clock import format_time, parse_time

log = logging.getLogger(__name__)

LOGIN_LINK_LIFETIME = timedelta(hours=1)
REMINDER_BEFORE = timedelta(hours=24)
MAX_PLACES = 1000
MAX_TEXT = 200


class ApiError(Exception):
    """A refused request. Turned into a 4xx JSON reply by the HTTP layer."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _hash(token):
    # Only hashes of login tokens and sessions are stored, so a leaked state
    # file does not let anyone log in.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# --- input checking ---------------------------------------------------------

def _text(body, field, required=True, max_len=MAX_TEXT):
    value = body.get(field)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "invalid_field", "%s must be a non-empty string" % field)
    value = value.strip()
    if len(value) > max_len:
        raise ApiError(400, "invalid_field", "%s is too long (max %d)" % (field, max_len))
    return value


def _email(body):
    value = _text(body, "email", max_len=254).lower()
    local, _, domain = value.partition("@")
    if not local or "." not in domain or " " in value:
        raise ApiError(400, "invalid_field", "email is not a valid address")
    return value


def _places(body):
    value = body.get("places")
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_PLACES:
        raise ApiError(400, "invalid_field", "places must be a whole number from 1 to %d" % MAX_PLACES)
    return value


def _starts_at(body, now):
    try:
        value = parse_time(body.get("starts_at"))
    except (ValueError, TypeError):
        raise ApiError(400, "invalid_field", "starts_at must be an ISO 8601 time, e.g. 2027-05-01T08:00:00Z")
    if value <= now:
        raise ApiError(400, "invalid_field", "starts_at must be in the future")
    return value


def _bool(body, field, default=False):
    value = body.get(field, default)
    if not isinstance(value, bool):
        raise ApiError(400, "invalid_field", "%s must be true or false" % field)
    return value


class Club:
    def __init__(self, store, outbox, clock, login_url):
        self.store = store
        self.outbox = outbox
        self.clock = clock
        self.login_url = login_url
        self.lock = threading.RLock()
        self.state = store.load()
        self._pending_mail = []

    # --- plumbing -----------------------------------------------------------

    def _now(self):
        return self.clock.now()

    def _mail(self, member, subject, body, kind):
        self._pending_mail.append((member["email"], subject, body, kind))

    def _commit(self):
        """Save the state, then send the emails the change produced."""
        self.store.save(self.state)
        mail, self._pending_mail = self._pending_mail, []
        sent_at = format_time(self._now())
        for to, subject, body, kind in mail:
            try:
                self.outbox.send(to, subject, body, kind, sent_at)
            except OSError:
                log.exception("could not write email to %s (%s)", to, subject)

    def _member(self, member_id):
        member = self.state["members"].get(str(member_id))
        if member is None:
            raise ApiError(404, "not_found", "no such member")
        return member

    def _trip(self, trip_id):
        trip = self.state["trips"].get(str(trip_id))
        if trip is None:
            raise ApiError(404, "not_found", "no such trip")
        return trip

    def _find_member_by_email(self, email):
        for member in self.state["members"].values():
            if member["email"] == email:
                return member
        return None

    def _organisers(self):
        return [m for m in self.state["members"].values() if m["organiser"]]

    def _require_organiser(self, user):
        if not user["organiser"]:
            raise ApiError(403, "forbidden", "only organisers can do this")

    # --- setup --------------------------------------------------------------

    def ensure_organiser(self, email):
        """Make sure the club always has an organiser.

        On the first start (or if somehow no organisers are left) the person
        in ORGANISER_EMAIL is created, or promoted, as an organiser.
        """
        with self.lock:
            if self._organisers() or not email:
                return
            email = email.strip().lower()
            member = self._find_member_by_email(email)
            if member is None:
                self._create_member(email, email.split("@")[0], "", True)
            else:
                member["organiser"] = True
            self._commit()
            log.info("%s is an organiser", email)

    # --- logging in ---------------------------------------------------------

    def request_login(self, body):
        email = _email(body)
        with self.lock:
            now = self._now()
            self._forget_expired_login_tokens(now)
            member = self._find_member_by_email(email)
            if member is None:
                # Same reply as for a member, so the endpoint can't be used to
                # find out who is in the club.
                log.info("login requested for unknown address")
                return
            token = secrets.token_urlsafe(32)
            self.state["login_tokens"][_hash(token)] = {
                "member_id": member["id"],
                "expires_at": format_time(now + LOGIN_LINK_LIFETIME),
            }
            minutes = int(LOGIN_LINK_LIFETIME.total_seconds() // 60)
            self._mail(
                member,
                "Your login link",
                "Hello %s,\n\nUse this link to log in to the walking club:\n\n%s?token=%s\n\n"
                "The link works once and expires in %d minutes. If you did not ask "
                "for it, you can ignore this email.\n"
                % (member["name"], self.login_url, token, minutes),
                "login",
            )
            self._commit()

    def _forget_expired_login_tokens(self, now):
        tokens = self.state["login_tokens"]
        for key in [k for k, t in tokens.items() if parse_time(t["expires_at"]) <= now]:
            del tokens[key]

    def login(self, body):
        token = body.get("token")
        if not isinstance(token, str) or not token:
            raise ApiError(400, "invalid_field", "token is required")
        with self.lock:
            entry = self.state["login_tokens"].pop(_hash(token), None)
            if entry is None or parse_time(entry["expires_at"]) <= self._now():
                raise ApiError(401, "invalid_token", "this login link is invalid, used or expired")
            member = self.state["members"].get(str(entry["member_id"]))
            if member is None:
                raise ApiError(401, "invalid_token", "this login link is invalid, used or expired")
            session = secrets.token_urlsafe(32)
            self.state["sessions"][_hash(session)] = {
                "member_id": member["id"],
                "created_at": format_time(self._now()),
            }
            self._commit()
            return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}

    def authenticate(self, session):
        """The member a session belongs to, or ApiError 401."""
        with self.lock:
            entry = self.state["sessions"].get(_hash(session)) if session else None
            member = entry and self.state["members"].get(str(entry["member_id"]))
            if not member:
                raise ApiError(401, "unauthorised", "log in first")
            return member

    def logout(self, session):
        with self.lock:
            if self.state["sessions"].pop(_hash(session), None) is not None:
                self._commit()

    # --- members ------------------------------------------------------------

    def _create_member(self, email, name, phone, organiser):
        member_id = self.state["next_member_id"]
        self.state["next_member_id"] += 1
        member = {
            "id": member_id,
            "email": email,
            "name": name,
            "phone": phone,
            "organiser": organiser,
            "created_at": format_time(self._now()),
        }
        self.state["members"][str(member_id)] = member
        return member

    def add_member(self, user, body):
        self._require_organiser(user)
        email = _email(body)
        name = _text(body, "name")
        phone = _text(body, "phone", required=False, max_len=50) or ""
        organiser = _bool(body, "organiser")
        with self.lock:
            if self._find_member_by_email(email):
                raise ApiError(409, "email_taken", "there is already a member with this email")
            member = self._create_member(email, name, phone, organiser)
            self._commit()
            return {"id": member["id"]}

    def list_members(self, user):
        self._require_organiser(user)
        with self.lock:
            members = sorted(self.state["members"].values(), key=lambda m: m["name"].lower())
            return {"members": [self.member_view(m) for m in members]}

    @staticmethod
    def member_view(member):
        return {k: member[k] for k in ("id", "email", "name", "phone", "organiser")}

    def remove_member(self, user, member_id):
        """Remove a member entirely: their details, logins and trip places.

        Their places go to the next people waiting. The last organiser can't
        be removed, or nobody could run the club any more.
        """
        self._require_organiser(user)
        with self.lock:
            member = self._member(member_id)
            if member["organiser"] and len(self._organisers()) == 1:
                raise ApiError(409, "last_organiser", "the club's last organiser can't be removed")
            mid = member["id"]
            now = self._now()
            for trip in self.state["trips"].values():
                if mid in trip["waiting"]:
                    trip["waiting"].remove(mid)
                if mid in trip["going"]:
                    trip["going"].remove(mid)
                    if not trip["cancelled"] and now < parse_time(trip["starts_at"]):
                        self._fill_places(trip)
                if mid in trip["reminded"]:
                    trip["reminded"].remove(mid)
            for table in ("sessions", "login_tokens"):
                entries = self.state[table]
                for key in [k for k, e in entries.items() if e["member_id"] == mid]:
                    del entries[key]
            del self.state["members"][str(mid)]
            self._commit()

    # --- trips --------------------------------------------------------------

    def create_trip(self, user, body):
        self._require_organiser(user)
        title = _text(body, "title")
        places = _places(body)
        with self.lock:
            starts_at = _starts_at(body, self._now())
            trip_id = self.state["next_trip_id"]
            self.state["next_trip_id"] += 1
            self.state["trips"][str(trip_id)] = {
                "id": trip_id,
                "title": title,
                "starts_at": format_time(starts_at),
                "places": places,
                "going": [],     # member ids, in the order they got a place
                "waiting": [],   # member ids, first in line first
                "reminded": [],  # member ids already sent this trip's reminder
                "cancelled": False,
                "created_by": user["id"],
                "created_at": format_time(self._now()),
            }
            self._commit()
            return {"id": trip_id}

    def update_trip(self, user, trip_id, body):
        self._require_organiser(user)
        with self.lock:
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                raise ApiError(409, "trip_cancelled", "this trip has been cancelled")
            # Check everything before changing anything.
            title = _text(body, "title") if "title" in body else None
            places = _places(body) if "places" in body else None
            starts_at = _starts_at(body, self._now()) if "starts_at" in body else None
            if places is not None and places < len(trip["going"]):
                raise ApiError(
                    409, "too_few_places",
                    "%d people already have a place; ask some to drop out, or remove them, "
                    "before reducing places below that" % len(trip["going"]),
                )

            if title is not None:
                trip["title"] = title
            if starts_at is not None and format_time(starts_at) != trip["starts_at"]:
                old = trip["starts_at"]
                trip["starts_at"] = format_time(starts_at)
                trip["reminded"] = []  # the old reminder had the old time in it
                for mid in trip["going"] + trip["waiting"]:
                    self._mail(
                        self._member(mid),
                        "Time changed: %s" % trip["title"],
                        "Hello %s,\n\n%s has moved from %s to %s.\n\n%s\n"
                        % (self._member(mid)["name"], trip["title"], old, trip["starts_at"],
                           self._your_status_line(trip, mid)),
                        "changed",
                    )
            if places is not None:
                trip["places"] = places
                self._fill_places(trip)
            self._commit()

    def cancel_trip(self, user, trip_id):
        self._require_organiser(user)
        with self.lock:
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                raise ApiError(409, "trip_cancelled", "this trip is already cancelled")
            trip["cancelled"] = True
            for mid in trip["going"] + trip["waiting"]:
                member = self._member(mid)
                self._mail(
                    member,
                    "Cancelled: %s" % trip["title"],
                    "Hello %s,\n\nSorry, %s on %s has been cancelled.\n"
                    % (member["name"], trip["title"], trip["starts_at"]),
                    "cancelled",
                )
            self._commit()

    def list_trips(self, user):
        with self.lock:
            trips = sorted(self.state["trips"].values(), key=lambda t: (t["starts_at"], t["id"]))
            return {"trips": [self._trip_view(t, user) for t in trips]}

    def get_trip(self, user, trip_id):
        with self.lock:
            return self._trip_view(self._trip(trip_id), user, detail=user["organiser"])

    def _trip_view(self, trip, user, detail=False):
        uid = user["id"]
        view = {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "places": trip["places"],
            "places_taken": len(trip["going"]),
            "places_left": max(0, trip["places"] - len(trip["going"])),
            "waiting_count": len(trip["waiting"]),
            "cancelled": trip["cancelled"],
            # The asking member's own standing, so screens can show the right button.
            "my_status": "going" if uid in trip["going"] else "waiting" if uid in trip["waiting"] else None,
        }
        if uid in trip["waiting"]:
            view["my_position"] = trip["waiting"].index(uid) + 1
        if detail:
            view["going"] = [self._person(mid) for mid in trip["going"]]
            view["waiting"] = [self._person(mid) for mid in trip["waiting"]]
        return view

    def _person(self, member_id):
        member = self._member(member_id)
        return {"member_id": member["id"], "name": member["name"], "phone": member["phone"]}

    # --- signing up and dropping out ---------------------------------------

    def _check_open(self, trip):
        if trip["cancelled"]:
            raise ApiError(409, "trip_cancelled", "this trip has been cancelled")
        if self._now() >= parse_time(trip["starts_at"]):
            raise ApiError(409, "trip_started", "this trip has already started")

    def signup(self, user, trip_id):
        with self.lock:
            if str(user["id"]) not in self.state["members"]:
                raise ApiError(401, "unauthorised", "log in first")  # removed meanwhile
            trip = self._trip(trip_id)
            self._check_open(trip)
            uid = user["id"]
            if uid not in trip["going"] and uid not in trip["waiting"]:
                if len(trip["going"]) < trip["places"]:
                    trip["going"].append(uid)
                    self._mail(
                        user,
                        "You're going: %s" % trip["title"],
                        "Hello %s,\n\nYou have a place on %s on %s.\n\n"
                        "If you can't come after all, please drop out so someone else can go.\n"
                        % (user["name"], trip["title"], trip["starts_at"]),
                        "going",
                    )
                else:
                    trip["waiting"].append(uid)
                    self._mail(
                        user,
                        "Waiting list: %s" % trip["title"],
                        "Hello %s,\n\n%s on %s is full. You are number %d on the waiting list; "
                        "we'll email you if a place comes up.\n"
                        % (user["name"], trip["title"], trip["starts_at"], len(trip["waiting"])),
                        "waiting",
                    )
                self._commit()
            # Signing up again just reports where you stand.
            if uid in trip["going"]:
                return {"status": "going"}
            return {"status": "waiting", "position": trip["waiting"].index(uid) + 1}

    def dropout(self, user, trip_id):
        with self.lock:
            trip = self._trip(trip_id)
            self._check_open(trip)
            uid = user["id"]
            if uid in trip["going"]:
                trip["going"].remove(uid)
                if uid in trip["reminded"]:
                    trip["reminded"].remove(uid)
                what = "your place on"
                self._fill_places(trip)
            elif uid in trip["waiting"]:
                trip["waiting"].remove(uid)
                what = "the waiting list for"
            else:
                raise ApiError(409, "not_signed_up", "you are not signed up for this trip")
            self._mail(
                user,
                "Dropped out: %s" % trip["title"],
                "Hello %s,\n\nYou have given up %s %s on %s.\n"
                % (user["name"], what, trip["title"], trip["starts_at"]),
                "dropped",
            )
            self._commit()

    def _fill_places(self, trip):
        """Give free places to the people at the front of the waiting list."""
        while trip["waiting"] and len(trip["going"]) < trip["places"]:
            mid = trip["waiting"].pop(0)
            trip["going"].append(mid)
            member = self._member(mid)
            self._mail(
                member,
                "You have a place: %s" % trip["title"],
                "Hello %s,\n\nGood news: a place has come up on %s on %s and it's yours.\n\n"
                "If you can't come after all, please drop out so someone else can go.\n"
                % (member["name"], trip["title"], trip["starts_at"]),
                "promoted",
            )

    def _your_status_line(self, trip, member_id):
        if member_id in trip["going"]:
            return "You still have a place. If the new time doesn't suit you, please drop out."
        return "You are number %d on the waiting list." % (trip["waiting"].index(member_id) + 1)

    # --- timed work ---------------------------------------------------------

    def run_due_work(self):
        """Send reminders that are due. Called about twice a second.

        Everyone with a place gets one reminder once the trip is less than
        REMINDER_BEFORE away, including people who get a place after the
        first reminders went out.
        """
        with self.lock:
            now = self._now()
            changed = False
            for trip in self.state["trips"].values():
                if trip["cancelled"]:
                    continue
                starts_at = parse_time(trip["starts_at"])
                if not starts_at - REMINDER_BEFORE <= now < starts_at:
                    continue
                for mid in trip["going"]:
                    if mid in trip["reminded"]:
                        continue
                    trip["reminded"].append(mid)
                    changed = True
                    member = self._member(mid)
                    self._mail(
                        member,
                        "Reminder: %s" % trip["title"],
                        "Hello %s,\n\nA reminder that you have a place on %s, starting %s.\n\n"
                        "If you can't come after all, please drop out so someone else can go.\n"
                        % (member["name"], trip["title"], trip["starts_at"]),
                        "reminder",
                    )
            if changed:
                self._commit()
