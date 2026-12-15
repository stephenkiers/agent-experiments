"""The club's operations: what each call does, who may do it, and the mail it causes.

Every public method runs under one lock. Before it acts, the clock is read and due work is done
(reminders, lapsed offers, the organisers' alert). After it acts, the state is saved, and only
then is the mail handed to the sender, so nobody is told about a change that is not on disk.

Methods return (status, body). Refusals raise ApiError, whose message is shown to people as it is.
"""

import functools
import hashlib
import json
import secrets
import threading

from . import rules
from .clock import format_time, parse_time
from .config import is_email, normalise_email
from .errors import ApiError, ClockError
from .storage import export_document

TOKEN_SECONDS = 7 * 24 * 3600
SESSION_SECONDS = 90 * 24 * 3600
LINK_WINDOW_SECONDS = 3600
LINKS_PER_WINDOW = 3
GUEST_NAME_LIMIT = 80

LINK_REPLY = "If that address belongs to a member of the club, a login link is on its way."
NOT_A_MEMBER = "That address is not a member of the club."
NEED_LOGIN = "Please log in first."
SESSION_ENDED = "Your session has ended. Please log in again."
ORGANISERS_ONLY = "Only organisers can do that."
MEMBERS_ONLY_SELF = "Members can only make changes for themselves."
PLACE_GONE = "Sorry, that place has already gone."
CANCELLED = "This trip has been cancelled, so nothing more can be done on it."
CLOCK_BROKEN = "The server cannot read its clock file, so it cannot answer right now."
TITLE_NEEDED = "Please give the trip a title of up to 200 characters."
START_NEEDED = "Please give the start time as an ISO 8601 UTC time, such as 2027-05-01T08:00:00Z."
PLACES_NEEDED = "Please give the number of places as a whole number of at least one."
EMAIL_NEEDED = "Please give an email address for the member."
EMAIL_BAD = "That does not look like an email address."
NAME_NEEDED = "Please give the member's name."
PHONE_BAD = "Please give the phone number as text."
FLAG_BAD = "Please say true or false for whether the member is an organiser."
GUEST_BAD = "Please give your guest's name, or leave the guest out."
GUEST_NOT_ALLOWED = "Guests are not allowed on trips at this club."
GUEST_EXISTS = "You already have a guest booked on this trip."
GUEST_ON_OFFER = "Your place is on offer, so a guest can be added once you have accepted it."
GUEST_NO_ROOM = "The trip is full, so there is no room for a guest."
CONTACTS_BAD = "Please give the contacts as a list of organisers' member numbers."
CONTACT_NOT_ORGANISER = "Each contact must be an organiser of the club."
PATCH_EMPTY = "Please send at least one thing to change."
PATCH_UNKNOWN = "You can only change the title, the start time, the places or the contacts."
PATCHABLE = {"title", "starts_at", "places", "contacts"}
MEMBER_REMOVED = "That member has been removed from the club."
LAST_ORGANISER = "You cannot remove the last organiser of the club."
MEMBER_NOT_FOUND = "We could not find that member."
TRIP_NOT_FOUND = "We could not find that trip."
DUPLICATE_MEMBER = "That email address already belongs to a member of the club."
BODY_NOT_OBJECT = "The request body must be a JSON object."
STARTED_SIGNUP = "This trip has already started, so it is too late to sign up."
STARTED_DROPOUT = "This trip has already started, so it is too late to drop out. Please speak to the organiser."
STARTED_ACCEPT = "This trip has already started, so it is too late to take a place."


def _operation(method):
    """Run a public method under the lock, with the clock read first and the result saved after."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            self._begin()
            try:
                return method(self, *args, **kwargs)
            finally:
                self._finish()

    return wrapper


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def _snapshot(trip):
    return json.dumps(trip, sort_keys=True)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def public_name(name):
    """How a member without organiser rights sees someone: first name and an initial."""
    parts = name.split()
    if len(parts) <= 1:
        return name.strip()
    return f"{parts[0]} {parts[-1][0]}."


def _require_organiser(actor):
    if not actor["organiser"]:
        raise ApiError(403, ORGANISERS_ONLY)


def _email_field(body):
    value = body.get("email")
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, EMAIL_NEEDED)
    email = normalise_email(value)
    if not is_email(email):
        raise ApiError(400, EMAIL_BAD)
    return email


def _text_field(body, key, message, max_length):
    value = body.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_length:
        raise ApiError(400, message)
    return value.strip()


def _time_field(body, key):
    value = body.get(key)
    if not isinstance(value, str):
        raise ApiError(400, START_NEEDED)
    try:
        return parse_time(value)
    except ValueError as exc:
        raise ApiError(400, START_NEEDED) from exc


def _count_field(body, key):
    value = body.get(key)
    if not _is_int(value) or value < 1:
        raise ApiError(400, PLACES_NEEDED)
    return value


def _flag_field(body, key):
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise ApiError(400, FLAG_BAD)
    return value


def _guest_field(body):
    value = body.get("guest_name")
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > GUEST_NAME_LIMIT:
        raise ApiError(400, GUEST_BAD)
    return value.strip()


class Club:
    """The running service. Holds the state and does everything the HTTP layer asks for."""

    def __init__(self, *, config, state, store, clock, templates, sender, auth_mode):
        self._config = config
        self._state = state
        self._store = store
        self._clock = clock
        self._templates = templates
        self._sender = sender
        self._auth_mode = auth_mode
        self._lock = threading.RLock()
        self._now = None
        self._dirty = False
        self._outbox = []

    # ------------------------------------------------------------------ lifecycle

    def ensure_organiser(self, email):
        """Make sure the first organiser from ORGANISER_EMAIL exists and is switched on."""
        with self._lock:
            member = self._member_by_email(email)
            if member is None:
                self._new_member(email, email, "", organiser=True)
            else:
                member["organiser"] = True
                member["active"] = True
            self._store.save(self._state)

    def has_organiser(self):
        return any(m["organiser"] and m["active"] for m in self._state["members"])

    def health(self):
        return 200, {"status": "ok"}

    @_operation
    def housekeeping(self):
        """Carry out timed work. The timer calls this twice a second; _begin does the work."""
        return None

    def _begin(self):
        try:
            self._now = self._clock.now()
        except ClockError as exc:
            raise ApiError(500, CLOCK_BROKEN) from exc
        if self._forget_expired():
            self._dirty = True
        for trip in self._state["trips"]:
            self._settle(trip)

    def _finish(self):
        if self._dirty:
            self._store.save(self._state)
            self._dirty = False
        outbox, self._outbox = self._outbox, []
        failures = []
        for message in outbox:
            try:
                self._sender(message)
            except Exception as exc:  # a failed mail is kept for the organisers, never lost
                failures.append({
                    "at": self._zoned(self._now),
                    "kind": message["kind"],
                    "to": message["to"],
                    "subject": message["subject"],
                    "body": message["body"],
                    "reply_to": message["reply_to"],
                    "error": f"{type(exc).__name__}: {exc}",
                })
        if failures:
            self._state["mail_failures"].extend(failures)
            self._store.save(self._state)

    def _forget_expired(self):
        """Drop login links, sessions and old request times that no longer matter."""
        state = self._state
        now = self._now.timestamp()
        before = (len(state["login_tokens"]), len(state["sessions"]), len(state["link_requests"]))
        state["login_tokens"] = {k: v for k, v in state["login_tokens"].items()
                                 if now - v["issued_at"] < TOKEN_SECONDS}
        state["sessions"] = {k: v for k, v in state["sessions"].items() if now < v["expires_at"]}
        recent = {}
        for email, times in state["link_requests"].items():
            kept = [t for t in times if now - t < LINK_WINDOW_SECONDS]
            if kept:
                recent[email] = kept
        state["link_requests"] = recent
        after = (len(state["login_tokens"]), len(state["sessions"]), len(state["link_requests"]))
        return before != after

    # ------------------------------------------------------------------ logging in

    @_operation
    def authenticate(self, headers):
        """Return the member making the call, or refuse with 401."""
        if self._auth_mode == "header":
            raw = (headers.get("X-Member-Email") or "").strip()
            if not raw:
                raise ApiError(401, "Please say who you are with the X-Member-Email header.")
            member = self._member_by_email(normalise_email(raw))
            if member is None or not member["active"]:
                raise ApiError(401, NOT_A_MEMBER)
            return member

        scheme, _, token = (headers.get("Authorization") or "").partition(" ")
        if scheme != "Bearer" or not token.strip():
            raise ApiError(401, NEED_LOGIN)
        session = self._state["sessions"].get(_digest(token.strip()))
        if session is None or self._now.timestamp() >= session["expires_at"]:
            raise ApiError(401, SESSION_ENDED)
        member = self._member_by_id(session["member_id"])
        if member is None or not member["active"]:
            raise ApiError(401, SESSION_ENDED)
        return member

    @_operation
    def request_login(self, body):
        if self._auth_mode == "header":
            raise ApiError(403, "Login links are not used on this server, so there is nothing to request.")
        email = _email_field(body)
        now = self._now.timestamp()
        recent = [t for t in self._state["link_requests"].get(email, []) if now - t < LINK_WINDOW_SECONDS]
        within_limit = len(recent) < LINKS_PER_WINDOW
        recent.append(now)
        self._state["link_requests"][email] = recent
        self._dirty = True

        member = self._member_by_email(email)
        if within_limit and member is not None and member["active"]:
            token = secrets.token_urlsafe(32)
            self._state["login_tokens"][_digest(token)] = {"member_id": member["id"], "issued_at": now}
            values = self._base_values()
            values["link"] = f"{self._config.site_url}/login?token={token}"
            self._queue_mail("login", member["email"], values, self._club_contact_list())
        # The reply is the same whether or not the address belongs to a member.
        return 200, {"message": LINK_REPLY}

    @_operation
    def exchange_login(self, body):
        if self._auth_mode == "header":
            raise ApiError(403, "Login links are not used on this server, so there is nothing to exchange.")
        token = body.get("token")
        if not isinstance(token, str) or not token.strip():
            raise ApiError(400, "Please send the token from your login link.")
        record = self._state["login_tokens"].get(_digest(token.strip()))
        if record is None:
            raise ApiError(401, "That login link is not valid. Please ask for a new one.")
        member = self._member_by_id(record["member_id"])
        if member is None or not member["active"]:
            raise ApiError(401, "That login link is not valid. Please ask for a new one.")

        session = secrets.token_urlsafe(32)
        self._state["sessions"][_digest(session)] = {
            "member_id": member["id"],
            "expires_at": self._now.timestamp() + SESSION_SECONDS,
        }
        self._dirty = True
        return 200, {"session": session, "member_id": member["id"], "organiser": member["organiser"]}

    # ------------------------------------------------------------------ members

    @_operation
    def add_member(self, actor, body):
        _require_organiser(actor)
        email = _email_field(body)
        name = _text_field(body, "name", NAME_NEEDED, 100)
        phone = body.get("phone") or ""
        if not isinstance(phone, str):
            raise ApiError(400, PHONE_BAD)
        organiser = _flag_field(body, "organiser")
        if self._member_by_email(email) is not None:
            raise ApiError(409, DUPLICATE_MEMBER)

        member = self._new_member(email, name, phone.strip(), organiser=organiser)
        self._log(actor, "member_added", member=member)
        return 201, {"id": member["id"]}

    @_operation
    def remove_member(self, actor, member_id):
        """Switch a member off. Their places on trips that have not started are freed."""
        _require_organiser(actor)
        member = self._member_or_404(member_id)
        if not member["active"]:
            return 200, {}
        if member["organiser"] and not self._other_organiser_exists(member):
            raise ApiError(409, LAST_ORGANISER)

        member["active"] = False
        self._dirty = True
        for trip in self._state["trips"]:
            if trip["cancelled"] or rules.is_started(trip, self._now):
                continue
            if rules.find_booking(trip, member["id"]) is not None:
                rules.remove_booking(trip, member["id"])
            trip["contacts"] = [c for c in trip["contacts"] if c != member["id"]]
            self._settle(trip)
        self._log(actor, "member_removed", member=member)
        return 200, {}

    def _other_organiser_exists(self, member):
        return any(m["organiser"] and m["active"] and m is not member for m in self._state["members"])

    # ------------------------------------------------------------------ trips

    @_operation
    def create_trip(self, actor, body):
        _require_organiser(actor)
        title = _text_field(body, "title", TITLE_NEEDED, 200)
        starts = _time_field(body, "starts_at")
        places = _count_field(body, "places")
        trip = {
            "id": self._next("trip"),
            "title": title,
            "starts_at": format_time(starts),
            "places": places,
            "cancelled": False,
            "contacts": [actor["id"]],
            "bookings": [],
            "offer": None,
            "late_recipients": [],
            "alert_sent": False,
        }
        self._state["trips"].append(trip)
        self._dirty = True
        self._settle(trip)
        self._log(actor, "trip_created", trip_id=trip["id"])
        return 201, {"id": trip["id"]}

    @_operation
    def update_trip(self, actor, trip_id, body):
        """Change a trip's title, start time, places or contacts. Mail goes to people who are on it."""
        _require_organiser(actor)
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            raise ApiError(409, CANCELLED)
        if not body:
            raise ApiError(400, PATCH_EMPTY)
        if set(body) - PATCHABLE:
            raise ApiError(400, PATCH_UNKNOWN)

        changes = {}
        if "title" in body:
            changes["title"] = _text_field(body, "title", TITLE_NEEDED, 200)
        if "starts_at" in body:
            changes["starts_at"] = format_time(_time_field(body, "starts_at"))
        if "places" in body:
            changes["places"] = _count_field(body, "places")
        if "contacts" in body:
            changes["contacts"] = self._contact_ids(body["contacts"])

        summary = []
        if "title" in changes and changes["title"] != trip["title"]:
            summary.append(f"The title is now {changes['title']}.")
        if "starts_at" in changes and changes["starts_at"] != trip["starts_at"]:
            summary.append(f"The start time is now {self._local(parse_time(changes['starts_at']))}.")

        trip.update(changes)
        self._dirty = True
        self._log(actor, "trip_changed", trip_id=trip["id"])
        self._settle(trip)
        if summary:
            for booking in list(trip["bookings"]):
                member = self._member_by_id(booking["member_id"])
                if member is not None:
                    self._mail_member(member, "trip_changed", trip, {"change_summary": " ".join(summary)})
        return 200, self._organiser_view(trip, actor)

    @_operation
    def cancel_trip(self, actor, trip_id):
        """Cancel a trip. It stays listed, marked cancelled, and everyone on it is told."""
        _require_organiser(actor)
        trip = self._trip(trip_id)
        if not trip["cancelled"]:
            trip["cancelled"] = True
            trip["offer"] = None
            trip["late_recipients"] = []
            self._dirty = True
            for booking in list(trip["bookings"]):
                member = self._member_by_id(booking["member_id"])
                if member is not None:
                    self._mail_member(member, "trip_cancelled", trip, {})
            self._log(actor, "trip_cancelled", trip_id=trip["id"])
        return 200, self._organiser_view(trip, actor)

    @_operation
    def list_trips(self, actor, include_past=False):
        trips = sorted(self._state["trips"], key=lambda t: (rules.starts(t), t["id"]))
        items = []
        for trip in trips:
            if not include_past and rules.is_started(trip, self._now):
                continue
            items.append(self._summary(trip, actor))
        return 200, {"trips": items}

    @_operation
    def get_trip(self, actor, trip_id):
        trip = self._trip(trip_id)
        if actor["organiser"]:
            return 200, self._organiser_view(trip, actor)
        return 200, self._member_view(trip, actor)

    @_operation
    def signup(self, actor, trip_id, body):
        member = self._acting_member(actor, body)
        trip = self._trip(trip_id)
        self._require_open(trip, STARTED_SIGNUP)
        guest = _guest_field(body)
        if guest is not None and self._config.guest_limit == 0:
            raise ApiError(400, GUEST_NOT_ALLOWED)

        booking = rules.find_booking(trip, member["id"])
        if booking is None:
            booking = rules.join(trip, member["id"], guest, self._next("seq"))
            changed = True
        else:
            changed = self._add_guest(trip, booking, guest)
        if changed:
            self._dirty = True
        if member["id"] != actor["id"]:
            self._log(actor, "signup", member=member, trip_id=trip["id"])

        notices = self._settle(trip)
        if changed and not any(n.member_id == member["id"] for n in notices):
            self._confirm(trip, member, booking)
        return 200, self._join_status(trip, member)

    @_operation
    def dropout(self, actor, trip_id, body):
        member = self._acting_member(actor, body)
        trip = self._trip(trip_id)
        self._require_open(trip, STARTED_DROPOUT)

        booking = rules.find_booking(trip, member["id"])
        if booking is None:
            return 200, {"status": "none"}
        was_going = booking["state"] == "going"
        rules.remove_booking(trip, member["id"])
        self._dirty = True
        if was_going and rules.is_late(trip, self._now, self._config):
            # A seat has opened in the late window: everyone waiting is told again.
            trip["late_recipients"] = []
        if member["id"] == actor["id"]:
            self._mail_member(member, "dropped", trip, {})
        else:
            self._mail_member(member, "removed", trip, {})
            self._log(actor, "dropout", member=member, trip_id=trip["id"])
        self._settle(trip)
        return 200, {"status": "none"}

    @_operation
    def accept(self, actor, trip_id):
        """Take a place that is on offer to you, or, in the late window, any place that is open."""
        trip = self._trip(trip_id)
        self._require_open(trip, STARTED_ACCEPT)

        booking = rules.find_booking(trip, actor["id"])
        if booking is not None and booking["state"] == "going":
            return 200, {"status": "going"}

        late = rules.is_late(trip, self._now, self._config)
        guest_dropped = False
        if booking is not None and booking["state"] == "offered":
            # The single place on offer is taken without the guest.
            guest_dropped = booking["guest_name"] is not None
            booking["guest_name"] = None
            booking["state"] = "going"
            trip["offer"] = None
        elif booking is not None and booking["state"] == "waiting" and late \
                and rules.free_seats(trip) > 0:
            if booking["guest_name"] and rules.free_seats(trip) < 2:
                guest_dropped = True
                booking["guest_name"] = None
            booking["state"] = "going"
        else:
            raise ApiError(409, PLACE_GONE)

        self._dirty = True
        if late and rules.free_seats(trip) <= 0:
            self._tell_others_place_gone(trip, actor)
        self._mail_member(actor, "promoted", trip, {"guest_dropped": guest_dropped})
        self._settle(trip)
        return 200, {"status": "going"}

    # ------------------------------------------------------------------ organisers' records

    @_operation
    def export(self, actor):
        _require_organiser(actor)
        return 200, export_document(self._state)

    @_operation
    def activity_log(self, actor):
        _require_organiser(actor)
        return 200, {"log": list(self._state["log"])}

    @_operation
    def mail_failures(self, actor):
        _require_organiser(actor)
        return 200, {"failures": list(self._state["mail_failures"])}

    # ------------------------------------------------------------------ rules helpers

    def _settle(self, trip):
        before = _snapshot(trip)
        notices = rules.settle(trip, self._now, self._config, lambda: self._next("seq"))
        if notices or _snapshot(trip) != before:
            self._dirty = True
        self._notify(trip, notices)
        return notices

    def _require_open(self, trip, started_message):
        if trip["cancelled"]:
            raise ApiError(409, CANCELLED)
        if rules.is_started(trip, self._now):
            raise ApiError(409, started_message)

    def _acting_member(self, actor, body):
        """The member a call is for: the caller, or, for an organiser, the member named in the body."""
        member_id = body.get("member_id")
        if member_id is None:
            return actor
        if not _is_int(member_id):
            raise ApiError(400, MEMBER_NOT_FOUND)
        if member_id == actor["id"]:
            return actor
        if not actor["organiser"]:
            raise ApiError(403, MEMBERS_ONLY_SELF)
        member = self._member_or_404(member_id)
        if not member["active"]:
            raise ApiError(409, MEMBER_REMOVED)
        return member

    def _add_guest(self, trip, booking, guest):
        """Add a guest to an existing booking. Returns True if anything changed."""
        if guest is None or guest == booking["guest_name"]:
            return False
        if booking["guest_name"]:
            raise ApiError(409, GUEST_EXISTS)
        if booking["state"] == "offered":
            raise ApiError(409, GUEST_ON_OFFER)
        if booking["state"] == "going" and rules.free_seats(trip) < 1:
            raise ApiError(409, GUEST_NO_ROOM)
        booking["guest_name"] = guest
        return True

    def _tell_others_place_gone(self, trip, winner):
        for member_id in trip["late_recipients"]:
            if member_id == winner["id"]:
                continue
            other = rules.find_booking(trip, member_id)
            member = self._member_by_id(member_id)
            if other is not None and other["state"] == "waiting" and member is not None:
                self._mail_member(member, "place_taken", trip, {})
        trip["late_recipients"] = []

    def _join_status(self, trip, member):
        booking = rules.find_booking(trip, member["id"])
        if booking is None:
            return {"status": "none"}
        if booking["state"] == "going":
            return {"status": "going"}
        status = {"status": "waiting", "waiting": True,
                  "position": rules.position(trip, member["id"])}
        if booking["state"] == "offered":
            status["offered"] = True
        return status

    def _confirm(self, trip, member, booking):
        """Tell a member where they stand after they have signed up or changed their booking."""
        if booking["state"] == "going":
            self._mail_member(member, "going", trip, {})
        elif booking["state"] == "waiting":
            self._mail_member(member, "waiting", trip,
                              {"position": rules.position(trip, member["id"])})

    # ------------------------------------------------------------------ views

    def _zoned(self, moment):
        """Times shown to people are in the club's own zone, with its offset (decision A1)."""
        return moment.astimezone(self._config.zone).isoformat(timespec="seconds")

    def _base(self, trip):
        return {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": self._zoned(rules.starts(trip)),
            "places": trip["places"],
            "places_taken": rules.taken(trip),
            "cancelled": trip["cancelled"],
        }

    def _summary(self, trip, actor):
        view = self._base(trip)
        view["me"] = self._me(trip, actor)
        return view

    def _member_view(self, trip, actor):
        """What a member sees: their own place or position, and the count of people going.

        Only someone with a place sees who is going, by first name and initial.
        """
        view = self._base(trip)
        view["me"] = self._me(trip, actor)
        if view["me"]["status"] == "going":
            names = []
            for booking in trip["bookings"]:
                if booking["state"] != "going":
                    continue
                names.append({"name": public_name(self._name_of(booking["member_id"]))})
                if booking["guest_name"]:
                    names.append({"name": public_name(booking["guest_name"])})
            view["going"] = names
        return view

    def _organiser_view(self, trip, actor):
        view = self._base(trip)
        view["contacts"] = list(trip["contacts"])
        view["going"] = [self._person(b) for b in trip["bookings"] if b["state"] == "going"]
        waiting = []
        for index, booking in enumerate(rules.queue(trip), start=1):
            entry = self._person(booking)
            entry["position"] = index
            entry["offered"] = booking["state"] == "offered"
            waiting.append(entry)
        view["waiting"] = waiting
        view["me"] = self._me(trip, actor)
        return view

    def _person(self, booking):
        member = self._member_by_id(booking["member_id"])
        return {
            "member_id": booking["member_id"],
            "name": member["name"] if member else "",
            "phone": member["phone"] if member else "",
            "guest_name": booking["guest_name"],
        }

    def _me(self, trip, actor):
        """A member's own state on a trip: going, waiting with a position, offered, or none."""
        booking = rules.find_booking(trip, actor["id"])
        if booking is None:
            return {"status": "none"}
        me = {"status": "going", "guest_name": booking["guest_name"]}
        if booking["state"] == "going":
            return me
        me["position"] = rules.position(trip, actor["id"])
        if booking["state"] == "offered":
            me["status"] = "offered"
            me["offer_expires_at"] = self._zoned(parse_time(trip["offer"]["expires_at"]))
        else:
            me["status"] = "waiting"
        return me

    def _name_of(self, member_id):
        member = self._member_by_id(member_id)
        return member["name"] if member else ""

    # ------------------------------------------------------------------ mail

    def _notify(self, trip, notices):
        for notice in notices:
            if notice.member_id is None:
                values = self._trip_values(trip, notice.extra)
                recipients = self._reply_to(trip)
                for email in recipients:
                    self._queue_mail(notice.kind, email, values, recipients)
            else:
                member = self._member_by_id(notice.member_id)
                if member is not None:
                    self._mail_member(member, notice.kind, trip, notice.extra)

    def _mail_member(self, member, kind, trip, extra):
        if not member["active"]:
            return
        values = self._trip_values(trip, extra)
        booking = rules.find_booking(trip, member["id"])
        values["guest_line"] = self._guest_line(kind, booking, extra)
        self._queue_mail(kind, member["email"], values, self._reply_to(trip))

    def _guest_line(self, kind, booking, extra):
        guest = booking["guest_name"] if booking else None
        if kind in ("going", "promoted"):
            if guest:
                return f"Your guest, {guest}, has a place too."
            if extra.get("guest_dropped"):
                return "There was no room for your guest, so this place is for you alone."
        if kind == "waiting" and guest:
            return f"Your guest, {guest}, is on the waiting list with you."
        return ""

    def _base_values(self):
        return {
            "club_name": self._config.club_name,
            "site_url": self._config.site_url,
            "club_contact": self._config.club_contact or "",
        }

    def _trip_values(self, trip, extra):
        values = self._base_values()
        values["trip_title"] = trip["title"]
        values["starts_local"] = self._local(rules.starts(trip))
        for key, value in extra.items():
            if key == "claim_until":
                values["claim_until"] = self._local(parse_time(value))
            elif key in ("places_free", "position", "change_summary"):
                values[key] = value
        return values

    def _local(self, moment):
        local = moment.astimezone(self._config.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def _reply_to(self, trip):
        emails = []
        for contact_id in trip["contacts"]:
            member = self._member_by_id(contact_id)
            if member is not None and member["active"]:
                emails.append(member["email"])
        return emails or self._club_contact_list()

    def _club_contact_list(self):
        return [self._config.club_contact] if self._config.club_contact else []

    def _queue_mail(self, kind, to, values, reply_to):
        subject, body = self._templates.render(kind, values)
        self._outbox.append({"to": to, "subject": subject, "body": body,
                             "kind": kind, "reply_to": reply_to})

    # ------------------------------------------------------------------ records and lookups

    def _log(self, actor, action, member=None, trip_id=None):
        self._state["log"].append({
            "at": self._zoned(self._now),
            "by": actor["email"],
            "action": action,
            "member": member["email"] if member else None,
            "trip_id": trip_id,
        })
        self._dirty = True

    def _next(self, name):
        counters = self._state["counters"]
        counters[name] += 1
        self._dirty = True
        return counters[name]

    def _new_member(self, email, name, phone, organiser):
        member = {"id": self._next("member"), "email": email, "name": name, "phone": phone,
                  "organiser": organiser, "active": True}
        self._state["members"].append(member)
        self._dirty = True
        return member

    def _member_by_id(self, member_id):
        for member in self._state["members"]:
            if member["id"] == member_id:
                return member
        return None

    def _member_by_email(self, email):
        for member in self._state["members"]:
            if member["email"] == email:
                return member
        return None

    def _member_or_404(self, member_id):
        member = self._member_by_id(member_id)
        if member is None:
            raise ApiError(404, MEMBER_NOT_FOUND)
        return member

    def _trip(self, trip_id):
        for trip in self._state["trips"]:
            if trip["id"] == trip_id:
                return trip
        raise ApiError(404, TRIP_NOT_FOUND)

    def _contact_ids(self, value):
        if not isinstance(value, list) or not all(_is_int(v) for v in value):
            raise ApiError(400, CONTACTS_BAD)
        ids = []
        for member_id in value:
            member = self._member_by_id(member_id)
            if member is None or not member["active"] or not member["organiser"]:
                raise ApiError(400, CONTACT_NOT_ORGANISER)
            if member_id not in ids:
                ids.append(member_id)
        return ids
