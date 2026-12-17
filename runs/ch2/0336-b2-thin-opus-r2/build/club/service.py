"""The club's rules: members, logging in, trips, places and the waiting list.

Every public method runs inside one store transaction, so each call either
happens completely (state saved, emails written) or not at all.

Places and the waiting list
---------------------------
* A booking is a member plus at most one named guest. The pair is one unit:
  it is either going or waiting, never split.
* When a place frees up more than `late_window_hours` before the start, the
  waiting list is walked in order and each booking that fits is moved up and
  emailed. A booking that does not fit (a pair, with one place free) keeps its
  spot at the front while the place goes to the next booking that fits.
* Inside the late window nobody is moved up automatically. Everyone waiting
  whose booking would fit is emailed, and the first to call accept gets it.
  Free places in the late window are first come, first served: a new sign-up
  takes one straight away too, since an empty seat is the worst outcome.
* A trip may be over-full after an organiser reduces its places. Nobody is
  removed; it just takes no more people until enough drop out.
"""

import hashlib
import secrets
from contextlib import contextmanager
from datetime import datetime, time as dtime, timedelta

from .timeutil import format_local, format_time, parse_time

GOING = "going"
WAITING = "waiting"
MAX_TEXT = 2000


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def short_name(full_name):
    """'Mary O'Brien' -> 'Mary O.'; a single name is returned as it is."""
    parts = full_name.split()
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."


# ---------------------------------------------------------------- validation

def _require_object(body):
    if not isinstance(body, dict):
        raise ApiError(400, "The request body must be a JSON object.")
    return body


def _reject_unknown(body, allowed):
    unknown = sorted(set(body) - set(allowed))
    if unknown:
        raise ApiError(400, f"Unknown field(s): {', '.join(unknown)}. "
                            f"Allowed: {', '.join(sorted(allowed))}.")


def _text(body, name, required=False, allow_empty=False):
    value = body.get(name)
    if value is None:
        if required:
            raise ApiError(400, f"'{name}' is required.")
        return None
    if not isinstance(value, str):
        raise ApiError(400, f"'{name}' must be text.")
    value = value.strip()
    if not value and not allow_empty:
        raise ApiError(400, f"'{name}' must not be empty.")
    if len(value) > MAX_TEXT:
        raise ApiError(400, f"'{name}' is too long.")
    return value


def _email(body, required=True):
    value = _text(body, "email", required=required)
    if value is None:
        return None
    value = value.lower()
    local, _, domain = value.partition("@")
    if not local or "." not in domain or " " in value:
        raise ApiError(400, "'email' is not a valid email address.")
    return value


def _bool(body, name, default=False):
    value = body.get(name, default)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ApiError(400, f"'{name}' must be true or false.")
    return value


def _int(value, name, minimum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(400, f"'{name}' must be a whole number.")
    if minimum is not None and value < minimum:
        raise ApiError(400, f"'{name}' must be at least {minimum}.")
    return value


def _time(body, name):
    try:
        return parse_time(body.get(name))
    except (ValueError, TypeError):
        raise ApiError(400, f"'{name}' must be an ISO 8601 time, "
                            f"e.g. 2027-05-01T08:00:00Z.") from None


# ---------------------------------------------------------------- the service

class Club:
    def __init__(self, store, config, clock):
        self.store = store
        self.config = config
        self.clock = clock
        self.tz = config.tz
        self.now = None  # set at the start of each transaction

    @contextmanager
    def _tx(self, write=True):
        with self.store.transaction(write=write):
            self.now = self.clock.now()
            yield

    @property
    def _data(self):
        return self.store.data

    # ------------------------------------------------------------ mail

    def _send(self, to, kind, subject, body):
        if not to:
            return
        self.store.queue_mail({
            "to": to,
            "subject": subject,
            "body": body.rstrip() + f"\n\n-- {self.config.club_name}\n",
            "kind": kind,
            "sent_at": format_time(self.now),
        })

    def _mail_member(self, member, kind, subject, body):
        if member["active"]:
            self._send(member["email"], kind, subject,
                       f"Hello {member['name']},\n\n{body}")

    def _when(self, trip):
        return format_local(parse_time(trip["starts_at"]), self.tz)

    def _trip_line(self, trip):
        return f"\"{trip['title']}\" on {self._when(trip)}"

    # ------------------------------------------------------------ start-up

    def bootstrap_organiser(self, email):
        """Make sure ORGANISER_EMAIL exists as an organiser on first start."""
        email = (email or "").strip().lower()
        if not email:
            return
        with self._tx():
            if self._member_by_email(email) is None:
                self._create_member(email, email.split("@")[0], "", True)

    # ------------------------------------------------------------ members

    def _member(self, member_id):
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise ApiError(400, "'member_id' must be a whole number.")
        member = self._data["members"].get(str(member_id))
        if member is None:
            raise ApiError(404, f"There is no member {member_id}.")
        return member

    def _member_by_email(self, email):
        for member in self._data["members"].values():
            if member["email"] == email:
                return member
        return None

    def _create_member(self, email, name, phone, organiser):
        member_id = self.store.next_id("member")
        member = {
            "id": member_id, "email": email, "name": name, "phone": phone,
            "organiser": organiser, "active": True,
            "created_at": format_time(self.now), "removed_at": None,
        }
        self._data["members"][str(member_id)] = member
        return member

    def _active_organisers(self):
        return [m for m in self._data["members"].values()
                if m["active"] and m["organiser"]]

    @staticmethod
    def _require_organiser(actor):
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can do that.")

    @staticmethod
    def member_view(member):
        return {key: member[key] for key in
                ("id", "email", "name", "phone", "organiser", "active")}

    def _parse_new_member(self, body):
        _reject_unknown(body, {"email", "name", "phone", "organiser"})
        return (_email(body), _text(body, "name", required=True),
                _text(body, "phone", allow_empty=True) or "",
                _bool(body, "organiser"))

    def _add_or_restore(self, email, name, phone, organiser):
        """Add a member, or switch a removed member back on (same id, so
        their trip history stays theirs). Returns (member, error)."""
        existing = self._member_by_email(email)
        if existing is None:
            return self._create_member(email, name, phone, organiser), None
        if existing["active"]:
            return None, "Someone with that email is already a member."
        existing.update(name=name, phone=phone, organiser=organiser,
                        active=True, removed_at=None)
        return existing, None

    def add_member(self, actor, body):
        with self._tx():
            self._require_organiser(actor)
            email, name, phone, organiser = self._parse_new_member(_require_object(body))
            member, error = self._add_or_restore(email, name, phone, organiser)
            if error:
                raise ApiError(409, error)
            return {"id": member["id"]}

    def import_members(self, actor, body):
        """Add many members at once. Bad or duplicate rows are reported and
        skipped; the good ones are added."""
        with self._tx():
            self._require_organiser(actor)
            rows = _require_object(body).get("members")
            if not isinstance(rows, list):
                raise ApiError(400, "'members' must be a list.")
            created, skipped = [], []
            for index, row in enumerate(rows):
                try:
                    email, name, phone, organiser = self._parse_new_member(
                        _require_object(row))
                except ApiError as error:
                    skipped.append({"row": index, "reason": error.message})
                    continue
                existing = self._member_by_email(email)
                if existing is not None:
                    reason = ("already a member" if existing["active"] else
                              "removed member; add them back with POST /members")
                    skipped.append({"row": index, "email": email, "reason": reason})
                    continue
                member = self._create_member(email, name, phone, organiser)
                created.append({"row": index, "email": email, "id": member["id"]})
            return {"created": created, "skipped": skipped}

    def list_members(self, actor, include_removed=False):
        with self._tx(write=False):
            self._require_organiser(actor)
            members = sorted(self._data["members"].values(),
                             key=lambda m: m["name"].lower())
            return {"members": [self.member_view(m) for m in members
                                if include_removed or m["active"]]}

    def get_member(self, actor, member_id):
        with self._tx(write=False):
            if member_id != actor["id"]:
                self._require_organiser(actor)
            return self.member_view(self._member(member_id))

    def update_member(self, actor, member_id, body):
        """Members may change their own name and phone; organisers may change
        anyone's details, including email and organiser status."""
        with self._tx():
            body = _require_object(body)
            if actor["organiser"]:
                _reject_unknown(body, {"email", "name", "phone", "organiser"})
            elif member_id == actor["id"]:
                _reject_unknown(body, {"name", "phone"})
            else:
                raise ApiError(403, "Only organisers can do that.")
            member = self._member(member_id)
            if not member["active"]:
                raise ApiError(409, "That member has been removed from the club.")
            if "email" in body:
                email = _email(body)
                other = self._member_by_email(email)
                if other is not None and other is not member:
                    raise ApiError(409, "Someone else already has that email.")
                member["email"] = email
            if "name" in body:
                member["name"] = _text(body, "name", required=True)
            if "phone" in body:
                member["phone"] = _text(body, "phone", allow_empty=True) or ""
            if "organiser" in body:
                organiser = _bool(body, "organiser")
                if member["organiser"] and not organiser:
                    self._keep_an_organiser(member)
                    self._drop_from_contacts(member["id"])
                member["organiser"] = organiser
            return self.member_view(member)

    def _keep_an_organiser(self, leaving):
        if [m["id"] for m in self._active_organisers()] == [leaving["id"]]:
            raise ApiError(409, "The club must keep at least one organiser.")

    def _drop_from_contacts(self, member_id):
        for trip in self._data["trips"].values():
            if member_id in trip["contacts"]:
                trip["contacts"].remove(member_id)

    def remove_member(self, actor, member_id):
        """Switch a member off: they are logged out, cannot log in, and lose
        their places on trips that have not started (which pass to people
        waiting). Past trips keep them for the club's history."""
        with self._tx():
            self._require_organiser(actor)
            member = self._member(member_id)
            if not member["active"]:
                raise ApiError(409, "That member has already been removed.")
            if member["organiser"]:
                self._keep_an_organiser(member)
            member["active"] = False
            member["removed_at"] = format_time(self.now)
            for table in ("sessions", "login_tokens"):
                self._data[table] = {k: v for k, v in self._data[table].items()
                                     if v["member_id"] != member_id}
            self._drop_from_contacts(member_id)
            for trip in self._trips_in_order():
                if self._is_open(trip):
                    booking = self._booking(trip, member_id)
                    if booking is not None:
                        trip["bookings"].remove(booking)
                        if booking["status"] == GOING:
                            self._place_freed(trip, member, booking)
            self._do_due_work()
            return {"ok": True}

    # ------------------------------------------------------------ logging in

    def _purge_expired(self):
        now = format_time(self.now)
        for table in ("sessions", "login_tokens"):
            self._data[table] = {k: v for k, v in self._data[table].items()
                                 if v["expires_at"] > now}

    def request_login(self, body):
        with self._tx():
            email = _email(_require_object(body))
            self._purge_expired()
            member = self._member_by_email(email)
            # Same reply whether or not the address is known, so the endpoint
            # cannot be used to find out who is in the club.
            if member is not None and member["active"]:
                token = secrets.token_urlsafe(32)
                expires = self.now + timedelta(days=self.config.login_link_days)
                self._data["login_tokens"][_hash(token)] = {
                    "member_id": member["id"], "expires_at": format_time(expires)}
                link = f"{self.config.login_url}?token={token}"
                self._send(email, "login", f"Your login link for {self.config.club_name}",
                           f"Hello {member['name']},\n\n"
                           f"Use this link to log in:\n\n{link}\n\n"
                           f"It works until {format_local(expires, self.tz)} and you "
                           f"can use it more than once. If you did not ask for it, "
                           f"you can ignore this email.")
            return {"ok": True, "message": "If that address belongs to a member, "
                                          "a login link is on its way."}

    def login(self, body):
        with self._tx():
            token = _text(_require_object(body), "token", required=True)
            record = self._data["login_tokens"].get(_hash(token))
            if record is None or record["expires_at"] <= format_time(self.now):
                raise ApiError(401, "That login link is not valid or has expired. "
                                    "Please ask for a new one.")
            member = self._data["members"].get(str(record["member_id"]))
            if member is None or not member["active"]:
                raise ApiError(401, "That login link is not valid.")
            session = secrets.token_urlsafe(32)
            expires = self.now + timedelta(days=self.config.session_days)
            self._data["sessions"][_hash(session)] = {
                "member_id": member["id"], "expires_at": format_time(expires)}
            return {"session": session, "member_id": member["id"],
                    "organiser": member["organiser"],
                    "expires_at": format_time(expires)}

    def authenticate(self, session):
        """Return the logged-in member for a session token, or raise 401."""
        with self._tx(write=False):
            record = self._data["sessions"].get(_hash(session or ""))
            if record is None or record["expires_at"] <= format_time(self.now):
                raise ApiError(401, "Please log in.")
            member = self._data["members"].get(str(record["member_id"]))
            if member is None or not member["active"]:
                raise ApiError(401, "Please log in.")
            return dict(member)

    def logout(self, session):
        with self._tx():
            self._data["sessions"].pop(_hash(session or ""), None)
            return {"ok": True}

    # ------------------------------------------------------------ trip helpers

    def _trip(self, trip_id):
        trip = self._data["trips"].get(str(trip_id))
        if trip is None:
            raise ApiError(404, f"There is no trip {trip_id}.")
        return trip

    def _trips_in_order(self):
        return sorted(self._data["trips"].values(),
                      key=lambda t: (t["starts_at"], t["id"]))

    def _starts(self, trip):
        return parse_time(trip["starts_at"])

    def _has_started(self, trip):
        return self.now >= self._starts(trip)

    def _is_open(self, trip):
        return not trip["cancelled"] and not self._has_started(trip)

    def _require_open(self, trip):
        if trip["cancelled"]:
            raise ApiError(409, "That trip has been cancelled.")
        if self._has_started(trip):
            raise ApiError(409, "That trip has already started.")

    def _in_late_window(self, trip):
        start = self._starts(trip)
        return start - timedelta(hours=self.config.late_window_hours) <= self.now < start

    def _reminder_time(self, trip):
        local_start = self._starts(trip).astimezone(self.tz)
        day = local_start.date() - timedelta(days=self.config.reminder_days)
        local = datetime.combine(day, dtime(hour=self.config.reminder_hour),
                                 tzinfo=self.tz)
        return local.astimezone(self._starts(trip).tzinfo)

    def _alert_time(self, trip):
        return self._starts(trip) - timedelta(hours=self.config.empty_place_alert_hours)

    @staticmethod
    def _size(booking):
        return 2 if booking["guest_name"] else 1

    @staticmethod
    def _booking(trip, member_id):
        for booking in trip["bookings"]:
            if booking["member_id"] == member_id:
                return booking
        return None

    @staticmethod
    def _with_status(trip, status):
        return sorted((b for b in trip["bookings"] if b["status"] == status),
                      key=lambda b: b["id"])

    def _places_taken(self, trip):
        return sum(self._size(b) for b in self._with_status(trip, GOING))

    def _free(self, trip):
        return trip["places"] - self._places_taken(trip)

    def _position(self, trip, booking):
        return self._with_status(trip, WAITING).index(booking) + 1

    def _status_reply(self, trip, booking):
        reply = {"status": booking["status"], "guest_name": booking["guest_name"]}
        if booking["status"] == WAITING:
            reply["position"] = self._position(trip, booking)
        return reply

    def _contact_addresses(self, trip):
        addresses = [self._data["members"][str(i)]["email"] for i in trip["contacts"]
                     if self._data["members"][str(i)]["active"]]
        if not addresses and self.config.club_contact:
            addresses = [self.config.club_contact]
        return addresses

    def _mail_contacts(self, trip, kind, subject, body):
        for address in self._contact_addresses(trip):
            self._send(address, kind, subject, body)

    def _target_member(self, actor, body):
        """The member a booking call is for: the caller, or (for organisers
        acting for someone who phoned in) the member in `member_id`."""
        member_id = body.get("member_id")
        if member_id is None or member_id == actor["id"]:
            return self._data["members"][str(actor["id"])], False
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can act for another member.")
        member = self._member(member_id)
        if not member["active"]:
            raise ApiError(409, "That member has been removed from the club.")
        return member, True

    @staticmethod
    def _by_whom(for_other):
        return "An organiser has" if for_other else "You have"

    # ------------------------------------------------------------ moving people up

    def _fill_places(self, trip):
        """Hand free places to people waiting, by the rules in the module
        docstring. Call after anything that may free a place."""
        if not self._is_open(trip):
            return
        free = self._free(trip)
        if free <= 0:
            return
        waiting = self._with_status(trip, WAITING)
        if self._in_late_window(trip):
            for booking in waiting:
                if self._size(booking) <= free:
                    member = self._data["members"][str(booking["member_id"])]
                    self._mail_member(
                        member, "place_free", f"A place is free: {trip['title']}",
                        f"A place has come free on {self._trip_line(trip)}.\n\n"
                        f"Because the trip is close, places are no longer given out "
                        f"automatically: everyone waiting has been told, and the "
                        f"first to accept gets it. Accept in the club app if you "
                        f"would like to come.")
            return
        for booking in waiting:
            if self._size(booking) <= free:
                booking["status"] = GOING
                free -= self._size(booking)
                member = self._data["members"][str(booking["member_id"])]
                guest = (f" Your guest {booking['guest_name']} has a place too."
                         if booking["guest_name"] else "")
                self._mail_member(
                    member, "moved_up", f"You have a place: {trip['title']}",
                    f"Good news: a place came free and you have moved up from the "
                    f"waiting list. You are now going on {self._trip_line(trip)}."
                    f"{guest}\n\nIf you can no longer come, please drop out so "
                    f"someone else can have the place.")
            if free <= 0:
                break

    def _place_freed(self, trip, member, booking, guest_only=False):
        """A going booking (or its guest) has left. Warn the trip's contacts
        if this happens inside the late window, then refill."""
        if self._in_late_window(trip) and self._is_open(trip):
            who = (f"{member['name']}'s guest {booking['guest_name']}" if guest_only
                   else member["name"])
            self._mail_contacts(
                trip, "late_dropout", f"Late drop-out: {trip['title']}",
                f"{who} has dropped out of {self._trip_line(trip)}.\n\n"
                f"Places taken: {self._places_taken(trip)} of {trip['places']}. "
                f"People waiting have been emailed and the first to accept "
                f"gets the place.")
        self._fill_places(trip)

    # ------------------------------------------------------------ timed work

    def _reminders_due(self, trip):
        if not self._is_open(trip) or self.now < self._reminder_time(trip):
            return []
        return [b for b in self._with_status(trip, GOING) if not b["reminded"]]

    def _empty_alert_due(self, trip):
        return (self._is_open(trip) and not trip["empty_alert_sent"]
                and self.now >= self._alert_time(trip) and self._free(trip) > 0)

    def _do_due_work(self):
        for trip in self._trips_in_order():
            for booking in self._reminders_due(trip):
                booking["reminded"] = True
                member = self._data["members"][str(booking["member_id"])]
                details = []
                if trip.get("meeting_point"):
                    details.append(f"Meeting point: {trip['meeting_point']}")
                if booking["guest_name"]:
                    details.append(f"Your guest: {booking['guest_name']}")
                extra = ("\n\n" + "\n".join(details)) if details else ""
                self._mail_member(
                    member, "reminder", f"Reminder: {trip['title']}",
                    f"This is a reminder that you are going on "
                    f"{self._trip_line(trip)}.{extra}\n\n"
                    f"If you can no longer come, please drop out as soon as you "
                    f"can so someone waiting can have your place.")
            if self._empty_alert_due(trip):
                trip["empty_alert_sent"] = True
                free = self._free(trip)
                waiting = len(self._with_status(trip, WAITING))
                self._mail_contacts(
                    trip, "empty_place", f"Empty place: {trip['title']}",
                    f"{self._trip_line(trip)} still has {free} empty "
                    f"place{'s' if free != 1 else ''} "
                    f"({self._places_taken(trip)} of {trip['places']} taken, "
                    f"{waiting} waiting).")

    def run_due_work(self):
        """Called by the scheduler: send any reminders and alerts now due."""
        with self._tx(write=False):
            due = any(self._reminders_due(t) or self._empty_alert_due(t)
                      for t in self._data["trips"].values())
        if due:
            with self._tx():
                self._do_due_work()

    # ------------------------------------------------------------ trips

    def _trip_view(self, trip, viewer):
        members = self._data["members"]
        going = self._with_status(trip, GOING)
        waiting = self._with_status(trip, WAITING)
        view = {
            "id": trip["id"], "title": trip["title"],
            "starts_at": trip["starts_at"], "places": trip["places"],
            "places_taken": self._places_taken(trip),
            "waiting_count": len(waiting),
            "cancelled": trip["cancelled"],
            "started": self._has_started(trip),
            "description": trip["description"],
            "meeting_point": trip["meeting_point"],
        }
        mine = self._booking(trip, viewer["id"])
        view["me"] = self._status_reply(trip, mine) if mine else {"status": None}

        def full(booking):
            member = members[str(booking["member_id"])]
            return {"member_id": member["id"], "name": member["name"],
                    "phone": member["phone"], "guest_name": booking["guest_name"]}

        if viewer["organiser"]:
            view["going"] = [full(b) for b in going]
            view["waiting"] = [full(b) for b in waiting]
            view["contacts"] = [
                {"member_id": i, "name": members[str(i)]["name"],
                 "email": members[str(i)]["email"]} for i in trip["contacts"]]
        elif mine is not None and mine["status"] == GOING:
            # Members with a place see who else is going, by first name and
            # initial only. Phone numbers never leave organiser views.
            names = []
            for booking in going:
                member_short = short_name(members[str(booking["member_id"])]["name"])
                names.append({"name": member_short})
                if booking["guest_name"]:
                    names.append({"name": short_name(booking["guest_name"]),
                                  "guest_of": member_short})
            view["going"] = names
        return view

    def _parse_contacts(self, value):
        if not isinstance(value, list):
            raise ApiError(400, "'contacts' must be a list of member ids.")
        contacts = []
        for member_id in value:
            member = self._member(member_id)
            if not (member["active"] and member["organiser"]):
                raise ApiError(400, f"Member {member_id} is not an organiser.")
            if member_id not in contacts:
                contacts.append(member_id)
        return contacts

    def _parse_future_start(self, body):
        starts_at = _time(body, "starts_at")
        if starts_at <= self.now:
            raise ApiError(400, "'starts_at' must be in the future.")
        return format_time(starts_at)

    TRIP_FIELDS = {"title", "starts_at", "places", "description",
                   "meeting_point", "contacts"}

    def create_trip(self, actor, body):
        with self._tx():
            self._require_organiser(actor)
            body = _require_object(body)
            _reject_unknown(body, self.TRIP_FIELDS)
            trip_id = self.store.next_id("trip")
            trip = {
                "id": trip_id,
                "title": _text(body, "title", required=True),
                "starts_at": self._parse_future_start(body),
                "places": _int(body.get("places"), "places", minimum=1),
                "description": _text(body, "description", allow_empty=True) or "",
                "meeting_point": _text(body, "meeting_point", allow_empty=True) or "",
                "contacts": (self._parse_contacts(body["contacts"])
                             if "contacts" in body else [actor["id"]]),
                "cancelled": False, "cancelled_at": None,
                "created_by": actor["id"], "created_at": format_time(self.now),
                "empty_alert_sent": False,
                "bookings": [],
            }
            self._data["trips"][str(trip_id)] = trip
            self._do_due_work()
            return {"id": trip_id}

    def update_trip(self, actor, trip_id, body):
        with self._tx():
            self._require_organiser(actor)
            body = _require_object(body)
            _reject_unknown(body, self.TRIP_FIELDS)
            trip = self._trip(trip_id)
            self._require_open(trip)
            before = dict(trip)
            if "title" in body:
                trip["title"] = _text(body, "title", required=True)
            if "starts_at" in body:
                trip["starts_at"] = self._parse_future_start(body)
            if "places" in body:
                trip["places"] = _int(body["places"], "places", minimum=1)
            for name in ("description", "meeting_point"):
                if name in body:
                    trip[name] = _text(body, name, allow_empty=True) or ""
            if "contacts" in body:
                trip["contacts"] = self._parse_contacts(body["contacts"])

            moved = trip["starts_at"] != before["starts_at"]
            if moved:
                # A new time deserves a new reminder, unless the new reminder
                # time has already passed for someone who was reminded (they
                # get the change email below instead, not two emails at once).
                if self._reminder_time(trip) > self.now:
                    for booking in trip["bookings"]:
                        booking["reminded"] = False
                if self._alert_time(trip) > self.now:
                    trip["empty_alert_sent"] = False
            self._announce_changes(trip, before)
            if moved or trip["places"] > before["places"]:
                self._fill_places(trip)
            self._do_due_work()
            return self._trip_view(trip, actor)

    def _announce_changes(self, trip, before):
        """Tell everyone booked when the time or meeting point changes.
        Title, description and place changes are not worth an email."""
        changes = []
        if trip["starts_at"] != before["starts_at"]:
            changes.append(f"New time: {self._when(trip)} "
                           f"(was {format_local(parse_time(before['starts_at']), self.tz)})")
        if trip["meeting_point"] != before["meeting_point"]:
            changes.append(f"New meeting point: {trip['meeting_point'] or 'to be confirmed'}")
        if not changes:
            return
        if trip["title"] != before["title"]:
            changes.insert(0, f"New name: {trip['title']} (was {before['title']})")
        for booking in trip["bookings"]:
            member = self._data["members"][str(booking["member_id"])]
            standing = ("You have a place." if booking["status"] == GOING else
                        f"You are number {self._position(trip, booking)} on the "
                        f"waiting list.")
            self._mail_member(
                member, "trip_changed", f"Trip changed: {trip['title']}",
                f"An organiser has changed \"{before['title']}\".\n\n"
                + "\n".join(changes) + f"\n\n{standing} If you can no longer "
                f"come, please drop out so someone else can have the place.")

    def cancel_trip(self, actor, trip_id):
        with self._tx():
            self._require_organiser(actor)
            trip = self._trip(trip_id)
            self._require_open(trip)
            trip["cancelled"] = True
            trip["cancelled_at"] = format_time(self.now)
            for booking in trip["bookings"]:
                member = self._data["members"][str(booking["member_id"])]
                self._mail_member(
                    member, "trip_cancelled", f"Cancelled: {trip['title']}",
                    f"Sorry, {self._trip_line(trip)} has been cancelled. "
                    f"You do not need to do anything.")
            return {"ok": True}

    def list_trips(self, actor, include_past=False):
        with self._tx(write=False):
            return {"trips": [self._trip_view(t, actor) for t in self._trips_in_order()
                              if include_past or not self._has_started(t)]}

    def get_trip(self, actor, trip_id):
        with self._tx(write=False):
            return self._trip_view(self._trip(trip_id), actor)

    # ------------------------------------------------------------ bookings

    def signup(self, actor, trip_id, body):
        """Sign up (or, with `guest_name`, add/rename a guest). Repeating a
        sign-up is harmless and just reports where the member stands."""
        with self._tx():
            body = _require_object(body)
            _reject_unknown(body, {"member_id", "guest_name"})
            trip = self._trip(trip_id)
            member, for_other = self._target_member(actor, body)
            guest_name = _text(body, "guest_name")
            self._require_open(trip)
            booking = self._booking(trip, member["id"])

            if booking is not None:
                if guest_name is None or guest_name == booking["guest_name"]:
                    return self._status_reply(trip, booking)
                self._set_guest(trip, booking, member, guest_name, for_other)
            else:
                booking = {
                    "id": self.store.next_id("booking"),
                    "member_id": member["id"], "guest_name": guest_name,
                    "status": WAITING, "reminded": False,
                    "booked_at": format_time(self.now),
                }
                trip["bookings"].append(booking)
                if self._size(booking) <= self._free(trip):
                    booking["status"] = GOING
                self._confirm_booking(trip, booking, member, for_other)
            self._do_due_work()
            return self._status_reply(trip, booking)

    def _set_guest(self, trip, booking, member, guest_name, for_other):
        if booking["guest_name"] is None and booking["status"] == GOING \
                and self._free(trip) < 1:
            raise ApiError(409, "Sorry, the trip is full so there is no place for "
                                "a guest. Your own place is unchanged.")
        old = booking["guest_name"]
        booking["guest_name"] = guest_name
        change = (f"Your guest is now {guest_name} (instead of {old})." if old else
                  f"Your guest {guest_name} "
                  + ("has a place too." if booking["status"] == GOING else
                     "will wait with you on the waiting list; you will get places "
                     "together."))
        self._mail_member(member, "booking", f"Guest updated: {trip['title']}",
                          f"{self._by_whom(for_other)} updated your booking for "
                          f"{self._trip_line(trip)}.\n\n{change}")

    def _confirm_booking(self, trip, booking, member, for_other):
        guest = f" with your guest {booking['guest_name']}" if booking["guest_name"] else ""
        if booking["status"] == GOING:
            subject = f"You're going: {trip['title']}"
            text = f"{self._by_whom(for_other)} booked you{guest} a place on " \
                   f"{self._trip_line(trip)}."
        else:
            subject = f"Waiting list: {trip['title']}"
            text = (f"{trip['title']} is full, so {self._by_whom(for_other).lower()} "
                    f"put you{guest} on the waiting list for {self._trip_line(trip)}. "
                    f"You are number {self._position(trip, booking)}. We will email "
                    f"you if a place comes up.")
        self._mail_member(member, "booking", subject, text)

    def dropout(self, actor, trip_id, body):
        """Drop out of a trip, or with `guest_only` just remove the guest."""
        with self._tx():
            body = _require_object(body)
            _reject_unknown(body, {"member_id", "guest_only"})
            trip = self._trip(trip_id)
            member, for_other = self._target_member(actor, body)
            guest_only = _bool(body, "guest_only")
            self._require_open(trip)
            booking = self._booking(trip, member["id"])
            if booking is None:
                raise ApiError(409, "Not signed up for that trip.")
            was_going = booking["status"] == GOING
            if guest_only:
                if not booking["guest_name"]:
                    raise ApiError(409, "There is no guest on that booking.")
                guest = booking["guest_name"]
                self._mail_member(member, "booking", f"Guest removed: {trip['title']}",
                                  f"{self._by_whom(for_other)} removed your guest "
                                  f"{guest} from {self._trip_line(trip)}. Your own "
                                  f"booking is unchanged.")
                freed = dict(booking)
                booking["guest_name"] = None
            else:
                trip["bookings"].remove(booking)
                freed = booking
                who = "An organiser has taken you" if for_other else "You have taken yourself"
                guest = " and your guest" if booking["guest_name"] else ""
                self._mail_member(member, "booking", f"Dropped out: {trip['title']}",
                                  f"{who}{guest} off {self._trip_line(trip)}. If you "
                                  f"sign up again you will join the back of the queue.")
            if was_going:
                self._place_freed(trip, member, freed, guest_only=guest_only)
            elif guest_only and not self._in_late_window(trip):
                # A smaller waiting booking may now fit a free place.
                self._fill_places(trip)
            self._do_due_work()
            return {"ok": True}

    def accept(self, actor, trip_id, body):
        """Take a free place offered to the waiting list (late window)."""
        with self._tx():
            body = _require_object(body)
            _reject_unknown(body, {"member_id"})
            trip = self._trip(trip_id)
            member, for_other = self._target_member(actor, body)
            self._require_open(trip)
            booking = self._booking(trip, member["id"])
            if booking is None:
                raise ApiError(409, "Not on the waiting list for that trip.")
            if booking["status"] == GOING:
                return self._status_reply(trip, booking)
            if self._size(booking) > self._free(trip):
                raise ApiError(409, "Sorry, there is no free place for you "
                                    "right now. You are still on the waiting list.")
            booking["status"] = GOING
            self._confirm_booking(trip, booking, member, for_other)
            self._do_due_work()
            return self._status_reply(trip, booking)
