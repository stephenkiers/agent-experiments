"""The club's rules: members, logging in, trips, places and waiting lists.

How places work
---------------
* A booking is a member, plus at most one guest (`guest_limit`). A guest takes a place
  and never waits alone: member and guest have a place together or wait together.
* Signing up gets a place if one is free and nobody waiting could use it; otherwise the
  member joins the end of the waiting list. Nobody is ever put over the limit.
* When places free up (a drop-out, a guest removed, more places, a member switched off):
    - more than `late_window_hours` before the start, they go straight to the people
      waiting, first come first served. Someone whose booking needs two places is passed
      over for the next person who fits, but keeps their spot.
    - inside the late window, nobody is moved up automatically. Everyone waiting who fits
      is emailed an offer, and the first to POST /trips/{id}/accept gets the place.
      Offers stay open until taken or the trip starts.
* Lowering places below the number going leaves the trip over-full; nobody is removed.
* Once a trip has started nothing about it can change. Cancelled trips can't be reopened.

Reminders go to those with a place at `reminder_hour` club time, `reminder_days` before
the start; someone who gets a place after that time gets theirs straight away. Each person
gets one reminder per start time (trip["reminded"]), so a moved trip sends fresh ones.

Concurrency and safety: every change runs inside `_change()`, which holds the store lock,
saves the state before returning, and throws the change away if the call is refused.
"""

import hashlib
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from . import transfer
from .clock import format_local, format_time, parse_time
from .emails import is_email, normalise_email
from .errors import ApiError, invalid, not_allowed, not_found
from .settings import ConfigError

LOGIN_URL = "https://club.example/login?token="
FORMER_MEMBER = "Former member"
DROPOUT_INSTRUCTIONS = ("If you can no longer come, please drop out on the club's trip page "
                        "(or reply to this email) as soon as you can, so your place can go "
                        "to someone on the waiting list.")


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def party_size(booking):
    return 2 if booking.get("guest_name") else 1


def short_name(name):
    """'Mary Jane Oliver' -> 'Mary O.'; a single name is shown as it is."""
    parts = name.split()
    if len(parts) <= 1:
        return name.strip()
    return f"{parts[0]} {parts[-1][0].upper()}."


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


class Club:
    def __init__(self, store, config, clock, mailer, auth_mode="link"):
        self.store = store
        self.config = config
        self.clock = clock
        self.mailer = mailer
        self.auth_mode = auth_mode
        from zoneinfo import ZoneInfo
        self.tz = ZoneInfo(config["timezone"])
        self._login_requests = {}  # address -> times links were asked for in the last hour

    # ------------------------------------------------------------------ plumbing

    @contextmanager
    def _change(self):
        """Hold the lock, yield 'now', save on success, undo everything on failure."""
        with self.store.lock:
            try:
                yield self.clock.now()
            except BaseException:
                self.store.rollback()
                raise
            self.store.save()

    @contextmanager
    def _read(self):
        with self.store.lock:
            yield self.clock.now()

    def start(self, organiser_email, import_data=None):
        """Load saved state, or set up a brand-new club on the very first start."""
        with self.store.lock:
            if self.store.exists():
                self.store.load()
                return
            now = self.clock.now()
            if import_data is not None:
                transfer.import_club(self.store, import_data, now)
            if organiser_email:
                email = normalise_email(organiser_email)
                member = self._member_by_email(email)
                if member is None:
                    self._new_member(now, email, email.split("@")[0], "", True)
                else:
                    member.update(active=True, organiser=True)
            if not self._active_organisers():
                raise ConfigError("ORGANISER_EMAIL must be set on the first start, so the club "
                                  "has an organiser")
            self.store.save()

    # ------------------------------------------------------------------ lookups

    def _member_by_email(self, email):
        for member in self.store.members.values():
            if member["email"] == email:
                return member
        return None

    def _active_organisers(self):
        return [m for m in self.store.members.values() if m["active"] and m["organiser"]]

    def _actor(self, actor_id):
        member = self.store.members.get(actor_id)
        if member is None or not member["active"]:
            raise ApiError(401, "not_logged_in", "Please log in.")
        return member

    def _organiser(self, actor_id):
        actor = self._actor(actor_id)
        if not actor["organiser"]:
            raise not_allowed()
        return actor

    def _member(self, member_id):
        member = self.store.members.get(member_id) if _is_int(member_id) else None
        if member is None:
            raise not_found("There is no member with that id.")
        return member

    def _trip(self, trip_id):
        trip = self.store.trips.get(trip_id)
        if trip is None:
            raise not_found("There is no trip with that id.")
        return trip

    def _display_name(self, member):
        return FORMER_MEMBER if member["erased"] else member["name"]

    def club_contact(self):
        if self.config["club_contact"]:
            return self.config["club_contact"]
        organisers = sorted(self._active_organisers(), key=lambda m: m["id"])
        return organisers[0]["email"] if organisers else None

    # ------------------------------------------------------------------ trip state

    def _starts(self, trip):
        return parse_time(trip["starts_at"])

    def _started(self, trip, now):
        return now >= self._starts(trip)

    def _is_open(self, trip, now):
        return not trip["cancelled"] and not self._started(trip, now)

    def _in_late_window(self, trip, now):
        starts = self._starts(trip)
        return starts - timedelta(hours=self.config["late_window_hours"]) <= now < starts

    def _taken(self, trip):
        return sum(party_size(b) for b in trip["going"])

    def _free(self, trip):
        return trip["places"] - self._taken(trip)

    def _room_for_newcomer(self, trip, size):
        """A free place goes to someone new only if nobody waiting could use it."""
        free = self._free(trip)
        return free >= size and not any(party_size(w) <= free for w in trip["waiting"])

    def _booking(self, trip, member_id):
        for where in ("going", "waiting"):
            for booking in trip[where]:
                if booking["member_id"] == member_id:
                    return where, booking
        return None, None

    def _offer_open(self, trip, booking, now):
        return (self._is_open(trip, now) and self._in_late_window(trip, now)
                and party_size(booking) <= self._free(trip))

    def _status(self, trip, member_id):
        where, booking = self._booking(trip, member_id)
        if where == "going":
            return {"status": "going"}
        if where == "waiting":
            return {"status": "waiting", "position": trip["waiting"].index(booking) + 1}
        return {"status": "none"}

    def _open_trip(self, trip_id, now):
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            raise ApiError(409, "trip_cancelled", "This trip has been cancelled.")
        if self._started(trip, now):
            raise ApiError(409, "trip_started",
                           "This trip has already started, so bookings can no longer be changed.")
        return trip

    def _reminder_at(self, trip):
        local = self._starts(trip).astimezone(self.tz)
        day = local.date() - timedelta(days=self.config["reminder_days"])
        at = datetime(day.year, day.month, day.day, self.config["reminder_hour"], tzinfo=self.tz)
        return at.astimezone(timezone.utc)

    def _settle(self, trip, now):
        """Hand out or offer free places, then send any reminders that are due.

        Called after every change to a trip, and every half second by the timer.
        Returns True if anything changed.
        """
        if not self._is_open(trip, now):
            return False
        changed = self._fill_places(trip, now)
        return self._send_due_reminders(trip, now) or changed

    def _fill_places(self, trip, now):
        changed = False
        free = self._free(trip)
        if self._in_late_window(trip, now):
            for booking in trip["waiting"]:
                fits = party_size(booking) <= free
                if fits and not booking["offered"]:
                    booking["offered"] = True
                    self._mail_member(now, "offer", self.store.members[booking["member_id"]], trip)
                    changed = True
                elif not fits and booking["offered"]:
                    booking["offered"] = False
                    changed = True
            return changed

        for booking in list(trip["waiting"]):
            if free <= 0:
                break
            if party_size(booking) <= free:
                trip["waiting"].remove(booking)
                trip["going"].append({"member_id": booking["member_id"],
                                      "guest_name": booking["guest_name"]})
                free -= party_size(booking)
                self._mail_member(now, "promoted", self.store.members[booking["member_id"]], trip)
                changed = True
        for booking in trip["waiting"]:
            if booking["offered"]:
                booking["offered"] = False
                changed = True
        return changed

    def _send_due_reminders(self, trip, now):
        if now < self._reminder_at(trip):
            return False
        changed = False
        for booking in trip["going"]:
            key = str(booking["member_id"])
            if trip["reminded"].get(key) != trip["starts_at"]:
                trip["reminded"][key] = trip["starts_at"]
                self._mail_member(now, "reminder", self.store.members[booking["member_id"]], trip)
                changed = True
        return changed

    def tick(self):
        """Timed work: reminders, and places freed while the clock moved. Runs every 0.5s."""
        with self.store.lock:
            now = self.clock.now()
            changed = False
            for trip in self.store.trips.values():
                changed = self._settle(trip, now) or changed
            if changed:
                self.store.save()

    # ------------------------------------------------------------------ mail and log

    def _reply_to(self, trip):
        if trip is not None:
            emails = [self.store.members[c]["email"] for c in trip["contacts"]
                      if c in self.store.members and self.store.members[c]["active"]]
            if emails:
                return emails
        contact = self.club_contact()
        return [contact] if contact else []

    def _trip_values(self, trip, member):
        values = {
            "title": trip["title"],
            "starts_at": format_local(self._starts(trip), self.tz),
            "places": trip["places"],
            "places_taken": self._taken(trip),
            "dropout_instructions": DROPOUT_INSTRUCTIONS,
        }
        if member is None:
            return values
        where, booking = self._booking(trip, member["id"])
        guest = booking["guest_name"] if booking else None
        if where == "going":
            position = ""
            status = "You have a place on this trip."
            guest_line = f"Your guest {guest} has a place with you." if guest else ""
        elif where == "waiting":
            position = trip["waiting"].index(booking) + 1
            status = f"You are number {position} on the waiting list."
            guest_line = f"Your guest {guest} is waiting with you." if guest else ""
        else:
            position = ""
            status = "You are not booked on this trip."
            guest_line = ""
        values.update(status=status, position=position, guest_name=guest or "",
                      guest_line=guest_line)
        return values

    def _mail_member(self, now, kind, member, trip=None, **extra):
        if not member["active"] or not member["email"]:
            return
        values = {"name": member["name"]}
        if trip is not None:
            values.update(self._trip_values(trip, member))
        values.update(extra)
        expires = trip["starts_at"] if trip is not None and kind in ("reminder", "offer") else None
        self.mailer.queue(now, kind, member["email"], values, self._reply_to(trip),
                          trip_id=trip["id"] if trip else None, expires_at=expires)

    def _notify_contacts(self, now, trip, member, change):
        """Close to the start, tell the trip's contacts so they can phone people."""
        if not self._in_late_window(trip, now):
            return
        values = self._trip_values(trip, None)
        values.update(member_name=self._display_name(member), change=change)
        contacts = [self.store.members[c] for c in trip["contacts"]
                    if c in self.store.members and self.store.members[c]["active"]]
        recipients = [(c["email"], c["name"]) for c in contacts]
        if not recipients and self.club_contact():
            recipients = [(self.club_contact(), "")]
        for email, name in recipients:
            self.mailer.queue(now, "contact_notice", email, dict(values, name=name),
                              self._reply_to(trip), trip_id=trip["id"])

    def _log(self, now, actor, action, member=None, trip=None, details=None):
        self.store.log.append({
            "at": format_time(now),
            "by_id": actor["id"],
            "action": action,
            "member_id": member["id"] if member else None,
            "trip_id": trip["id"] if trip else None,
            "details": details or {},
        })

    # ------------------------------------------------------------------ logging in

    def request_login(self, body):
        email = body.get("email")
        if not isinstance(email, str) or not email.strip():
            raise invalid("Please give an email address.")
        if self.auth_mode != "link":
            return  # the national login identifies people; no links are sent
        email = normalise_email(email)
        with self._change() as now:
            hour_ago = now - timedelta(hours=1)
            for address in list(self._login_requests):
                recent = [t for t in self._login_requests[address] if t > hour_ago]
                if recent:
                    self._login_requests[address] = recent
                else:
                    del self._login_requests[address]
            recent = self._login_requests.setdefault(email, [])
            if len(recent) >= self.config["login_links_per_hour"]:
                return  # same reply either way, so nobody learns anything
            recent.append(now)

            member = self._member_by_email(email)
            if member is None or not member["active"]:
                return
            token = secrets.token_urlsafe(32)
            days = self.config["login_link_days"]
            self._forget_expired(now)
            self.store.login_tokens[_hash(token)] = {
                "member_id": member["id"],
                "expires_at": format_time(now + timedelta(days=days)),
            }
            self._mail_member(now, "login", member, link=LOGIN_URL + token, days=days)

    def login(self, body):
        if self.auth_mode != "link":
            raise invalid("Login links are turned off; log in through the national login.")
        token = body.get("token")
        if not isinstance(token, str) or not token:
            raise invalid("Please give the token from your login link.")
        with self._change() as now:
            record = self.store.login_tokens.get(_hash(token))
            member = self.store.members.get(record["member_id"]) if record else None
            if (record is None or parse_time(record["expires_at"]) <= now
                    or member is None or not member["active"]):
                raise ApiError(401, "invalid_token",
                               "That login link has expired or isn't valid. Please ask for a new one.")
            session = secrets.token_urlsafe(32)
            self.store.sessions[_hash(session)] = {
                "member_id": member["id"],
                "expires_at": format_time(now + timedelta(days=self.config["session_days"])),
            }
            return {"session": session, "member_id": member["id"],
                    "organiser": member["organiser"]}

    def authenticate(self, bearer, header_email):
        """Return the caller's member id, or refuse with 401."""
        refused = ApiError(401, "not_logged_in", "Please log in.")
        with self._read() as now:
            if self.auth_mode == "header":
                member = self._member_by_email(normalise_email(header_email or "")) \
                    if header_email else None
            else:
                record = self.store.sessions.get(_hash(bearer)) if bearer else None
                if record is None or parse_time(record["expires_at"]) <= now:
                    raise refused
                member = self.store.members.get(record["member_id"])
            if member is None or not member["active"]:
                raise refused
            return member["id"]

    def logout(self, bearer):
        if self.auth_mode != "link" or not bearer:
            return {}
        with self._change():
            self.store.sessions.pop(_hash(bearer), None)
        return {}

    def logout_all(self, actor_id):
        with self._change():
            self._forget_logins(actor_id)
        return {}

    def _forget_logins(self, member_id):
        for table in (self.store.sessions, self.store.login_tokens):
            for key in [k for k, v in table.items() if v["member_id"] == member_id]:
                del table[key]

    def _forget_expired(self, now):
        for table in (self.store.sessions, self.store.login_tokens):
            for key in [k for k, v in table.items() if parse_time(v["expires_at"]) <= now]:
                del table[key]

    # ------------------------------------------------------------------ members

    def _member_view(self, member, full=True):
        view = {
            "id": member["id"],
            "name": self._display_name(member),
            "email": member["email"],
            "phone": member["phone"],
            "organiser": member["organiser"],
        }
        if full:
            view.update(active=member["active"], erased=member["erased"])
        return view

    def _new_member(self, now, email, name, phone, organiser):
        member = {
            "id": self.store.new_id("member"),
            "name": name,
            "email": email,
            "phone": phone,
            "organiser": organiser,
            "active": True,
            "erased": False,
            "created_at": format_time(now),
        }
        self.store.members[member["id"]] = member
        return member

    @staticmethod
    def _clean_name(body, required):
        if "name" not in body and not required:
            return None
        name = body.get("name")
        if not isinstance(name, str) or not name.strip():
            raise invalid("A name is needed.")
        if len(name) > 200:
            raise invalid("That name is too long.")
        return " ".join(name.split())

    @staticmethod
    def _clean_phone(body):
        phone = body.get("phone")
        if phone is None:
            return ""
        if not isinstance(phone, str) or len(phone) > 50:
            raise invalid("The phone number must be text.")
        return phone.strip()

    @staticmethod
    def _clean_email(body):
        email = body.get("email")
        if not isinstance(email, str) or not is_email(normalise_email(email)):
            raise invalid("A valid email address is needed.")
        return normalise_email(email)

    @staticmethod
    def _clean_flag(body, key):
        value = body.get(key, False)
        if not isinstance(value, bool):
            raise invalid(f"'{key}' must be true or false.")
        return value

    def list_members(self, actor_id):
        with self._read():
            self._organiser(actor_id)
            members = sorted(self.store.members.values(), key=lambda m: m["id"])
            return {"members": [self._member_view(m) for m in members]}

    def me(self, actor_id):
        with self._read():
            return self._member_view(self._actor(actor_id), full=False)

    def update_me(self, actor_id, body):
        if "email" in body or "organiser" in body:
            raise not_allowed("Only an organiser can change an email address or who is an organiser.")
        with self._change() as now:
            member = self._actor(actor_id)
            self._apply_member_changes(now, member, member, body)
            return self._member_view(member, full=False)

    def add_member(self, actor_id, body):
        with self._change() as now:
            actor = self._organiser(actor_id)
            email = self._clean_email(body)
            name = self._clean_name(body, required=True)
            phone = self._clean_phone(body)
            organiser = self._clean_flag(body, "organiser")
            existing = self._member_by_email(email)
            if existing is not None and existing["active"]:
                raise ApiError(409, "email_taken", "A member already has that email address.")
            if existing is not None:
                # A switched-off member comes back with their old record and history.
                existing.update(name=name, phone=phone, organiser=organiser, active=True)
                self._log(now, actor, "member_added", existing, details={"returning": True})
                return {"id": existing["id"]}
            member = self._new_member(now, email, name, phone, organiser)
            self._log(now, actor, "member_added", member)
            return {"id": member["id"]}

    def update_member(self, actor_id, member_id, body):
        with self._change() as now:
            actor = self._organiser(actor_id)
            member = self._member(member_id)
            if member["erased"]:
                raise not_found("That member's details have been erased.")
            self._apply_member_changes(now, actor, member, body)
            return self._member_view(member)

    def _apply_member_changes(self, now, actor, member, body):
        changes = {}
        name = self._clean_name(body, required=False)
        if name is not None:
            changes["name"] = name
        if "phone" in body:
            changes["phone"] = self._clean_phone(body)
        if "email" in body:
            email = self._clean_email(body)
            other = self._member_by_email(email)
            if other is not None and other is not member:
                raise ApiError(409, "email_taken", "A member already has that email address.")
            changes["email"] = email
        if "organiser" in body:
            organiser = self._clean_flag(body, "organiser")
            if (member["organiser"] and not organiser and member["active"]
                    and len(self._active_organisers()) == 1):
                raise ApiError(409, "last_organiser",
                               "The club must always have an organiser, so this one can't be removed.")
            changes["organiser"] = organiser
            if not organiser:
                self._drop_from_contacts(member)
        changes = {k: v for k, v in changes.items() if member[k] != v}
        if changes:
            member.update(changes)
            self._log(now, actor, "member_changed", member, details={"fields": sorted(changes)})

    def _drop_from_contacts(self, member):
        for trip in self.store.trips.values():
            if member["id"] in trip["contacts"]:
                trip["contacts"].remove(member["id"])

    def switch_off(self, actor_id, member_id):
        with self._change() as now:
            actor = self._organiser(actor_id)
            member = self._member(member_id)
            if member["active"]:
                self._switch_off(now, member)
                self._log(now, actor, "member_switched_off", member)
            return {}

    def _switch_off(self, now, member):
        if member["organiser"] and len(self._active_organisers()) == 1:
            raise ApiError(409, "last_organiser",
                           "The club must always have an organiser, so this one can't be switched off.")
        member["active"] = False
        self._forget_logins(member["id"])
        self._drop_from_contacts(member)
        # Free their places on trips still to come; they get no email about it.
        for trip in self.store.trips.values():
            if not self._is_open(trip, now):
                continue
            where, booking = self._booking(trip, member["id"])
            if booking is None:
                continue
            trip[where].remove(booking)
            if where == "going":
                self._notify_contacts(now, trip, member, "left the club and lost their place")
            self._settle(trip, now)

    def erase(self, actor_id, member_id):
        with self._change() as now:
            actor = self._organiser(actor_id)
            member = self._member(member_id)
            if member["erased"]:
                return {}
            if member["active"]:
                self._switch_off(now, member)
                self._log(now, actor, "member_switched_off", member)
            old_email = member["email"]
            member.update(name=FORMER_MEMBER, email=None, phone=None, erased=True)
            for trip in self.store.trips.values():
                _, booking = self._booking(trip, member["id"])
                if booking is not None and booking["guest_name"]:
                    booking["guest_name"] = "Guest"
            self.store.mail = [m for m in self.store.mail if m["to"] != old_email]
            self._log(now, actor, "member_erased", member)
            return {}

    # ------------------------------------------------------------------ trips: organisers

    def _clean_trip_fields(self, body, now, creating):
        fields = {}
        if creating or "title" in body:
            title = body.get("title")
            if not isinstance(title, str) or not title.strip():
                raise invalid("A trip needs a title.")
            fields["title"] = " ".join(title.split())
        if creating or "starts_at" in body:
            try:
                starts = parse_time(body.get("starts_at"))
            except (ValueError, TypeError):
                raise invalid("starts_at must be a time such as 2027-05-01T08:00:00Z.") from None
            if starts <= now:
                raise invalid("The start time must be in the future.")
            fields["starts_at"] = format_time(starts)
        if creating or "places" in body:
            places = body.get("places")
            if not _is_int(places) or places < 1:
                raise invalid("places must be a whole number of at least 1.")
            fields["places"] = places
        if "contacts" in body:
            contacts = body["contacts"]
            if not isinstance(contacts, list) or not all(_is_int(c) for c in contacts):
                raise invalid("contacts must be a list of organisers' member ids.")
            for contact in contacts:
                member = self.store.members.get(contact)
                if member is None or not member["active"] or not member["organiser"]:
                    raise invalid(f"Member {contact} is not an organiser, so can't be a contact.")
            fields["contacts"] = list(dict.fromkeys(contacts))
        return fields

    def create_trip(self, actor_id, body):
        with self._change() as now:
            actor = self._organiser(actor_id)
            fields = self._clean_trip_fields(body, now, creating=True)
            trip = {
                "id": self.store.new_id("trip"),
                "title": fields["title"],
                "starts_at": fields["starts_at"],
                "places": fields["places"],
                "cancelled": False,
                "created_at": format_time(now),
                "created_by": actor["id"],
                "contacts": fields.get("contacts", [actor["id"]]),
                "going": [],
                "waiting": [],
                "reminded": {},
            }
            self.store.trips[trip["id"]] = trip
            self._log(now, actor, "trip_created", trip=trip)
            return {"id": trip["id"]}

    def update_trip(self, actor_id, trip_id, body):
        with self._change() as now:
            actor = self._organiser(actor_id)
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                raise ApiError(409, "trip_cancelled", "This trip has been cancelled, so it can't be changed.")
            if self._started(trip, now):
                raise ApiError(409, "trip_started", "This trip has already started, so it can't be changed.")
            fields = self._clean_trip_fields(body, now, creating=False)
            changes = {k: {"from": trip[k], "to": v} for k, v in fields.items() if trip[k] != v}
            if not changes:
                return {}
            old_starts = self._starts(trip)
            trip.update({k: c["to"] for k, c in changes.items()})
            self._log(now, actor, "trip_changed", trip=trip, details=changes)
            if "starts_at" in changes:
                for booking in trip["going"] + trip["waiting"]:
                    self._mail_member(now, "time_changed", self.store.members[booking["member_id"]],
                                      trip, old_starts_at=format_local(old_starts, self.tz))
            self._settle(trip, now)
            return {}

    def cancel_trip(self, actor_id, trip_id):
        with self._change() as now:
            actor = self._organiser(actor_id)
            trip = self._trip(trip_id)
            if trip["cancelled"]:
                return {}
            if self._started(trip, now):
                raise ApiError(409, "trip_started", "This trip has already started, so it can't be cancelled.")
            trip["cancelled"] = True
            self._log(now, actor, "trip_cancelled", trip=trip)
            for booking in trip["going"] + trip["waiting"]:
                self._mail_member(now, "cancelled", self.store.members[booking["member_id"]], trip)
            return {}

    # ------------------------------------------------------------------ trips: viewing

    def _trip_view(self, trip, viewer, now, detail):
        where, booking = self._booking(trip, viewer["id"])
        me = {"status": "none"}
        if where == "going":
            me = {"status": "going"}
        elif where == "waiting":
            me = {"status": "offered" if self._offer_open(trip, booking, now) else "waiting",
                  "position": trip["waiting"].index(booking) + 1}
        me["guest_name"] = booking["guest_name"] if booking else None

        view = {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "starts_at_local": self._starts(trip).astimezone(self.tz).strftime("%Y-%m-%d %H:%M"),
            "places": trip["places"],
            "places_taken": self._taken(trip),
            "cancelled": trip["cancelled"],
            "started": self._started(trip, now),
            "contacts": [{"member_id": c, "name": self._display_name(self.store.members[c])}
                         for c in trip["contacts"] if c in self.store.members],
            "me": me,
        }
        if viewer["organiser"]:
            view["waiting_count"] = sum(party_size(b) for b in trip["waiting"])
        if not detail:
            return view
        if viewer["organiser"]:
            view["going"] = [self._person(b) for b in trip["going"]]
            view["waiting"] = [self._person(b) for b in trip["waiting"]]
        elif where == "going":
            view["going"] = [self._public_person(b) for b in trip["going"]]
        return view

    def _person(self, booking):
        member = self.store.members[booking["member_id"]]
        return {"member_id": member["id"], "name": self._display_name(member),
                "phone": member["phone"], "guest_name": booking["guest_name"]}

    def _public_person(self, booking):
        member = self.store.members[booking["member_id"]]
        name = FORMER_MEMBER if member["erased"] else short_name(member["name"])
        return {"name": name + (" + guest" if booking["guest_name"] else "")}

    def list_trips(self, actor_id, include_past):
        with self._read() as now:
            viewer = self._actor(actor_id)
            trips = [t for t in self.store.trips.values()
                     if include_past or self._starts(t) > now]
            trips.sort(key=lambda t: (t["starts_at"], t["id"]))
            return {"trips": [self._trip_view(t, viewer, now, detail=False) for t in trips]}

    def get_trip(self, actor_id, trip_id):
        with self._read() as now:
            viewer = self._actor(actor_id)
            return self._trip_view(self._trip(trip_id), viewer, now, detail=True)

    # ------------------------------------------------------------------ trips: bookings

    def _target(self, actor, body):
        """Who a booking call is for: the caller, or anyone if an organiser passes member_id."""
        member_id = body.get("member_id")
        if member_id is None or member_id == actor["id"]:
            return actor
        if not _is_int(member_id):
            raise invalid("member_id must be a member's id.")
        if not actor["organiser"]:
            raise not_allowed("Only an organiser can do that for someone else.")
        member = self.store.members.get(member_id)
        if member is None or not member["active"]:
            raise not_found("There is no current member with that id.")
        return member

    def _guest_name(self, body):
        guest = body.get("guest_name")
        if guest is None:
            return None
        if not isinstance(guest, str):
            raise invalid("guest_name must be text.")
        guest = " ".join(guest.split())
        if not guest:
            return None
        if self.config["guest_limit"] < 1:
            raise ApiError(409, "guest_limit", "Guests can't be brought on trips.")
        if len(guest) > 200:
            raise invalid("That guest name is too long.")
        return guest

    def signup(self, actor_id, trip_id, body):
        with self._change() as now:
            actor = self._actor(actor_id)
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now)
            guest = self._guest_name(body)
            where, booking = self._booking(trip, member["id"])

            if booking is None:
                booking = {"member_id": member["id"], "guest_name": guest}
                if self._room_for_newcomer(trip, party_size(booking)):
                    trip["going"].append(booking)
                    self._log(now, actor, "signup", member, trip, {"result": "going"})
                    self._mail_member(now, "signup", member, trip)
                    self._notify_contacts(now, trip, member, "taken a free place")
                    self._settle(trip, now)
                else:
                    booking.update(joined_at=format_time(now), offered=False)
                    trip["waiting"].append(booking)
                    self._log(now, actor, "signup", member, trip, {"result": "waiting"})
                    self._settle(trip, now)
                    if not booking["offered"]:  # an offer email already says it all
                        self._mail_member(now, "waiting", member, trip)

            elif guest is not None and guest != booking["guest_name"]:
                if not booking["guest_name"] and where == "going" and not self._room_for_newcomer(trip, 1):
                    raise ApiError(409, "trip_full",
                                   "There's no free place for a guest on this trip, so your "
                                   "booking hasn't changed.")
                renamed = bool(booking["guest_name"])
                booking["guest_name"] = guest
                self._log(now, actor, "guest_added", member, trip, {"renamed": renamed})
                change = (f"Your guest is now {guest}." if renamed
                          else f"{guest} is now booked as your guest.")
                self._mail_member(now, "guest", member, trip, change=change)
                if where == "going" and not renamed:
                    self._notify_contacts(now, trip, member, "added a guest")
                self._settle(trip, now)

            return self._status(trip, member["id"])

    def dropout(self, actor_id, trip_id, body):
        with self._change() as now:
            actor = self._actor(actor_id)
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now)
            where, booking = self._booking(trip, member["id"])
            if booking is None:
                return {"status": "none"}  # clicking twice is not an error
            trip[where].remove(booking)
            self._log(now, actor, "dropout", member, trip, {"from": where})
            self._mail_member(now, "dropout", member, trip)
            if where == "going":
                self._notify_contacts(now, trip, member, "dropped out")
            self._settle(trip, now)
            return {"status": "none"}

    def accept(self, actor_id, trip_id, body):
        with self._change() as now:
            actor = self._actor(actor_id)
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now)
            where, booking = self._booking(trip, member["id"])
            if where == "going":
                return {"status": "going"}
            if where is None:
                raise ApiError(409, "place_gone",
                               "You're not on the waiting list for this trip. Sign up to join it.")
            if not self._offer_open(trip, booking, now):
                position = trip["waiting"].index(booking) + 1
                raise ApiError(409, "place_gone",
                               f"Sorry, that place has already gone. You're still number "
                               f"{position} on the waiting list.")
            trip["waiting"].remove(booking)
            trip["going"].append({"member_id": member["id"], "guest_name": booking["guest_name"]})
            self._log(now, actor, "accept", member, trip)
            self._mail_member(now, "promoted", member, trip)
            self._notify_contacts(now, trip, member, "taken a free place")
            self._settle(trip, now)
            return {"status": "going"}

    def remove_guest(self, actor_id, trip_id, body):
        with self._change() as now:
            actor = self._actor(actor_id)
            member = self._target(actor, body)
            trip = self._open_trip(trip_id, now)
            where, booking = self._booking(trip, member["id"])
            if booking is not None and booking["guest_name"]:
                booking["guest_name"] = None
                self._log(now, actor, "guest_removed", member, trip)
                self._mail_member(now, "guest", member, trip,
                                  change="Your guest is no longer booked on this trip.")
                if where == "going":
                    self._notify_contacts(now, trip, member, "removed their guest")
                self._settle(trip, now)
            return self._status(trip, member["id"])

    # ------------------------------------------------------------------ records

    def read_log(self, actor_id, member_id=None, trip_id=None):
        with self._read():
            self._organiser(actor_id)
            entries = [e for e in self.store.log
                       if (member_id is None or e["member_id"] == member_id)
                       and (trip_id is None or e["trip_id"] == trip_id)]
            return {"log": [transfer.log_entry_view(self.store, e) for e in entries]}

    def mail_failures(self, actor_id):
        with self._read():
            self._organiser(actor_id)
            return {"failures": self.mailer.failures()}

    def export(self, actor_id):
        with self._read() as now:
            self._organiser(actor_id)
            return transfer.export_club(self.store, now)
