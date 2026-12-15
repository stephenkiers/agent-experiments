"""The club's rules: members, trips, places, waiting lists, logins and the history.

Every change goes through this class, under one lock, and is saved before the caller
gets its reply. The web layer only parses requests and calls in here.

Words used in this code:
  member  a person in the club. A switched-off member has active=False.
  trip    an outing with a number of places.
  entry   one member's booking on a trip: state "going" or "waiting", and an optional
          guest. `order` puts the waiting list in first-come order.
  late    within late_window_hours of the start. A freed place is not handed out then.
          Everyone waiting is offered it instead, and the first to accept gets it.
  offer   the `offered` flag on a waiting entry: it has been emailed about a free place.
"""

import hashlib
import secrets
import threading
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from .emails import clean_email, email_key, is_email
from .errors import ApiError, StartupError
from .timeutil import UTC, format_time, parse_time

GOING = "going"
WAITING = "waiting"


# --- small helpers -----------------------------------------------------------

def _token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _bearer_token(authorization):
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return authorization[len("Bearer "):].strip() or None


def _first_name_and_initial(name):
    """'Mary Oakes' -> 'Mary O.', the way members see each other."""
    parts = name.split()
    if len(parts) < 2:
        return name
    return f"{parts[0]} {parts[-1][0]}."


def _check_fields(body, allowed):
    for field in body:
        if field not in allowed:
            raise ApiError(400, "invalid_request", f"'{field}' is not a field this call accepts.")


def _require_fields(body, required):
    for field in required:
        if field not in body:
            raise ApiError(400, "invalid_request", f"'{field}' is required.")


def _text_value(value, field, longest):
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "invalid_request", f"'{field}' must be some text.")
    text = value.strip()
    if len(text) > longest:
        raise ApiError(400, "invalid_request", f"'{field}' must be at most {longest} characters.")
    return text


def _optional_text(value, field, longest):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ApiError(400, "invalid_request", f"'{field}' must be text.")
    text = value.strip()
    if len(text) > longest:
        raise ApiError(400, "invalid_request", f"'{field}' must be at most {longest} characters.")
    return text


def _email_value(value):
    if not is_email(value):
        raise ApiError(400, "bad_email", "Please enter a valid email address.")
    return clean_email(value)


def _bool_value(value, field):
    if not isinstance(value, bool):
        raise ApiError(400, "invalid_request", f"'{field}' must be true or false.")
    return value


def _places_value(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ApiError(400, "invalid_request", "'places' must be a whole number of at least 1.")
    return value


def _time_value(value):
    try:
        if not isinstance(value, str):
            raise ValueError("not text")
        return parse_time(value)
    except ValueError:
        raise ApiError(400, "bad_time", "'starts_at' must be a time in ISO 8601 UTC, such as 2027-05-01T08:00:00Z.")


def _member_view(member):
    return {
        "id": member["id"],
        "name": member["name"],
        "email": member["email"],
        "phone": member["phone"],
        "organiser": member["organiser"],
        "active": member["active"],
    }


class Club:
    """The club's state, and every rule that changes it."""

    def __init__(self, store, config, clock, mailer, mailtext):
        self.store = store
        self.config = config
        self.clock = clock
        self.mailer = mailer
        self.mailtext = mailtext
        self.zone = ZoneInfo(config.timezone)
        self.lock = threading.RLock()

    @property
    def _data(self):
        return self.store.data

    def _save(self):
        self.store.save()

    # --- startup -------------------------------------------------------------

    def bootstrap(self, organiser_email):
        """On the very first start, create the first organiser. Later starts do nothing."""
        with self.lock:
            if self._data["members"]:
                return
            if not organiser_email:
                raise StartupError(
                    "ORGANISER_EMAIL must be set on the first start, to the email address "
                    "of the club's first organiser."
                )
            if not is_email(organiser_email):
                raise StartupError(f"ORGANISER_EMAIL is not a valid email address: {organiser_email!r}.")
            now = self.clock.now()
            member = {
                "id": self.store.next_id("member"),
                "name": "Organiser",  # placeholder: the organiser can correct it with PATCH /members/{id}
                "email": clean_email(organiser_email),
                "phone": "",
                "organiser": True,
                "active": True,
                "created_at": format_time(now),
            }
            self._data["members"][str(member["id"])] = member
            self._log(now, "member_added", None, member, None)
            self._save()

    # --- lookups ---------------------------------------------------------------

    def _member(self, member_id):
        return self._data["members"].get(str(member_id))

    def _member_or_404(self, member_id):
        member = self._member(member_id)
        if member is None:
            raise ApiError(404, "member_not_found", "There is no member with that number.")
        return member

    def _member_by_email(self, key):
        for member in self._data["members"].values():
            if email_key(member["email"]) == key:
                return member
        return None

    def _members_in_order(self):
        return sorted(self._data["members"].values(), key=lambda m: m["id"])

    def _is_organiser(self, member):
        return bool(member["active"] and member["organiser"])

    def _require_organiser(self, actor):
        if not self._is_organiser(actor):
            raise ApiError(403, "organisers_only", "Only organisers can do that.")

    def _organiser_count(self):
        return sum(1 for member in self._data["members"].values() if self._is_organiser(member))

    def _trip_or_404(self, trip_id):
        trip = self._data["trips"].get(str(trip_id))
        if trip is None:
            raise ApiError(404, "trip_not_found", "There is no trip with that number.")
        return trip

    def _trip_starts(self, trip):
        return parse_time(trip["starts_at"])

    def _is_started(self, trip, now):
        return now >= self._trip_starts(trip)

    def _is_late(self, trip, now):
        return now >= self._trip_starts(trip) - timedelta(hours=self.config.late_window_hours)

    def _is_open(self, trip, now):
        """Not cancelled and not yet started: places can still change hands."""
        return not trip["cancelled"] and not self._is_started(trip, now)

    def _local_text(self, when):
        local = when.astimezone(self.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def _trip_time_text(self, trip):
        return self._local_text(self._trip_starts(trip))

    def _reminder_at(self, trip):
        """When the reminder is due: reminder_days before the trip's date, at reminder_hour club time."""
        local_start = self._trip_starts(trip).astimezone(self.zone)
        day = local_start.date() - timedelta(days=self.config.reminder_days)
        return datetime.combine(day, time(self.config.reminder_hour), tzinfo=self.zone).astimezone(UTC)

    # --- entries and places ------------------------------------------------------

    @staticmethod
    def _entry(trip, member_id):
        for entry in trip["entries"]:
            if entry["member_id"] == member_id:
                return entry
        return None

    @staticmethod
    def _in_state(trip, state):
        return sorted((e for e in trip["entries"] if e["state"] == state), key=lambda e: e["order"])

    @staticmethod
    def _seats(entry):
        return 2 if entry["guest_name"] else 1

    def _seats_taken(self, trip):
        return sum(self._seats(e) for e in self._in_state(trip, GOING))

    def _free(self, trip):
        return trip["places"] - self._seats_taken(trip)

    def _position(self, trip, entry):
        """1-based place in the waiting list."""
        for number, waiting in enumerate(self._in_state(trip, WAITING), start=1):
            if waiting is entry:
                return number
        raise AssertionError("entry is not on the waiting list")

    def _stand(self, trip, member_id):
        """Where a member stands, in the form replies use."""
        entry = self._entry(trip, member_id)
        if entry is None:
            return {"status": "none"}
        if entry["state"] == GOING:
            return {"status": "going"}
        return {"status": "waiting", "position": self._position(trip, entry)}

    def _me(self, trip, member_id):
        """Where a member stands, as shown on a trip: an offered place is shown as offered."""
        entry = self._entry(trip, member_id)
        if entry is None:
            return {"status": "none"}
        if entry["state"] == GOING:
            return {"status": "going"}
        if entry["offered"]:
            return {"status": "offered"}
        return {"status": "waiting", "position": self._position(trip, entry)}

    # --- views ---------------------------------------------------------------------

    def _trip_summary(self, trip, viewer):
        entry = self._entry(trip, viewer["id"])
        return {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "places": trip["places"],
            "places_taken": self._seats_taken(trip),
            "cancelled": trip["cancelled"],
            "contacts": list(trip["contacts"]),
            "me": self._me(trip, viewer["id"]),
            "my_guest_name": entry["guest_name"] if entry else None,
        }

    def _person(self, entry):
        """A member's full details, for organisers."""
        member = self._member(entry["member_id"])
        return {
            "member_id": member["id"],
            "name": member["name"],
            "phone": member["phone"],
            "guest_name": entry["guest_name"],
        }

    def _label(self, entry):
        """How other members see a booking: 'Mary O.', or 'Mary O. + guest'."""
        member = self._member(entry["member_id"])
        label = _first_name_and_initial(member["name"])
        return f"{label} + guest" if entry["guest_name"] else label

    def _trip_detail(self, trip, viewer):
        body = self._trip_summary(trip, viewer)
        if self._is_organiser(viewer):
            body["going"] = [self._person(e) for e in self._in_state(trip, GOING)]
            body["waiting"] = [
                {**self._person(e), "offered": e["offered"]} for e in self._in_state(trip, WAITING)
            ]
        else:
            entry = self._entry(trip, viewer["id"])
            if entry is not None and entry["state"] == GOING:
                body["going"] = [{"name": self._label(e)} for e in self._in_state(trip, GOING)]
        return body

    # --- mail --------------------------------------------------------------------

    def _club_contact_list(self):
        if self.config.club_contact:
            return [self.config.club_contact]
        for member in self._members_in_order():
            if self._is_organiser(member):
                return [member["email"]]
        return []

    def _contact_addresses(self, trip):
        """Replies go to the trip's organisers; with none left, to the club contact."""
        addresses = []
        for member_id in trip["contacts"]:
            member = self._member(member_id)
            if member is not None and self._is_organiser(member):
                addresses.append(member["email"])
        return addresses or self._club_contact_list()

    def _send(self, to, kind, values, reply_to, now):
        subject, body = self.mailtext.render(kind, values)
        self.mailer.deliver(
            {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": list(reply_to)},
            now,
        )

    def _email_member(self, member, kind, now, trip=None, **extra):
        values = {"name": member["name"]}
        reply_to = self._club_contact_list()
        if trip is not None:
            values["trip_title"] = trip["title"]
            values["trip_time"] = self._trip_time_text(trip)
            reply_to = self._contact_addresses(trip)
        values.update(extra)
        self._send(member["email"], kind, values, reply_to, now)

    # --- history -----------------------------------------------------------------

    def _log(self, now, action, actor, member, trip):
        self._data["log"].append({
            "at": format_time(now),
            "by": actor["email"] if actor else None,
            "action": action,
            "member": member["email"] if member else None,
            "trip_id": trip["id"] if trip else None,
        })

    # --- logging in ----------------------------------------------------------------

    def request_login(self, body):
        _check_fields(body, ("email",))
        key = email_key(_email_value(body.get("email")))
        now = self.clock.now()
        with self.lock:
            requests = self._data["login_requests"]
            recent = [t for t in requests.get(key, []) if parse_time(t) > now - timedelta(hours=1)]
            # Over the limit, or not a member: the same reply, and no email.
            if len(recent) < self.config.login_links_per_hour:
                recent.append(format_time(now))
                member = self._member_by_email(key)
                if member is not None and member["active"]:
                    self._send_login_link(member, now)
            requests[key] = recent
            self._save()
        return {}

    def _send_login_link(self, member, now):
        token = secrets.token_urlsafe(32)
        expires = now + timedelta(days=self.config.login_link_days)
        self._data["login_tokens"][_token_hash(token)] = {
            "member_id": member["id"],
            "expires_at": format_time(expires),
        }
        link = f"{self.config.site_url}/login?token={token}"
        self._send(member["email"], "login", {"name": member["name"], "link": link},
                   self._club_contact_list(), now)

    def login(self, body):
        _check_fields(body, ("token",))
        token = body.get("token")
        now = self.clock.now()
        with self.lock:
            record = None
            if isinstance(token, str) and token:
                record = self._data["login_tokens"].get(_token_hash(token))
            if record is None:
                raise ApiError(401, "bad_token", "That login link isn't valid. Ask for a new one.")
            if now >= parse_time(record["expires_at"]):
                raise ApiError(401, "link_expired", "That login link has expired. Ask for a new one.")
            member = self._member(record["member_id"])
            if member is None or not member["active"]:
                raise ApiError(401, "bad_token", "That login link isn't valid. Ask for a new one.")
            session = secrets.token_urlsafe(32)
            self._data["sessions"][_token_hash(session)] = {
                "member_id": member["id"],
                "expires_at": format_time(now + timedelta(days=self.config.session_days)),
            }
            self._save()
        return {"session": session, "member_id": member["id"], "organiser": self._is_organiser(member)}

    def authenticate(self, authorization):
        """The member a request's Authorization header belongs to. Refuses if there is no live login."""
        token = _bearer_token(authorization)
        now = self.clock.now()
        with self.lock:
            record = self._data["sessions"].get(_token_hash(token)) if token else None
            if record is None or now >= parse_time(record["expires_at"]):
                raise ApiError(401, "not_logged_in", "Please log in again.")
            member = self._member(record["member_id"])
            if member is None or not member["active"]:
                raise ApiError(401, "not_logged_in", "Please log in again.")
            return member

    def logout(self, authorization):
        token = _bearer_token(authorization)
        with self.lock:
            self._data["sessions"].pop(_token_hash(token), None)
            self._save()
        return {}

    def logout_all(self, actor):
        with self.lock:
            sessions = self._data["sessions"]
            for key in [k for k, v in sessions.items() if v["member_id"] == actor["id"]]:
                del sessions[key]
            self._save()
        return {}

    def _end_logins(self, member_id):
        for table in ("sessions", "login_tokens"):
            store = self._data[table]
            for key in [k for k, v in store.items() if v["member_id"] == member_id]:
                del store[key]

    # --- members -------------------------------------------------------------------

    def list_members(self, actor):
        self._require_organiser(actor)
        with self.lock:
            return {"members": [_member_view(m) for m in self._members_in_order()]}

    def create_member(self, actor, body):
        self._require_organiser(actor)
        _check_fields(body, ("email", "name", "phone", "organiser"))
        _require_fields(body, ("email", "name"))
        email = _email_value(body["email"])
        name = _text_value(body["name"], "name", 200)
        phone = _optional_text(body.get("phone"), "phone", 50)
        organiser = _bool_value(body.get("organiser", False), "organiser")
        now = self.clock.now()
        with self.lock:
            existing = self._member_by_email(email_key(email))
            if existing is not None and existing["active"]:
                raise ApiError(409, "email_taken", "Another member already uses that email address.")
            if existing is None:
                member = {"id": self.store.next_id("member"), "created_at": format_time(now), "active": True}
                self._data["members"][str(member["id"])] = member
            else:
                # A switched-off member comes back with their old record and history.
                member = existing
                member["active"] = True
            member.update(name=name, email=email, phone=phone, organiser=organiser)
            self._log(now, "member_added", actor, member, None)
            self._email_member(member, "welcome", now)
            self._save()
        return {"id": member["id"]}

    def update_member(self, actor, member_id, body):
        self._require_organiser(actor)
        _check_fields(body, ("name", "email", "phone", "organiser"))
        now = self.clock.now()
        with self.lock:
            member = self._member_or_404(member_id)
            changes = {}
            if "name" in body:
                changes["name"] = _text_value(body["name"], "name", 200)
            if "email" in body:
                email = _email_value(body["email"])
                other = self._member_by_email(email_key(email))
                if other is not None and other["id"] != member["id"]:
                    raise ApiError(409, "email_taken", "Another member already uses that email address.")
                changes["email"] = email
            if "phone" in body:
                changes["phone"] = _optional_text(body["phone"], "phone", 50)
            if "organiser" in body:
                organiser = _bool_value(body["organiser"], "organiser")
                if not organiser and self._is_organiser(member) and self._organiser_count() == 1:
                    raise ApiError(409, "last_organiser", "The club must always keep at least one organiser.")
                changes["organiser"] = organiser
            if not changes:
                return {}
            member.update(changes)
            if not member["organiser"]:
                self._drop_as_contact(member["id"], now)
            self._log(now, "member_changed", actor, member, None)
            self._save()
        return {}

    def delete_member(self, actor, member_id):
        """Switch a member off. Their places on trips that have not started are freed."""
        self._require_organiser(actor)
        now = self.clock.now()
        with self.lock:
            member = self._member_or_404(member_id)
            if not member["active"]:
                return {}
            if self._is_organiser(member) and self._organiser_count() == 1:
                raise ApiError(409, "last_organiser", "The club must always keep at least one organiser.")
            member["active"] = False
            member["organiser"] = False
            self._end_logins(member["id"])
            self._drop_as_contact(member["id"], now)
            freed = []
            for trip in self._data["trips"].values():
                if self._is_started(trip, now):
                    continue  # past trips keep their record of who went
                kept = [e for e in trip["entries"] if e["member_id"] != member["id"]]
                if len(kept) != len(trip["entries"]):
                    trip["entries"] = kept
                    freed.append(trip)
            self._log(now, "member_removed", actor, member, None)
            for trip in freed:
                self._rebalance(trip, now)
            self._send_due_reminders(now)
            self._save()
        return {}

    def _drop_as_contact(self, member_id, now):
        for trip in self._data["trips"].values():
            if not self._is_started(trip, now) and member_id in trip["contacts"]:
                trip["contacts"] = [c for c in trip["contacts"] if c != member_id]

    # --- trips ---------------------------------------------------------------------

    def _refuse_if_closed(self, trip, now):
        if self._is_started(trip, now):
            raise ApiError(409, "trip_started", "This trip has already started.")
        if trip["cancelled"]:
            raise ApiError(409, "trip_cancelled", "This trip has been cancelled.")

    def list_trips(self, actor, past=False):
        now = self.clock.now()
        with self.lock:
            trips = sorted(self._data["trips"].values(), key=lambda t: (self._trip_starts(t), t["id"]))
            shown = [t for t in trips if past or not self._is_started(t, now)]
            return {"trips": [self._trip_summary(t, actor) for t in shown]}

    def get_trip(self, actor, trip_id):
        with self.lock:
            return self._trip_detail(self._trip_or_404(trip_id), actor)

    def create_trip(self, actor, body):
        self._require_organiser(actor)
        _check_fields(body, ("title", "starts_at", "places"))
        _require_fields(body, ("title", "starts_at", "places"))
        title = _text_value(body["title"], "title", 200)
        starts = _time_value(body["starts_at"])
        places = _places_value(body["places"])
        now = self.clock.now()
        with self.lock:
            if starts <= now:
                raise ApiError(400, "time_in_past", "That time has already passed. Choose a later start.")
            trip = {
                "id": self.store.next_id("trip"),
                "title": title,
                "starts_at": format_time(starts),
                "places": places,
                "contacts": [actor["id"]],
                "cancelled": False,
                "created_at": format_time(now),
                "entries": [],
            }
            self._data["trips"][str(trip["id"])] = trip
            self._log(now, "trip_created", actor, None, trip)
            self._save()
        return {"id": trip["id"]}

    def _contacts_value(self, value):
        if not isinstance(value, list) or any(isinstance(i, bool) or not isinstance(i, int) for i in value):
            raise ApiError(400, "invalid_request", "'contacts' must be a list of organisers' member numbers.")
        ids = []
        for member_id in value:
            member = self._member(member_id)
            if member is None or not self._is_organiser(member):
                raise ApiError(400, "not_organiser", f"Member {member_id} is not an active organiser.")
            if member_id not in ids:
                ids.append(member_id)
        return ids

    def update_trip(self, actor, trip_id, body):
        self._require_organiser(actor)
        _check_fields(body, ("title", "starts_at", "places", "contacts"))
        now = self.clock.now()
        with self.lock:
            trip = self._trip_or_404(trip_id)
            self._refuse_if_closed(trip, now)
            changes = {}
            if "title" in body:
                changes["title"] = _text_value(body["title"], "title", 200)
            if "starts_at" in body:
                starts = _time_value(body["starts_at"])
                if starts <= now:
                    raise ApiError(400, "time_in_past", "That time has already passed. Choose a later start.")
                changes["starts_at"] = format_time(starts)
            if "places" in body:
                changes["places"] = _places_value(body["places"])
            if "contacts" in body:
                changes["contacts"] = self._contacts_value(body["contacts"])
            if not changes:
                return {}
            old_time = self._trip_time_text(trip)
            moved = "starts_at" in changes and changes["starts_at"] != trip["starts_at"]
            trip.update(changes)
            self._log(now, "trip_changed", actor, None, trip)
            if moved:
                # Everyone keeps their place, and is told the new time.
                for entry in trip["entries"]:
                    self._email_member(self._member(entry["member_id"]), "time_changed", now, trip,
                                       old_time=old_time)
            self._rebalance(trip, now)
            self._send_due_reminders(now)
            self._save()
        return {}

    def cancel_trip(self, actor, trip_id):
        self._require_organiser(actor)
        now = self.clock.now()
        with self.lock:
            trip = self._trip_or_404(trip_id)
            if trip["cancelled"]:
                return {}
            if self._is_started(trip, now):
                raise ApiError(409, "trip_started", "This trip has already started, so it can't be cancelled.")
            trip["cancelled"] = True
            self._log(now, "trip_cancelled", actor, None, trip)
            for entry in trip["entries"]:
                self._email_member(self._member(entry["member_id"]), "cancelled", now, trip)
            self._save()
        return {}

    # --- signing up, dropping out, accepting --------------------------------------

    def _target(self, actor, body):
        """Who a call is about: the caller, unless an organiser names another member."""
        raw = body.get("member_id")
        if raw is None:
            return actor
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise ApiError(400, "invalid_request", "'member_id' must be a member number.")
        if raw == actor["id"]:
            return actor
        if not self._is_organiser(actor):
            raise ApiError(403, "organisers_only", "You can only do that for yourself.")
        member = self._member_or_404(raw)
        if not member["active"]:
            raise ApiError(409, "member_inactive", "That member has been switched off.")
        return member

    def _guest_value(self, value):
        if value is None:
            return None
        name = _text_value(value, "guest_name", 200)
        if self.config.guest_limit == 0:
            raise ApiError(400, "guests_not_allowed", "This club doesn't allow guests.")
        return name

    def signup(self, actor, trip_id, body):
        _check_fields(body, ("member_id", "guest_name"))
        guest = self._guest_value(body.get("guest_name"))
        now = self.clock.now()
        with self.lock:
            trip = self._trip_or_404(trip_id)
            self._refuse_if_closed(trip, now)
            target = self._target(actor, body)
            entry = self._entry(trip, target["id"])
            if entry is None:
                self._join(trip, target, guest, actor, now)
            elif guest is not None and guest != entry["guest_name"]:
                self._set_guest(trip, entry, target, guest, actor, now)
            self._rebalance(trip, now)
            self._send_due_reminders(now)
            self._save()
            return self._stand(trip, target["id"])

    def _join(self, trip, member, guest, actor, now):
        """A new booking. It takes a place only if it fits and nobody waiting could take it first."""
        seats = 2 if guest else 1
        free = self._free(trip)
        someone_fits = any(self._seats(w) <= free for w in self._in_state(trip, WAITING))
        goes_now = free >= seats and not someone_fits
        entry = {
            "member_id": member["id"],
            "state": GOING if goes_now else WAITING,
            "guest_name": guest,
            "order": self.store.next_id("order"),
            "offered": False,
        }
        trip["entries"].append(entry)
        self._log(now, "signed_up", actor, member, trip)
        if goes_now:
            self._email_member(member, "signed_up", now, trip, guest_name=guest or "none")
        else:
            self._email_member(member, "waiting", now, trip, position=self._position(trip, entry),
                               guest_name=guest or "none")

    def _set_guest(self, trip, entry, member, guest, actor, now):
        """Add a guest, or rename one. A guest never waits alone, so adding one needs room now."""
        if entry["guest_name"] is None:
            free = self._free(trip)
            if entry["state"] == GOING:
                someone_fits = any(self._seats(w) <= free for w in self._in_state(trip, WAITING))
                if free < 1 or someone_fits:
                    raise ApiError(409, "no_place_free", "There is no free place for a guest on this trip.")
            elif free < 1:
                raise ApiError(409, "no_place_free",
                               "This trip is full, so a guest can't be added. Your booking is unchanged.")
            self._log(now, "guest_added", actor, member, trip)
        else:
            self._log(now, "guest_changed", actor, member, trip)
        entry["guest_name"] = guest
        self._email_member(member, "guest_changed", now, trip, guest_name=guest)

    def dropout(self, actor, trip_id, body):
        _check_fields(body, ("member_id",))
        now = self.clock.now()
        with self.lock:
            trip = self._trip_or_404(trip_id)
            self._refuse_if_closed(trip, now)
            member = self._target(actor, body)
            entry = self._entry(trip, member["id"])
            if entry is not None:
                trip["entries"] = [e for e in trip["entries"] if e is not entry]
                self._log(now, "dropped_out", actor, member, trip)
                self._email_member(member, "dropped_out", now, trip)
                if entry["state"] == GOING and self._is_late(trip, now):
                    self._alert_contacts(trip, member, entry, now)
                self._rebalance(trip, now)
                self._send_due_reminders(now)
                self._save()
            return {"status": "none"}

    def _alert_contacts(self, trip, member, entry, now):
        """Late in the day, the organisers are told who has gone and who is waiting, to phone."""
        dropped = member["name"]
        if entry["guest_name"]:
            dropped += f" and guest {entry['guest_name']}"
        lines = []
        for number, waiting in enumerate(self._in_state(trip, WAITING), start=1):
            line = f"{number}. {self._member(waiting['member_id'])['name']}"
            if waiting["guest_name"]:
                line += f" + guest {waiting['guest_name']}"
            lines.append(line)
        values = {
            "dropped_name": dropped,
            "trip_title": trip["title"],
            "trip_time": self._trip_time_text(trip),
            "waiting_list": "\n".join(lines) or "Nobody is waiting.",
        }
        reply_to = self._contact_addresses(trip)
        for address in reply_to:
            self._send(address, "late_dropout", values, reply_to, now)

    def accept(self, actor, trip_id):
        now = self.clock.now()
        with self.lock:
            trip = self._trip_or_404(trip_id)
            self._refuse_if_closed(trip, now)
            entry = self._entry(trip, actor["id"])
            if entry is None:
                raise ApiError(409, "not_waiting", "You aren't on the waiting list for this trip.")
            if entry["state"] == GOING:
                return {"status": "going"}
            if self._free(trip) < self._seats(entry):
                raise ApiError(409, "no_place_free",
                               "Sorry, that place has already gone. You are still on the waiting list.")
            self._promote(trip, entry, now, "accepted", actor)
            self._rebalance(trip, now)
            self._send_due_reminders(now)
            self._save()
            return {"status": "going"}

    def remove_guest(self, actor, trip_id, body):
        _check_fields(body, ("member_id",))
        now = self.clock.now()
        with self.lock:
            trip = self._trip_or_404(trip_id)
            self._refuse_if_closed(trip, now)
            member = self._target(actor, body)
            entry = self._entry(trip, member["id"])
            if entry is None or entry["guest_name"] is None:
                return self._stand(trip, member["id"])
            entry["guest_name"] = None
            self._log(now, "guest_removed", actor, member, trip)
            self._email_member(member, "guest_changed", now, trip, guest_name="none")
            self._rebalance(trip, now)
            self._send_due_reminders(now)
            self._save()
            return self._stand(trip, member["id"])

    # --- moving people on and offering places ---------------------------------------

    def _promote(self, trip, entry, now, action, actor):
        entry["state"] = GOING
        entry["offered"] = False
        member = self._member(entry["member_id"])
        self._log(now, action, actor, member, trip)
        self._email_member(member, "promoted", now, trip, guest_name=entry["guest_name"] or "none")

    def _fill(self, trip, now):
        """Outside the late window: hand free places to the waiting list, first come first served.

        Someone who needs two places is passed over for a later person who needs one, and
        keeps their place in the queue.
        """
        for entry in self._in_state(trip, WAITING):
            if self._free(trip) >= self._seats(entry):
                self._promote(trip, entry, now, "promoted", None)

    def _sync_offers(self, trip, now):
        """Late in the day: while a place is free, everyone waiting is offered it. Returns True if anything changed."""
        wanted = self._is_open(trip, now) and self._is_late(trip, now) and self._free(trip) >= 1
        changed = False
        for entry in self._in_state(trip, WAITING):
            if entry["offered"] == wanted:
                continue
            entry["offered"] = wanted
            changed = True
            if wanted:
                self._email_member(self._member(entry["member_id"]), "offer", now, trip)
        return changed

    def _rebalance(self, trip, now):
        if self._is_open(trip, now) and not self._is_late(trip, now):
            self._fill(trip, now)
        self._sync_offers(trip, now)

    def _send_due_reminders(self, now):
        """Each member with a place gets one reminder per trip time. Returns True if any was sent."""
        sent = False
        reminders = self._data["reminders_sent"]
        for trip in self._data["trips"].values():
            if not self._is_open(trip, now) or now < self._reminder_at(trip):
                continue
            for entry in trip["entries"]:
                if entry["state"] != GOING:
                    continue
                key = f"{trip['id']}|{trip['starts_at']}|{entry['member_id']}"
                if key in reminders:
                    continue
                reminders[key] = format_time(now)
                member = self._member(entry["member_id"])
                if member is not None and member["active"]:
                    self._email_member(member, "reminder", now, trip, guest_name=entry["guest_name"] or "none")
                    sent = True
        return sent

    # --- the organisers' view ---------------------------------------------------------

    def read_log(self, actor):
        self._require_organiser(actor)
        with self.lock:
            return {"log": [dict(entry) for entry in self._data["log"]]}

    def mail_failures(self, actor):
        self._require_organiser(actor)
        with self.lock:
            return {"failures": self.mailer.failures()}

    # --- background work ------------------------------------------------------------

    def tick(self):
        """Called about once a second by the background worker: timed work and mail retries."""
        with self.lock:
            now = self.clock.now()
            changed = False
            for trip in self._data["trips"].values():
                if self._sync_offers(trip, now):
                    changed = True
            if self._send_due_reminders(now):
                changed = True
            if self.mailer.retry_due(now):
                changed = True
            if self._prune(now):
                changed = True
            if changed:
                self._save()

    def _prune(self, now):
        """Forget expired logins and old link requests. Returns True if anything was forgotten."""
        changed = False
        for table in ("sessions", "login_tokens"):
            store = self._data[table]
            for key in [k for k, v in store.items() if parse_time(v["expires_at"]) <= now]:
                del store[key]
                changed = True
        requests = self._data["login_requests"]
        cutoff = now - timedelta(hours=1)
        for key in list(requests):
            kept = [t for t in requests[key] if parse_time(t) > cutoff]
            if len(kept) != len(requests[key]):
                changed = True
                if kept:
                    requests[key] = kept
                else:
                    del requests[key]
        return changed
