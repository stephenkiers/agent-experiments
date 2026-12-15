"""The club's operations: sign-in, members, trips, and the mail they cause.

Every operation runs under one lock, in this order:
1. advance the clock: expire old links and offers, send reminders and alerts that are due;
2. run the operation, which changes the data and collects *notices*;
3. save the data (before anything is replied to), then turn the notices into mail and send it.

A mail that fails to send does not undo the operation. It is kept in `mail_failures`.
"""

import copy
import hashlib
import json
import re
import secrets
import threading
from datetime import timedelta

from . import trips as rules
from .errors import ClubError
from .storage import new_state
from .timeutil import format_utc, parse_utc

LINK_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)
LINK_REQUESTS_PER_HOUR = 3
LINK_REPLY = "If that address belongs to a club member, a sign-in link is on its way."
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NOTICE = rules.notice


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return re.sub(r"\s+", "", address).lower()


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _kept_copy(message):
    """A failed mail is kept for the organisers, but a sign-in link works like a password, so it is removed."""
    if message["kind"] != "login":
        return message
    kept = dict(message)
    kept["body"] = re.sub(r"token=[A-Za-z0-9_-]+", "token=[removed]", message["body"])
    return kept


class Club:
    def __init__(self, state, store, config, clock, send, templates, auth_mode="link"):
        self._state = state
        self._store = store
        self._config = config
        self._clock = clock
        self._send = send
        self._templates = templates
        self._auth_mode = auth_mode
        self._lock = threading.RLock()

    # --- running operations -----------------------------------------------------------

    def tick(self):
        """Called by the background thread: do any timed work that has come due."""
        self._operate(lambda now, notices: None, write=False)

    def _operate(self, action, write):
        with self._lock:
            now = self._clock.now()
            notices = []
            before = self._snapshot()
            self._advance(now, notices)
            changed = write or self._snapshot() != before
            try:
                result = action(now, notices)
                # Timed work that the action has just made due (a member moved up after the
                # reminder time, say) is done now, not on the next tick.
                self._advance(now, notices)
                return result
            finally:
                self._finish(notices, changed)

    def _snapshot(self):
        return json.dumps(self._state, sort_keys=True)

    def _advance(self, now, notices):
        state = self._state
        config = self._config
        state["login_tokens"] = [t for t in state["login_tokens"] if parse_utc(t["expires"]) > now]
        state["sessions"] = [s for s in state["sessions"] if parse_utc(s["expires"]) > now]
        cutoff = now - timedelta(hours=1)
        for key in list(state["link_requests"]):
            recent = [t for t in state["link_requests"][key] if parse_utc(t) > cutoff]
            if recent:
                state["link_requests"][key] = recent
            else:
                del state["link_requests"][key]
        for trip in state["trips"]:
            rules.expire_offers(trip, now)
            rules.allocate(trip, now, config, notices)
            rules.due_reminders(trip, now, config, notices)
            rules.due_empty_place_alert(trip, now, config, notices)

    def _finish(self, notices, changed):
        messages = []
        for item in notices:
            messages.extend(self._compose(item))
        if changed or messages:
            self._store.save(self._state)
        failures = []
        for message in messages:
            try:
                self._send(message)
            except Exception as error:  # a broken mail service must not lose the action
                failures.append({
                    "at": format_utc(self._clock.now()),
                    "error": str(error) or type(error).__name__,
                    "message": _kept_copy(message),
                })
        if failures:
            self._state["mail_failures"].extend(failures)
            self._store.save(self._state)

    # --- lookups and checks -----------------------------------------------------------

    def _member(self, member_id):
        return next((m for m in self._state["members"] if m["id"] == member_id), None)

    def _member_by_address(self, address):
        key = email_key(address)
        return next((m for m in self._state["members"] if email_key(m["email"]) == key), None)

    def _trip(self, trip_id):
        return next((t for t in self._state["trips"] if t["id"] == trip_id), None)

    def _require_member(self, member_id):
        member = self._member(member_id)
        if member is None:
            raise ClubError(404, "That member could not be found.")
        return member

    def _require_trip(self, trip_id):
        trip = self._trip(trip_id)
        if trip is None:
            raise ClubError(404, "That trip could not be found.")
        return trip

    def _require_organiser(self, actor_id):
        actor = self._member(actor_id)
        if actor is None or not actor["active"]:
            raise ClubError(401, "Please sign in again, your sign-in has ended.")
        if not actor["organiser"]:
            raise ClubError(403, "Only organisers can do that.")
        return actor

    def _new_id(self):
        new = self._state["next_id"]
        self._state["next_id"] = new + 1
        return new

    def _log(self, now, actor_id, action, member_id=None, trip_id=None):
        member = self._member(member_id) if member_id is not None else None
        self._state["log"].append({
            "at": format_utc(now),
            "by": self._member(actor_id)["email"],
            "action": action,
            "member": member["email"] if member else None,
            "trip_id": trip_id,
        })

    def _target_member(self, actor_id, body):
        """Who a sign-up or drop-out is for: the caller, or (organisers only) `member_id`."""
        requested = body.get("member_id")
        if requested is None:
            return actor_id
        if not _is_int(requested):
            raise ClubError(400, "Please give the member as a number.")
        if requested == actor_id:
            return actor_id
        self._require_organiser(actor_id)
        return requested

    @staticmethod
    def _text(body, key, message, required=True, limit=200):
        value = body.get(key)
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ClubError(400, message)
        value = value.strip()
        if required and not value:
            raise ClubError(400, message)
        if len(value) > limit:
            raise ClubError(400, message)
        return value

    @staticmethod
    def _flag(body, key, message):
        value = body[key]
        if not isinstance(value, bool):
            raise ClubError(400, message)
        return value

    def _guest_name(self, body):
        guest = self._text(body, "guest_name", "Please give the guest's name as some text.", required=False)
        if not guest:
            return None
        if self._config.guest_limit < 1:
            raise ClubError(400, "Guests are not allowed on this club's trips.")
        return guest

    def _start_time(self, body, required):
        if "starts_at" not in body and not required:
            return None
        try:
            return parse_utc(body.get("starts_at"))
        except (TypeError, ValueError):
            raise ClubError(
                400, "Please give the start time as a UTC date and time, such as 2027-05-01T08:00:00Z."
            ) from None

    @staticmethod
    def _places(body, required):
        if "places" not in body and not required:
            return None
        value = body.get("places")
        if not _is_int(value) or value < 1:
            raise ClubError(400, "Please give the number of places as a whole number of at least one.")
        return value

    def _contact_ids(self, value):
        if not isinstance(value, list) or not all(_is_int(v) for v in value):
            raise ClubError(400, "Please give the contacts as a list of organiser numbers.")
        for member_id in value:
            member = self._member(member_id)
            if member is None or not member["active"] or not member["organiser"]:
                raise ClubError(400, "Contacts must be organisers of the club.")
        return list(dict.fromkeys(value))

    def _signup_reply(self, trip, member_id):
        booking = rules.find(trip, member_id)
        if booking is None:
            return {"status": "none", "waiting": False}
        if booking["status"] == "going":
            return {"status": "going", "waiting": False}
        return {"status": "waiting", "waiting": True, "position": rules.position(trip, booking)}

    def _members_by_id(self):
        return {m["id"]: m for m in self._state["members"]}

    def _public_member(self, member):
        return {
            "id": member["id"],
            "email": member["email"],
            "name": member["name"],
            "phone": member["phone"],
            "organiser": member["organiser"],
            "active": member["active"],
        }

    # --- sign-in ----------------------------------------------------------------------

    def request_login(self, address):
        if self._auth_mode == "header":
            raise ClubError(403, "Sign-in links are not used on this server.")
        if not isinstance(address, str) or not EMAIL_PATTERN.match(email_key(address)):
            raise ClubError(400, "Please give a valid email address.")
        key = email_key(address)

        def action(now, notices):
            # Every request counts, whether or not the address belongs to a member.
            recent = [t for t in self._state["link_requests"].get(key, []) if parse_utc(t) > now - timedelta(hours=1)]
            allowed = len(recent) < LINK_REQUESTS_PER_HOUR
            recent.append(format_utc(now))
            self._state["link_requests"][key] = recent
            member = self._member_by_address(address)
            if allowed and member is not None and member["active"]:
                token = secrets.token_urlsafe(32)
                self._state["login_tokens"].append({
                    "hash": _digest(token),
                    "member_id": member["id"],
                    "expires": format_utc(now + LINK_LIFETIME),
                })
                notices.append(NOTICE("login", member["id"], token=token))
            return {"message": LINK_REPLY}

        return self._operate(action, write=True)

    def login(self, token):
        if self._auth_mode == "header":
            raise ClubError(403, "Sign-in links are not used on this server.")
        if not isinstance(token, str) or not token:
            raise ClubError(400, "Please send the token from your sign-in link.")

        def action(now, notices):
            record = next((t for t in self._state["login_tokens"] if t["hash"] == _digest(token)), None)
            member = self._member(record["member_id"]) if record else None
            if member is None or not member["active"]:
                raise ClubError(401, "That sign-in link has expired or is not valid. Please ask for a new one.")
            session = secrets.token_urlsafe(32)
            self._state["sessions"].append({
                "hash": _digest(session),
                "member_id": member["id"],
                "expires": format_utc(now + SESSION_LIFETIME),
            })
            return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}

        return self._operate(action, write=True)

    def member_for_session(self, token):
        def action(now, notices):
            record = next((s for s in self._state["sessions"] if s["hash"] == _digest(token)), None)
            member = self._member(record["member_id"]) if record else None
            if member is None or not member["active"]:
                raise ClubError(401, "Please sign in again, your sign-in has ended.")
            return member["id"]

        return self._operate(action, write=False)

    def member_for_header(self, address):
        def action(now, notices):
            member = self._member_by_address(address) if address else None
            if member is None or not member["active"]:
                raise ClubError(401, "No active member has that email address.")
            return member["id"]

        return self._operate(action, write=False)

    # --- members ----------------------------------------------------------------------

    def list_members(self, actor_id):
        def action(now, notices):
            self._require_organiser(actor_id)
            members = sorted(self._state["members"], key=lambda m: m["name"].lower())
            return {"members": [self._public_member(m) for m in members]}

        return self._operate(action, write=False)

    def add_member(self, actor_id, body):
        def action(now, notices):
            self._require_organiser(actor_id)
            email = self._text(body, "email", "Please give a valid email address for the member.")
            if not EMAIL_PATTERN.match(email):
                raise ClubError(400, "Please give a valid email address for the member.")
            name = self._text(body, "name", "Please give the member's name.")
            phone = self._text(body, "phone", "Please give the phone number as some text.", required=False, limit=50)
            organiser = False
            if "organiser" in body:
                organiser = self._flag(body, "organiser", "Please say whether the member is an organiser, true or false.")
            if self._member_by_address(email) is not None:
                raise ClubError(409, "A member with that email address already exists.")
            member = {
                "id": self._new_id(),
                "email": email,
                "name": name,
                "phone": phone,
                "organiser": organiser,
                "active": True,
            }
            self._state["members"].append(member)
            self._log(now, actor_id, "member_added", member_id=member["id"])
            return {"id": member["id"]}

        return self._operate(action, write=True)

    def update_member(self, actor_id, member_id, body):
        def action(now, notices):
            self._require_organiser(actor_id)
            member = self._require_member(member_id)
            if "email" in body:
                email = self._text(body, "email", "Please give a valid email address for the member.")
                if not EMAIL_PATTERN.match(email):
                    raise ClubError(400, "Please give a valid email address for the member.")
                other = self._member_by_address(email)
                if other is not None and other["id"] != member_id:
                    raise ClubError(409, "A member with that email address already exists.")
            if "organiser" in body:
                organiser = self._flag(body, "organiser", "Please say whether the member is an organiser, true or false.")
                if member_id == actor_id and not organiser:
                    raise ClubError(400, "You cannot take away your own organiser access.")
            if "active" in body:
                active = self._flag(body, "active", "Please say whether the member is active, true or false.")
                if member_id == actor_id and not active:
                    raise ClubError(400, "You cannot switch off your own membership.")

            if "email" in body:
                member["email"] = email
            if "name" in body:
                member["name"] = self._text(body, "name", "Please give the member's name.")
            if "phone" in body:
                member["phone"] = self._text(body, "phone", "Please give the phone number as some text.",
                                             required=False, limit=50)
            if "organiser" in body:
                member["organiser"] = organiser
                if not organiser:
                    self._drop_as_contact(member_id)
            if "active" in body and member["active"] and not active:
                self._switch_off(member, now, notices, actor_id)
            elif "active" in body:
                member["active"] = active
            self._log(now, actor_id, "member_changed", member_id=member_id)
            return self._public_member(member)

        return self._operate(action, write=True)

    def remove_member(self, actor_id, member_id):
        def action(now, notices):
            self._require_organiser(actor_id)
            member = self._require_member(member_id)
            if member_id == actor_id:
                raise ClubError(400, "You cannot remove your own membership.")
            if member["active"]:
                self._switch_off(member, now, notices, actor_id)
            return {}

        return self._operate(action, write=True)

    def _drop_as_contact(self, member_id):
        for trip in self._state["trips"]:
            if member_id in trip["contacts"]:
                trip["contacts"] = [c for c in trip["contacts"] if c != member_id]

    def _switch_off(self, member, now, notices, actor_id):
        """A removed member is switched off, not deleted. Their places on trips that have not started are freed."""
        member["active"] = False
        for trip in self._state["trips"]:
            if rules.is_started(trip, now):
                continue
            if member["id"] in trip["contacts"]:
                trip["contacts"] = [c for c in trip["contacts"] if c != member["id"]]
            rules.drop(trip, member["id"], now, self._config, notices)
        self._log(now, actor_id, "member_removed", member_id=member["id"])

    # --- trips ------------------------------------------------------------------------

    def create_trip(self, actor_id, body):
        def action(now, notices):
            self._require_organiser(actor_id)
            title = self._text(body, "title", "Please give the trip a title.")
            starts = self._start_time(body, required=True)
            places = self._places(body, required=True)
            if starts <= now:
                raise ClubError(400, "The start time must be in the future.")
            trip = {
                "id": self._new_id(),
                "title": title,
                "starts_at": format_utc(starts),
                "places": places,
                "cancelled": False,
                "contacts": [actor_id],
                "race_open": False,
                "empty_alert_sent": False,
                "reminded": [],
                "last_offer_seq": 0,
                "next_seq": 1,
                "bookings": [],
            }
            self._state["trips"].append(trip)
            self._log(now, actor_id, "trip_created", trip_id=trip["id"])
            return {"id": trip["id"]}

        return self._operate(action, write=True)

    def update_trip(self, actor_id, trip_id, body):
        def action(now, notices):
            self._require_organiser(actor_id)
            trip = self._require_trip(trip_id)
            started = rules.is_started(trip, now)
            changes = {}
            if "title" in body:
                changes["title"] = self._text(body, "title", "Please give the trip a title.")
            if "starts_at" in body:
                starts = self._start_time(body, required=True)
                if format_utc(starts) != trip["starts_at"]:
                    if started:
                        raise ClubError(409, "This trip has already started, so its start time cannot change.")
                    if starts <= now:
                        raise ClubError(400, "The start time must be in the future.")
                    changes["starts_at"] = format_utc(starts)
            if "places" in body:
                places = self._places(body, required=True)
                if places != trip["places"]:
                    if started:
                        raise ClubError(409, "This trip has already started, so its places cannot change.")
                    changes["places"] = places
            if "contacts" in body:
                changes["contacts"] = self._contact_ids(body["contacts"])

            told = ("title" in changes or "starts_at" in changes) and not trip["cancelled"]
            trip.update(changes)
            if told:
                rules.tell_of_change(trip, notices)
            rules.allocate(trip, now, self._config, notices)
            self._log(now, actor_id, "trip_changed", trip_id=trip_id)
            return self._organiser_trip_view(trip, actor_id)

        return self._operate(action, write=True)

    def cancel_trip(self, actor_id, trip_id):
        def action(now, notices):
            self._require_organiser(actor_id)
            trip = self._require_trip(trip_id)
            if not trip["cancelled"]:
                rules.cancel(trip, notices)
                self._log(now, actor_id, "trip_cancelled", trip_id=trip_id)
            return self._organiser_trip_view(trip, actor_id)

        return self._operate(action, write=True)

    def list_trips(self, actor_id, include_past):
        def action(now, notices):
            trips = sorted(self._state["trips"], key=lambda t: (parse_utc(t["starts_at"]), t["id"]))
            if not include_past:
                trips = [t for t in trips if not rules.is_started(t, now)]
            return {"trips": [rules.summary(t) for t in trips]}

        return self._operate(action, write=False)

    def get_trip(self, actor_id, trip_id):
        def action(now, notices):
            trip = self._require_trip(trip_id)
            member = self._require_member(actor_id)
            if member["organiser"]:
                return self._organiser_trip_view(trip, actor_id)
            return rules.member_view(trip, actor_id, self._members_by_id())

        return self._operate(action, write=False)

    def _organiser_trip_view(self, trip, actor_id):
        view = rules.member_view(trip, actor_id, self._members_by_id())
        view.pop("going_count", None)
        view.update(rules.organiser_view(trip, self._members_by_id()))
        return view

    def sign_up(self, actor_id, trip_id, body):
        def action(now, notices):
            member_id = self._target_member(actor_id, body)
            member = self._require_member(member_id)
            guest = self._guest_name(body)
            trip = self._require_trip(trip_id)
            if not member["active"]:
                raise ClubError(409, "That member has been switched off, so they cannot sign up.")
            if trip["cancelled"]:
                raise ClubError(409, "This trip has been cancelled, so no one can sign up.")
            if rules.is_started(trip, now):
                raise ClubError(409, "This trip has already started, so you cannot sign up now.")

            booking = rules.find(trip, member_id)
            if booking is None:
                reason = "signed_up" if member_id == actor_id else "organiser"
                rules.add_booking(trip, member_id, guest, now, self._config, notices, reason)
                if member_id != actor_id:
                    self._log(now, actor_id, "signed_up", member_id=member_id, trip_id=trip_id)
            elif guest and guest != booking["guest_name"]:
                if booking["guest_name"]:
                    raise ClubError(409, "You already have a guest on this trip.")
                if booking["status"] != "going":
                    raise ClubError(409, "You are on the waiting list, so a guest can be added once you have a place.")
                if rules.free_places(trip) < 1:
                    raise ClubError(409, "The trip is full, so there is no room for a guest.")
                booking["guest_name"] = guest
                if member_id != actor_id:
                    self._log(now, actor_id, "signed_up", member_id=member_id, trip_id=trip_id)
            return self._signup_reply(trip, member_id)

        return self._operate(action, write=True)

    def drop_out(self, actor_id, trip_id, body):
        def action(now, notices):
            member_id = self._target_member(actor_id, body)
            self._require_member(member_id)
            trip = self._require_trip(trip_id)
            if rules.find(trip, member_id) is None:
                return {"status": "none", "waiting": False}
            if rules.is_started(trip, now):
                raise ClubError(409, "The trip has already started, so you cannot drop out now.")
            rules.drop(trip, member_id, now, self._config, notices)
            if member_id != actor_id:
                notices.append(NOTICE("dropped", member_id, trip_id))
                self._log(now, actor_id, "dropped_out", member_id=member_id, trip_id=trip_id)
            return {"status": "none", "waiting": False}

        return self._operate(action, write=True)

    def accept(self, actor_id, trip_id):
        def action(now, notices):
            trip = self._require_trip(trip_id)
            if trip["cancelled"]:
                raise ClubError(409, "This trip has been cancelled, so no place can be taken.")
            if rules.is_started(trip, now):
                raise ClubError(409, "The trip has already started, so no place can be taken now.")
            rules.accept(trip, actor_id, now, self._config, notices)
            return {"status": "going", "waiting": False}

        return self._operate(action, write=True)

    # --- organisers' records ----------------------------------------------------------

    def audit_log(self, actor_id):
        def action(now, notices):
            self._require_organiser(actor_id)
            return {"log": list(self._state["log"])}

        return self._operate(action, write=False)

    def mail_failures(self, actor_id):
        def action(now, notices):
            self._require_organiser(actor_id)
            return {"failures": list(self._state["mail_failures"])}

        return self._operate(action, write=False)

    def export(self, actor_id):
        def action(now, notices):
            self._require_organiser(actor_id)
            return copy.deepcopy(self._state)

        return self._operate(action, write=False)

    # --- mail -------------------------------------------------------------------------

    def _club_reply(self):
        return [self._config.club_contact] if self._config.club_contact else []

    def _reply_to(self, trip):
        emails = [m["email"] for m in self._state["members"] if m["active"] and m["id"] in trip["contacts"]]
        return emails or self._club_reply()

    def _compose(self, item):
        """Turn one notice into the mail messages it causes (one message per address)."""
        kind = item["kind"]
        config = self._config
        member = self._member(item["member_id"]) if item["member_id"] is not None else None
        trip = self._trip(item["trip_id"]) if item["trip_id"] is not None else None
        if trip is None and item["trip_id"] is not None:
            return []

        values = {"club_name": config.club_name}
        if member is not None:
            values["name"] = member["name"].split()[0] if member["name"].split() else "there"
        if trip is not None:
            when = self._when(parse_utc(trip["starts_at"]))
            values.update(title=trip["title"], when=when, date=when.split(" at ")[0],
                          time=when.split(" at ")[1])
        if kind == "login":
            values["link"] = f"{config.public_url}/login?token={item['token']}"
            recipients, reply_to = [member["email"]], self._club_reply()
        elif kind == "empty_place":
            recipients = [m["email"] for m in self._state["members"] if m["active"] and m["id"] in trip["contacts"]]
            recipients = recipients or self._club_reply()
            reply_to = self._reply_to(trip)
            values.update(taken=str(rules.places_taken(trip)), places=str(trip["places"]))
        else:
            if member is None:
                return []
            recipients, reply_to = [member["email"]], self._reply_to(trip)

        if kind == "going":
            values["intro"] = {
                "signed_up": f"You are signed up for {trip['title']}.",
                "moved_up": f"A place has come free and you are now going on {trip['title']}.",
                "accepted": f"You have taken the place on {trip['title']}.",
                "organiser": f"An organiser has put you down for {trip['title']}.",
            }[item.get("reason", "signed_up")]
            booking = rules.find(trip, member["id"])
            guest = booking["guest_name"] if booking else None
            values["guest_note"] = f" Your guest is {guest}." if guest else ""
        if kind == "waiting":
            values["position"] = str(item["position"])
        if kind == "offer":
            values["until"] = self._when(parse_utc(item["until"]))

        subject, body = self._templates.render(kind, values)
        return [
            {"to": address, "subject": subject, "body": body, "kind": kind, "reply_to": list(reply_to)}
            for address in recipients
        ]

    def _when(self, moment):
        local = moment.astimezone(self._config.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"
