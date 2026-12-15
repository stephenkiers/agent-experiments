"""The club's rules: logins, members, trips, places, waiting lists, offers, reminders and mail.

Every public method expects `self.lock` to be held by the caller (the HTTP layer
holds it for each request and the timer holds it for each tick), so two
requests never change the state at the same time. Every method reads the clock
itself, so a request sees one consistent "now".

Places and bookings:
    A booking is one member, with a guest or without one. It takes one place,
    or two with a guest. A member has at most one booking per trip.
    `places_taken` counts the seats of bookings that are going.

    Waiting bookings are kept in the trip's `bookings` list in arrival order;
    the waiting position is the place in that order among the waiting ones.

Offers:
    Before the late window, a free place goes at once to the first waiting
    booking that fits. If only bigger bookings are waiting, the one free place
    is offered to them, one at a time, with `claim_hours` to take it. Inside the
    late window nobody is moved up: every waiting booking is offered the free
    places, and the first to accept gets them, until the trip starts.
"""

import hashlib
import re
import secrets
import threading
from datetime import datetime, time, timedelta

from .clock import UTC, format_time, parse_time
from .config import ConfigError
from .errors import ApiError

LOGIN_LINK_DAYS = 7
SESSION_DAYS = 90
LOGIN_LINKS_PER_HOUR = 3
LOGIN_WINDOW = timedelta(hours=1)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NOT_AVAILABLE = "Sorry, that place has already gone to someone else."


def new_state():
    """An empty club."""
    return {
        "version": 1,
        "next_member_id": 1,
        "next_trip_id": 1,
        "next_mail_id": 1,
        "members": {},
        "trips": {},
        "tokens": {},            # sha256 of a login link -> {member_id, expires}
        "sessions": {},          # sha256 of a session -> {member_id, expires}
        "login_requests": {},    # email -> times of recent link requests
        "log": [],
        "mail_failures": [],
        "pending_mail": [],      # written, but not yet handed to the sender
    }


def state_from_export(document):
    """Turn a file made by GET /export into a state. Raises ConfigError if it is not one."""
    if not isinstance(document, dict) or document.get("version") != 1:
        raise ConfigError("The import file is not in a format this server reads.")
    for key, kind in (("members", dict), ("trips", dict), ("log", list), ("mail_failures", list)):
        if not isinstance(document.get(key), kind):
            raise ConfigError(f"The import file has no {key} section.")
    counters = ("next_member_id", "next_trip_id", "next_mail_id")
    for key in counters:
        if isinstance(document.get(key), bool) or not isinstance(document.get(key), int):
            raise ConfigError(f"The import file has no {key} counter.")
    state = new_state()
    for key in counters + ("members", "trips", "log", "mail_failures"):
        state[key] = document[key]
    return state


def normalise_email(value):
    """Lower case with spaces removed. Addresses are stored and compared this way."""
    if not isinstance(value, str):
        raise ApiError(400, "Please give an email address as text.")
    email = "".join(value.split()).lower()
    if not EMAIL_PATTERN.match(email):
        raise ApiError(400, "That does not look like an email address. Please check it and try again.")
    return email


def public_name(name):
    """The name members see: first name and an initial, e.g. 'Mary O.'. One-word names are shown whole."""
    words = name.split()
    if len(words) <= 1:
        return name.strip()
    return f"{words[0]} {words[-1][0]}."


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def _text(body, key, required, limit, message):
    value = body.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError(400, message)
    value = value.strip()
    if required and not value:
        raise ApiError(400, message)
    if len(value) > limit:
        raise ApiError(400, f"Please keep that to {limit} characters or fewer.")
    return value


def _local_text(moment, zone):
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y at %H:%M}"


class Club:
    """The club's state, and the rules that change it."""

    def __init__(self, state, config, mailer, clock, store, auth_mode="link"):
        self.state = state
        self.config = config
        self.mailer = mailer
        self.clock = clock
        self.store = store
        self.auth_mode = auth_mode
        self.lock = threading.RLock()

    # ------------------------------------------------------------------
    # Housekeeping: called after every request and by the timer
    # ------------------------------------------------------------------

    def settle(self):
        """Bring the time-based rules up to date, save, and send queued mail."""
        now = self.clock.now()
        self._forget_expired_secrets(now)
        for trip in self.state["trips"].values():
            if not trip["cancelled"]:
                self._reconcile(trip, now)
                self._send_reminders(trip, now)
                self._check_empty_places(trip, now)
        self.store.save(self.state)
        self._send_pending_mail(now)
        self.store.save(self.state)

    def ensure_organiser(self, email):
        """Make sure the first organiser exists. Called at start-up."""
        if self._member_by_email(email) is None:
            self._new_member(email, name="", phone="", organiser=True)

    def has_organiser(self):
        return any(m["organiser"] and m["active"] for m in self.state["members"].values())

    # ------------------------------------------------------------------
    # Logging in
    # ------------------------------------------------------------------

    def authenticate(self, bearer, header_email):
        """Return the member making the call, or raise a 401.

        With AUTH=link the caller sends `Authorization: Bearer <session>`.
        With AUTH=header the caller is the member named in X-Member-Email.
        """
        now = self.clock.now()
        if self.auth_mode == "header":
            try:
                email = normalise_email(header_email)
            except ApiError:
                email = None
            member = self._member_by_email(email) if email else None
        else:
            if not bearer:
                raise ApiError(401, "Please log in before using this service.")
            session = self.state["sessions"].get(_digest(bearer))
            if session is None or now >= parse_time(session["expires"]):
                raise ApiError(401, "Your login has ended. Please ask for a new login link.")
            member = self.state["members"].get(str(session["member_id"]))
        if member is None or not member["active"]:
            raise ApiError(401, "You are not signed in as a current member.")
        return member

    def request_login(self, email_text):
        """Mail a login link to a member. The reply is the same whether or not the address is a member's."""
        self._refuse_without_links()
        now = self.clock.now()
        email = normalise_email(email_text)
        history = self._recent_link_requests(email, now)
        allowed = len(history) < LOGIN_LINKS_PER_HOUR
        history.append(format_time(now))
        member = self._member_by_email(email)
        if member is not None and member["active"] and allowed:
            token = secrets.token_urlsafe(32)
            self.state["tokens"][_digest(token)] = {
                "member_id": member["id"],
                "expires": format_time(now + timedelta(days=LOGIN_LINK_DAYS)),
            }
            link = f"{self.config.site_url}/login?token={token}"
            self._queue_mail(member["email"], "login", self._values(link=link, name=member["name"]),
                             self._login_reply_to())
        return {"message": "If that address belongs to a club member, a login link is on its way."}

    def redeem_login(self, token):
        """Trade a login link for a session. A link works for a week and can be used more than once."""
        self._refuse_without_links()
        now = self.clock.now()
        if not isinstance(token, str) or not token:
            raise ApiError(400, "Please send the token from your login link.")
        record = self.state["tokens"].get(_digest(token))
        if record is None:
            raise ApiError(401, "That login link is not valid. Please ask the club for a new one.")
        if now >= parse_time(record["expires"]):
            raise ApiError(401, "That login link has expired. Please ask the club for a new one.")
        member = self.state["members"].get(str(record["member_id"]))
        if member is None or not member["active"]:
            raise ApiError(401, "That login link is no longer valid, because you are no longer a member.")
        session = secrets.token_urlsafe(32)
        self.state["sessions"][_digest(session)] = {
            "member_id": member["id"],
            "expires": format_time(now + timedelta(days=SESSION_DAYS)),
        }
        return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}

    def _refuse_without_links(self):
        if self.auth_mode == "header":
            raise ApiError(403, "Login links are not sent on this server. Sign-in is handled by the national login.")

    def _recent_link_requests(self, email, now):
        """The link requests for this address in the last hour, pruned in place."""
        cutoff = now - LOGIN_WINDOW
        history = self.state["login_requests"].setdefault(email, [])
        history[:] = [stamp for stamp in history if parse_time(stamp) > cutoff]
        return history

    def _forget_expired_secrets(self, now):
        for table in ("tokens", "sessions"):
            items = self.state[table]
            for key in [k for k, v in items.items() if now >= parse_time(v["expires"])]:
                del items[key]
        cutoff = now - LOGIN_WINDOW
        for email in list(self.state["login_requests"]):
            kept = [stamp for stamp in self.state["login_requests"][email] if parse_time(stamp) > cutoff]
            if kept:
                self.state["login_requests"][email] = kept
            else:
                del self.state["login_requests"][email]

    # ------------------------------------------------------------------
    # Members (organisers only)
    # ------------------------------------------------------------------

    def add_member(self, actor, body):
        self._require_organiser(actor)
        now = self.clock.now()
        email = normalise_email(body.get("email"))
        name = _text(body, "name", True, 100, "Please give the member's name.")
        phone = _text(body, "phone", False, 50, "Please give the phone number as text.")
        organiser = body.get("organiser", False)
        if not isinstance(organiser, bool):
            raise ApiError(400, "Please say whether the member is an organiser, as true or false.")
        if self._member_by_email(email) is not None:
            raise ApiError(409, "Another member already has that email address.")
        member = self._new_member(email, name, phone, organiser)
        self._log(actor, "member_added", member["email"], None, now)
        return {"id": member["id"]}

    def remove_member(self, actor, member_id):
        """Switch a member off. Their places on future trips are freed; past trips keep them."""
        self._require_organiser(actor)
        now = self.clock.now()
        member = self._member(member_id)
        if member is actor:
            raise ApiError(400, "You cannot remove yourself. Ask another organiser to do it.")
        if not member["active"]:
            return {"ok": True}
        member["active"] = False
        member["organiser"] = False
        for trip in self.state["trips"].values():
            trip["contacts"] = [c for c in trip["contacts"] if c != member["id"]]
            if self._starts(trip) > now:
                before = len(trip["bookings"])
                trip["bookings"] = [b for b in trip["bookings"] if b["member_id"] != member["id"]]
                if len(trip["bookings"]) != before and not trip["cancelled"]:
                    self._reconcile(trip, now)
        self._log(actor, "member_removed", member["email"], None, now)
        return {"ok": True}

    def _new_member(self, email, name, phone, organiser):
        member_id = self.state["next_member_id"]
        self.state["next_member_id"] += 1
        member = {"id": member_id, "email": email, "name": name, "phone": phone,
                  "organiser": organiser, "active": True}
        self.state["members"][str(member_id)] = member
        return member

    def _member(self, member_id):
        member = self.state["members"].get(str(member_id))
        if member is None:
            raise ApiError(404, "We could not find that member.")
        return member

    def _member_by_email(self, email):
        for member in self.state["members"].values():
            if member["email"] == email:
                return member
        return None

    # ------------------------------------------------------------------
    # Trips (organisers create, change and cancel them)
    # ------------------------------------------------------------------

    def create_trip(self, actor, body):
        self._require_organiser(actor)
        now = self.clock.now()
        title = _text(body, "title", True, 200, "Please give the trip a title.")
        starts = self._time_field(body, "starts_at")
        places = self._places_field(body.get("places"))
        trip_id = self.state["next_trip_id"]
        self.state["next_trip_id"] += 1
        trip = {
            "id": trip_id,
            "title": title,
            "starts_at": format_time(starts),
            "places": places,
            "cancelled": False,
            "contacts": [actor["id"]],
            "created_by": actor["id"],
            "alerted": False,
            "bookings": [],
        }
        self.state["trips"][str(trip_id)] = trip
        self._log(actor, "trip_created", None, trip_id, now)
        return {"id": trip_id}

    def update_trip(self, actor, trip_id, body):
        self._require_organiser(actor)
        now = self.clock.now()
        trip = self._trip(trip_id)
        allowed = {"title", "starts_at", "places", "contacts"}
        if set(body) - allowed:
            raise ApiError(400, "You can change only the title, start time, places and contacts of a trip.")
        if trip["cancelled"]:
            raise ApiError(409, "This trip has been cancelled, so it can no longer be changed.")
        if "title" in body:
            title = _text(body, "title", True, 200, "Please give the trip a title.")
        if "starts_at" in body:
            starts = self._time_field(body, "starts_at")
        if "places" in body:
            places = self._places_field(body["places"])
        if "contacts" in body:
            contacts = self._contacts_field(body["contacts"])

        told = False
        if "title" in body and title != trip["title"]:
            trip["title"] = title
            told = True
        if "starts_at" in body and format_time(starts) != trip["starts_at"]:
            trip["starts_at"] = format_time(starts)
            told = True
        if "places" in body:
            trip["places"] = places
        if "contacts" in body:
            trip["contacts"] = contacts
        if told:
            for booking in trip["bookings"]:
                self._mail_member(trip, self._member(booking["member_id"]), "trip_changed")
        self._log(actor, "trip_changed", None, trip_id, now)
        self._reconcile(trip, now)
        return self.trip_detail(actor, trip_id)

    def cancel_trip(self, actor, trip_id):
        """Cancel a trip. It stays listed, marked cancelled, and everyone on it is mailed."""
        self._require_organiser(actor)
        now = self.clock.now()
        trip = self._trip(trip_id)
        if not trip["cancelled"]:
            trip["cancelled"] = True
            for booking in trip["bookings"]:
                self._mail_member(trip, self._member(booking["member_id"]), "cancelled")
            self._log(actor, "trip_cancelled", None, trip_id, now)
        return self.trip_detail(actor, trip_id)

    def list_trips(self, actor, include_past):
        now = self.clock.now()
        trips = sorted(self.state["trips"].values(), key=lambda t: (self._starts(t), t["id"]))
        listed = []
        for trip in trips:
            if not include_past and self._started(trip, now):
                continue
            item = self._summary(trip)
            item["me"] = self._me(trip, actor)
            listed.append(item)
        return {"trips": listed}

    def trip_detail(self, actor, trip_id):
        """The trip as the caller may see it. Organisers see who is going and who is waiting."""
        trip = self._trip(trip_id)
        view = self._summary(trip)
        view["me"] = self._me(trip, actor)
        if actor["organiser"]:
            view["contacts"] = list(trip["contacts"])
            view["going"] = [self._person(b) for b in trip["bookings"] if b["status"] == "going"]
            view["waiting"] = [self._person(b) for b in self._waiting(trip)]
        elif view["me"]["status"] == "going":
            view["going"] = [{"name": public_name(self._member(b["member_id"])["name"])}
                             for b in trip["bookings"] if b["status"] == "going"]
        return view

    def _trip(self, trip_id):
        trip = self.state["trips"].get(str(trip_id))
        if trip is None:
            raise ApiError(404, "We could not find that trip.")
        return trip

    def _summary(self, trip):
        return {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": self._starts(trip).astimezone(self.config.zone).isoformat(timespec="seconds"),
            "places": trip["places"],
            "places_taken": self._going_seats(trip),
            "cancelled": trip["cancelled"],
        }

    def _person(self, booking):
        member = self._member(booking["member_id"])
        return {
            "member_id": member["id"],
            "name": member["name"],
            "phone": member["phone"],
            "guest_name": booking["guest_name"],
        }

    def _time_field(self, body, key):
        try:
            return parse_time(body.get(key))
        except (ValueError, TypeError):
            raise ApiError(400, "Please give the start time as an ISO 8601 time in UTC, such as 2027-05-01T08:00:00Z.")

    @staticmethod
    def _places_field(value):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ApiError(400, "Please give the number of places as a whole number, zero or more.")
        return value

    def _contacts_field(self, value):
        bad = ApiError(400, "Trip contacts must be organisers of the club, given as a list of member numbers.")
        if not isinstance(value, list):
            raise bad
        ids = []
        for item in value:
            if isinstance(item, bool) or not isinstance(item, int):
                raise bad
            member = self.state["members"].get(str(item))
            if member is None or not member["active"] or not member["organiser"]:
                raise bad
            if item not in ids:
                ids.append(item)
        return ids

    # ------------------------------------------------------------------
    # Signing up, dropping out, accepting an offer
    # ------------------------------------------------------------------

    def signup(self, actor, trip_id, body):
        now = self.clock.now()
        trip = self._trip(trip_id)
        target = self._target(actor, body)
        guest = self._guest(body)
        if trip["cancelled"]:
            raise ApiError(409, "This trip has been cancelled, so nobody can sign up for it.")
        if self._started(trip, now):
            raise ApiError(409, "This trip has already started, so sign-up is closed.")

        booking = self._booking(trip, target["id"])
        if booking is None:
            size = 2 if guest else 1
            waiting_exists = bool(self._waiting(trip))
            status = "waiting" if waiting_exists or self._free_seats(trip) < size else "going"
            booking = {"member_id": target["id"], "guest_name": guest, "status": status,
                       "offer": None, "lapsed": False, "reminded": False}
            trip["bookings"].append(booking)
            if status == "going":
                self._mail_member(trip, target, "booked", guest_line=self._guest_line(guest))
            else:
                self._mail_member(trip, target, "waiting", position=self._position(trip, booking))
        elif guest and guest != booking["guest_name"]:
            if booking["guest_name"]:
                raise ApiError(409, "You already have a guest booked on this trip.")
            if booking["offer"]:
                raise ApiError(409, "Please accept the place you have been offered before adding a guest.")
            if booking["status"] == "going" and self._free_seats(trip) < 1:
                raise ApiError(409, "The trip is full, so a guest cannot be added. Your place is unchanged.")
            booking["guest_name"] = guest

        if target is not actor:
            self._log(actor, "signup", target["email"], trip_id, now)
        self._reconcile(trip, now)
        return self._signup_reply(trip, target)

    def dropout(self, actor, trip_id, body):
        now = self.clock.now()
        trip = self._trip(trip_id)
        target = self._target(actor, body)
        if self._started(trip, now):
            raise ApiError(409, "This trip has already started, so places can no longer be given up. Please speak to the organiser.")
        booking = self._booking(trip, target["id"])
        if booking is not None:
            trip["bookings"].remove(booking)
            if target is not actor:
                self._log(actor, "dropout", target["email"], trip_id, now)
                self._mail_member(trip, target, "dropped_out")
            self._reconcile(trip, now)
        return {"status": "none"}

    def accept(self, actor, trip_id):
        """Take a place that has been offered to the caller."""
        now = self.clock.now()
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            raise ApiError(409, "This trip has been cancelled, so no places are left to accept.")
        if self._started(trip, now):
            raise ApiError(409, "This trip has already started, so the place is no longer available.")
        booking = self._booking(trip, actor["id"])
        if booking is None:
            raise ApiError(409, NOT_AVAILABLE)
        if booking["status"] == "going":
            return {"status": "going"}
        free = self._free_seats(trip)
        if free < 1:
            raise ApiError(409, NOT_AVAILABLE)
        if booking["offer"] is None:
            raise ApiError(409, "That place has not been offered to you, so you cannot take it yet.")

        dropped = self._size(booking) > free
        if dropped:
            booking["guest_name"] = None
        booking["status"] = "going"
        booking["offer"] = None
        booking["lapsed"] = False
        note = " There was only one place, so you are booked without your guest." if dropped else ""
        self._mail_member(trip, actor, "moved_up", guest_line=note)
        self._reconcile(trip, now)
        reply = {"status": "going"}
        if dropped:
            reply["guest_dropped"] = True
        return reply

    def _target(self, actor, body):
        """Who a sign-up or drop-out is for: the caller, or a member an organiser names."""
        member_id = body.get("member_id")
        if member_id is None or member_id == actor["id"]:
            return actor
        if not actor["organiser"]:
            raise ApiError(403, "Members can only sign themselves up or drop themselves out.")
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise ApiError(400, "Please give the member as a member number.")
        member = self._member(member_id)
        if not member["active"]:
            raise ApiError(400, "That person is no longer a member of the club.")
        return member

    def _guest(self, body):
        value = body.get("guest_name")
        if value is None:
            return None
        if self.config.guest_limit < 1:
            raise ApiError(400, "Guests are not allowed on trips at this club.")
        if not isinstance(value, str) or not value.strip():
            raise ApiError(400, "Please give your guest's name, or leave the guest out.")
        name = value.strip()
        if len(name) > 100:
            raise ApiError(400, "Please keep the guest's name to 100 characters or fewer.")
        return name

    def _signup_reply(self, trip, member):
        me = self._me(trip, member)
        if me["status"] == "going":
            return {"status": "going", "waiting": False}
        return {"status": "waiting", "waiting": True, "position": me["position"],
                "offered": me["status"] == "offered"}

    def _me(self, trip, member):
        """The caller's own state on a trip: going, waiting, offered, or none."""
        booking = self._booking(trip, member["id"])
        if booking is None:
            return {"status": "none"}
        if booking["status"] == "going":
            return {"status": "going"}
        status = "offered" if booking["offer"] else "waiting"
        return {"status": status, "position": self._position(trip, booking)}

    # ------------------------------------------------------------------
    # Places, bookings and offers
    # ------------------------------------------------------------------

    def _reconcile(self, trip, now):
        """Move people up or offer places, as the rules say, for one trip."""
        if now >= self._starts(trip):
            return  # nobody joins a trip part-way
        self._expire_offers(trip, now)
        if now >= self._starts(trip) - timedelta(hours=self.config.late_window_hours):
            self._offer_to_all(trip, now)
        else:
            self._move_up_or_offer(trip, now)

    def _expire_offers(self, trip, now):
        for booking in trip["bookings"]:
            offer = booking["offer"]
            if offer and offer["kind"] == "claim" and parse_time(offer["expires"]) <= now:
                booking["offer"] = None
                booking["lapsed"] = True
        holder = self._claim_holder(trip)
        if holder is not None and self._free_seats(trip) < 1:
            holder["offer"] = None

    def _move_up_or_offer(self, trip, now):
        for booking in trip["bookings"]:
            if booking["offer"] and booking["offer"]["kind"] == "late":
                booking["offer"] = None
        while True:
            open_places = self._open_places(trip)
            if open_places < 1:
                return
            waiting = self._waiting(trip)
            if not waiting:
                return
            fitting = next((b for b in waiting if self._size(b) <= open_places), None)
            if fitting is not None:
                self._move_up(trip, fitting)
                continue
            if self._claim_holder(trip) is not None:
                return
            if all(b["lapsed"] for b in waiting):
                for booking in waiting:
                    booking["lapsed"] = False
            first = next(b for b in waiting if not b["lapsed"])
            until = now + timedelta(hours=self.config.claim_hours)
            first["offer"] = {"kind": "claim", "expires": format_time(until)}
            self._mail_offer(trip, first, f"The offer lasts until {_local_text(until, self.config.zone)}.")
            return

    def _offer_to_all(self, trip, now):
        """Inside the late window nobody is moved up. Free places are open to everyone waiting."""
        for booking in trip["bookings"]:
            if booking["offer"] and booking["offer"]["kind"] == "claim":
                booking["offer"] = {"kind": "late", "expires": None}
        free = self._free_seats(trip)
        for booking in self._waiting(trip):
            if free > 0 and booking["offer"] is None:
                booking["offer"] = {"kind": "late", "expires": None}
                self._mail_offer(trip, booking,
                                 "The place is open to the first person to accept it, until the trip starts.")
            elif free <= 0 and booking["offer"] is not None:
                booking["offer"] = None
                self._mail_member(trip, self._member(booking["member_id"]), "offer_gone")

    def _move_up(self, trip, booking):
        booking["status"] = "going"
        booking["offer"] = None
        booking["lapsed"] = False
        self._mail_member(trip, self._member(booking["member_id"]), "moved_up",
                          guest_line=self._guest_line(booking["guest_name"]))

    def _mail_offer(self, trip, booking, deadline):
        self._mail_member(trip, self._member(booking["member_id"]), "offer", deadline=deadline)

    def _check_empty_places(self, trip, now):
        """Once, a set number of hours before the start, tell the organisers about places still empty."""
        if trip["alerted"]:
            return
        if now < self._starts(trip) - timedelta(hours=self.config.empty_place_alert_hours):
            return
        trip["alerted"] = True
        free = self._open_places(trip)
        if free > 0 and now < self._starts(trip):
            waiting = len(self._waiting(trip))
            addresses = self._organiser_addresses(trip)
            for address in addresses:
                self._queue_mail(address, "empty_place",
                                 self._values(trip, free=free, waiting=waiting), addresses)

    def _send_reminders(self, trip, now):
        """One reminder per person with a place, once the reminder time has come."""
        if now >= self._starts(trip) or now < self._reminder_time(trip):
            return
        for booking in trip["bookings"]:
            if booking["status"] == "going" and not booking["reminded"]:
                booking["reminded"] = True
                self._mail_member(trip, self._member(booking["member_id"]), "reminder",
                                  guest_line=self._guest_line(booking["guest_name"]))

    def _reminder_time(self, trip):
        zone = self.config.zone
        day = self._starts(trip).astimezone(zone).date() - timedelta(days=self.config.reminder_days)
        local = datetime.combine(day, time(self.config.reminder_hour), tzinfo=zone)
        return local.astimezone(UTC)

    def _booking(self, trip, member_id):
        for booking in trip["bookings"]:
            if booking["member_id"] == member_id:
                return booking
        return None

    def _waiting(self, trip):
        return [b for b in trip["bookings"] if b["status"] == "waiting"]

    def _position(self, trip, booking):
        return self._waiting(trip).index(booking) + 1

    def _claim_holder(self, trip):
        for booking in trip["bookings"]:
            if booking["offer"] and booking["offer"]["kind"] == "claim":
                return booking
        return None

    @staticmethod
    def _size(booking):
        return 2 if booking["guest_name"] else 1

    def _going_seats(self, trip):
        return sum(self._size(b) for b in trip["bookings"] if b["status"] == "going")

    def _free_seats(self, trip):
        """Places with nobody in them. Can be negative after the places were cut."""
        return trip["places"] - self._going_seats(trip)

    def _open_places(self, trip):
        """Free places that nobody is holding an offer for."""
        return self._free_seats(trip) - (1 if self._claim_holder(trip) is not None else 0)

    def _started(self, trip, now):
        return now >= self._starts(trip)

    @staticmethod
    def _guest_line(guest_name):
        return f" Your guest, {guest_name}, has a place too." if guest_name else ""

    # ------------------------------------------------------------------
    # Mail
    # ------------------------------------------------------------------

    def _values(self, trip=None, member=None, **extra):
        values = {
            "club_name": self.config.club_name,
            "site_url": self.config.site_url,
            "name": member["name"] if member else "",
        }
        if trip is not None:
            values["title"] = trip["title"]
            values["when"] = _local_text(self._starts(trip), self.config.zone)
        values.update(extra)
        return values

    def _mail_member(self, trip, member, kind, **extra):
        self._queue_mail(member["email"], kind, self._values(trip, member, **extra),
                         self._organiser_addresses(trip))

    def _queue_mail(self, to, kind, values, reply_to):
        subject, body = self.mailer.render(kind, values)
        number = self.state["next_mail_id"]
        self.state["next_mail_id"] += 1
        self.state["pending_mail"].append({
            "id": number,
            "to": to,
            "subject": subject,
            "body": body,
            "kind": kind,
            "reply_to": list(reply_to),
        })

    def _login_reply_to(self):
        return [self.config.club_contact] if self.config.club_contact else []

    def _organiser_addresses(self, trip):
        """Where replies about a trip go: its contacts, or the club contact if there are none left."""
        addresses = []
        for contact_id in trip["contacts"]:
            member = self.state["members"].get(str(contact_id))
            if member is not None and member["active"]:
                addresses.append(member["email"])
        if not addresses and self.config.club_contact:
            addresses = [self.config.club_contact]
        return addresses

    def _send_pending_mail(self, now):
        """Hand queued mail to the sender. A failure keeps the message for the organisers to see."""
        pending = self.state["pending_mail"]
        while pending:
            message = pending[0]
            try:
                self.mailer.send(message)
            except Exception as error:  # the sender is a plug-in: any failure is kept, not raised
                self.state["mail_failures"].append(
                    {**message, "at": format_time(now), "error": str(error) or type(error).__name__})
            del pending[0]

    # ------------------------------------------------------------------
    # The log, export, and mail failures (organisers only)
    # ------------------------------------------------------------------

    def _log(self, actor, action, member_email, trip_id, now):
        self.state["log"].append({
            "at": format_time(now),
            "by": actor["email"],
            "action": action,
            "member": member_email,
            "trip_id": trip_id,
        })

    def read_log(self, actor):
        self._require_organiser(actor)
        return {"log": list(self.state["log"])}

    def mail_failures(self, actor):
        self._require_organiser(actor)
        return {"failures": list(self.state["mail_failures"])}

    def export(self, actor):
        self._require_organiser(actor)
        s = self.state
        return {
            "version": 1,
            "next_member_id": s["next_member_id"],
            "next_trip_id": s["next_trip_id"],
            "next_mail_id": s["next_mail_id"],
            "members": s["members"],
            "trips": s["trips"],
            "log": s["log"],
            "mail_failures": s["mail_failures"],
        }

    @staticmethod
    def _require_organiser(actor):
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can do this.")

    # ------------------------------------------------------------------
    # Small helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _starts(trip):
        return parse_time(trip["starts_at"])
