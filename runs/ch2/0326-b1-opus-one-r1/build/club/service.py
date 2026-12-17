"""The club's rules: members, logging in, trips, places and waiting lists.

Every public method runs inside a transaction opened by the HTTP layer, and
raises ApiError to refuse a call (the transaction is then rolled back).

How places work
---------------
* A booking is one member plus, optionally, one guest. A guest takes a place
  and always waits or goes together with their member.
* The waiting list is first come, first served (``queue_seq``).
* When a place frees up, more than ``late_window_hours`` before the trip, it
  goes automatically to the first person waiting who fits (someone with a
  guest who needs two places is skipped over but keeps their spot).
* Inside the late window, freed places are offered by email to everyone
  waiting who fits, and the first to accept (``POST /trips/{id}/accept``) gets
  it. Newcomers can't jump ahead of people waiting who could use the place.
* Nobody is ever thrown off a trip automatically, even when places are cut.
"""

import datetime as dt
import hashlib
import secrets

from .clock import format_time, parse_time, normalise_time
from .emails import normalise_email, looks_like_email

FORMER_MEMBER = "Former member"
MAX_TEXT = 200


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def bad_input(message):
    return ApiError(400, "invalid_input", message)


def not_found(message="Not found."):
    return ApiError(404, "not_found", message)


def not_allowed(message="Only an organiser can do that."):
    return ApiError(403, "not_allowed", message)


def hash_secret(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def short_name(name):
    """'Mary Jane O'Brien' -> 'Mary O.'; a single name is shown as it is."""
    parts = (name or "").split()
    if not parts:
        return FORMER_MEMBER
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."


def display_name(member):
    return FORMER_MEMBER if member["erased"] else member["name"]


def need(booking):
    """Places a booking takes: the member plus any guest."""
    return 2 if booking["guest_name"] else 1


# --- input checking ------------------------------------------------------------

def text_field(body, key, required=False, allow_blank=False):
    if key not in body or body[key] is None:
        if required:
            raise bad_input(f"{key} is required.")
        return None
    value = body[key]
    if not isinstance(value, str):
        raise bad_input(f"{key} must be text.")
    value = value.strip()
    if not value and not allow_blank:
        raise bad_input(f"{key} can't be blank.")
    if len(value) > MAX_TEXT:
        raise bad_input(f"{key} is too long (at most {MAX_TEXT} characters).")
    return value


def bool_field(body, key):
    if key not in body or body[key] is None:
        return None
    if not isinstance(body[key], bool):
        raise bad_input(f"{key} must be true or false.")
    return body[key]


def id_field(body, key):
    if key not in body or body[key] is None:
        return None
    value = body[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise bad_input(f"{key} must be a whole number.")
    return value


def email_field(body, key, required=False):
    value = text_field(body, key, required=required)
    if value is None:
        return None
    value = normalise_email(value)
    if not looks_like_email(value):
        raise bad_input(f"{key} is not an email address.")
    return value


class Club:
    def __init__(self, settings, conn, clock, mailer):
        self.settings = settings
        self.db = conn
        self.clock = clock
        self.mailer = mailer

    # --- small helpers -----------------------------------------------------------

    def now(self):
        return self.clock.now()

    def now_str(self):
        return format_time(self.now())

    def q(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def q1(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def log(self, by_id, action, member_id=None, trip_id=None, details=None):
        self.db.execute(
            "INSERT INTO log (at, by_id, action, member_id, trip_id, details) VALUES (?,?,?,?,?,?)",
            (self.now_str(), by_id, action, member_id, trip_id, details))

    def member(self, member_id):
        return self.q1("SELECT * FROM members WHERE id = ?", member_id)

    def active_organiser_count(self):
        return self.q1("SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1")[0]

    def club_contact(self):
        if self.settings.club_contact:
            return self.settings.club_contact
        if self.settings.organiser_email:
            return self.settings.organiser_email
        row = self.q1("SELECT email FROM members WHERE organiser = 1 AND active = 1 ORDER BY id LIMIT 1")
        return row["email"] if row else None

    # --- set-up -----------------------------------------------------------------

    def ensure_first_organiser(self):
        """On a brand-new club, ORGANISER_EMAIL becomes the first organiser."""
        email = self.settings.organiser_email
        if not email or self.q1("SELECT 1 FROM members WHERE email = ?", email):
            return
        name = email.split("@")[0]
        self.db.execute(
            "INSERT INTO members (email, name, phone, organiser, active, created_at) VALUES (?,?,?,?,?,?)",
            (email, name, "", 1, 1, self.now_str()))

    # --- logging in --------------------------------------------------------------

    def request_login(self, body):
        email = email_field(body, "email", required=True)
        if self.settings.auth != "link":
            return {}
        now = self.now()
        hour_ago = format_time(now - dt.timedelta(hours=1))
        self.db.execute("DELETE FROM login_requests WHERE at < ?", (format_time(now - dt.timedelta(days=1)),))
        recent = self.q1("SELECT COUNT(*) FROM login_requests WHERE email = ? AND at > ?", email, hour_ago)[0]
        if recent >= self.settings.login_links_per_hour:
            return {}  # same reply, so nobody can tell they've been throttled
        self.db.execute("INSERT INTO login_requests (email, at) VALUES (?, ?)", (email, format_time(now)))
        member = self.q1("SELECT * FROM members WHERE email = ? AND active = 1", email)
        if member is None:
            return {}  # same reply, so nobody can find out who's in the club
        token = secrets.token_urlsafe(32)
        expires = now + dt.timedelta(days=self.settings.login_link_days)
        self.db.execute("INSERT INTO login_tokens (token_hash, member_id, created_at, expires_at) VALUES (?,?,?,?)",
                        (hash_secret(token), member["id"], format_time(now), format_time(expires)))
        self.mailer.queue(self.db, email, "login",
                          {"name": member["name"], "link": f"{self.settings.login_url}?token={token}"})
        return {}

    def login(self, body):
        if self.settings.auth != "link":
            raise bad_input("Login links are switched off; log in through the national login.")
        token = text_field(body, "token", required=True)
        now = self.now_str()
        row = self.q1(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
            " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1", hash_secret(token), now)
        if row is None:
            raise ApiError(401, "invalid_token", "This login link has expired or doesn't work. Ask for a new one.")
        session = secrets.token_urlsafe(32)
        expires = self.now() + dt.timedelta(days=self.settings.session_days)
        self.db.execute("INSERT INTO sessions (session_hash, member_id, created_at, expires_at) VALUES (?,?,?,?)",
                        (hash_secret(session), row["id"], now, format_time(expires)))
        return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}

    def member_for_session(self, session):
        return self.q1(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
            " WHERE s.session_hash = ? AND s.expires_at > ? AND m.active = 1",
            hash_secret(session), self.now_str())

    def member_for_email(self, email):
        return self.q1("SELECT * FROM members WHERE email = ? AND active = 1", normalise_email(email))

    def logout(self, session):
        if session:
            self.db.execute("DELETE FROM sessions WHERE session_hash = ?", (hash_secret(session),))
        return {}

    def logout_all(self, caller):
        self.db.execute("DELETE FROM sessions WHERE member_id = ?", (caller["id"],))
        return {}

    # --- members -----------------------------------------------------------------

    def member_view(self, m, full=True):
        view = {"id": m["id"], "name": display_name(m), "email": m["email"], "phone": m["phone"],
                "organiser": bool(m["organiser"])}
        if full:
            view["active"] = bool(m["active"])
        return view

    def list_members(self):
        return {"members": [self.member_view(m) for m in self.q("SELECT * FROM members ORDER BY id")]}

    def me(self, caller):
        return self.member_view(caller, full=False)

    def add_member(self, actor, body):
        email = email_field(body, "email", required=True)
        name = text_field(body, "name", required=True)
        phone = text_field(body, "phone", allow_blank=True) or ""
        organiser = bool_field(body, "organiser") or False
        existing = self.q1("SELECT * FROM members WHERE email = ?", email)
        if existing is not None and existing["active"]:
            raise ApiError(409, "email_taken", "A member with that email address already exists.")
        if existing is not None:
            # Bringing back a switched-off member keeps their history; old
            # bookings are not restored and they need a new login link.
            self.db.execute("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
                            (name, phone, int(organiser), existing["id"]))
            member_id = existing["id"]
            self.log(actor["id"], "member_added", member_id, details="switched back on")
        else:
            cur = self.db.execute(
                "INSERT INTO members (email, name, phone, organiser, active, created_at) VALUES (?,?,?,?,1,?)",
                (email, name, phone, int(organiser), self.now_str()))
            member_id = cur.lastrowid
            self.log(actor["id"], "member_added", member_id, details="organiser" if organiser else None)
        return {"id": member_id}

    def update_me(self, caller, body):
        if "email" in body or "organiser" in body:
            raise not_allowed("Only an organiser can change an email address or who is an organiser.")
        name = text_field(body, "name")
        phone = text_field(body, "phone", allow_blank=True)
        self._update_member_fields(caller, caller, name, phone, None, None)
        return {}

    def update_member(self, actor, member_id, body):
        m = self.member(member_id)
        if m is None or m["erased"]:
            raise not_found("No such member.")
        name = text_field(body, "name")
        phone = text_field(body, "phone", allow_blank=True)
        email = email_field(body, "email")
        organiser = bool_field(body, "organiser")
        if email is not None and email != m["email"]:
            if self.q1("SELECT 1 FROM members WHERE email = ? AND id != ?", email, m["id"]):
                raise ApiError(409, "email_taken", "Another member already has that email address.")
        if organiser is False and m["organiser"] and m["active"] and self.active_organiser_count() <= 1:
            raise ApiError(409, "last_organiser", "The club must always have at least one organiser.")
        self._update_member_fields(actor, m, name, phone, email, organiser)
        return {}

    def _update_member_fields(self, actor, m, name, phone, email, organiser):
        changes = {}
        for field, value in (("name", name), ("phone", phone), ("email", email)):
            if value is not None and value != m[field]:
                changes[field] = value
        if organiser is not None and int(organiser) != m["organiser"]:
            changes["organiser"] = int(organiser)
        if not changes:
            return
        sets = ", ".join(f"{k} = ?" for k in changes)
        self.db.execute(f"UPDATE members SET {sets} WHERE id = ?", (*changes.values(), m["id"]))
        if changes.get("organiser") == 0:
            self.db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (m["id"],))
        if changes.get("email"):
            # Links sent to the old address must not keep working.
            self.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (m["id"],))
        what = ", ".join(f"{k} -> {'organiser' if v else 'member'}" if k == "organiser" else k
                         for k, v in changes.items())
        self.log(actor["id"], "member_changed", m["id"], details=what)

    def switch_off(self, actor, member_id):
        m = self.member(member_id)
        if m is None:
            raise not_found("No such member.")
        if not m["active"]:
            return {}
        if m["organiser"] and self.active_organiser_count() <= 1:
            raise ApiError(409, "last_organiser", "The club must always have at least one organiser.")
        self.db.execute("UPDATE members SET active = 0 WHERE id = ?", (m["id"],))
        self.db.execute("DELETE FROM sessions WHERE member_id = ?", (m["id"],))
        self.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (m["id"],))
        self.db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (m["id"],))
        self.log(actor["id"], "member_switched_off", m["id"])
        # Free their places on trips still to come. They get no email.
        now = self.now_str()
        for b in self.q("SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id"
                        " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?", m["id"], now):
            trip = self.trip_row(b["trip_id"])
            self._remove_booking(actor, trip, m, b, email_member=False, details="member switched off")
        return {}

    def erase(self, actor, member_id):
        m = self.member(member_id)
        if m is None:
            raise not_found("No such member.")
        if m["erased"]:
            return {}
        self.switch_off(actor, member_id)
        self.db.execute("UPDATE members SET name = NULL, email = NULL, phone = NULL, erased = 1 WHERE id = ?",
                        (m["id"],))
        self.db.execute("UPDATE bookings SET guest_name = CASE WHEN guest_name IS NULL THEN NULL ELSE 'Guest' END"
                        " WHERE member_id = ?", (m["id"],))
        self.log(actor["id"], "member_erased", m["id"])
        return {}

    # --- trips: reading ------------------------------------------------------------

    def trip_row(self, trip_id):
        trip = self.q1("SELECT * FROM trips WHERE id = ?", trip_id)
        if trip is None:
            raise not_found("No such trip.")
        return trip

    def bookings(self, trip_id):
        """Going first, then the waiting list in order; each row includes the member."""
        return self.q(
            "SELECT b.*, m.name, m.phone, m.email, m.erased, m.active FROM bookings b"
            " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ?"
            " ORDER BY b.status = 'waiting', b.queue_seq", trip_id)

    def booking(self, trip_id, member_id):
        return self.q1("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)

    def places_taken(self, trip_id):
        return self.q1("SELECT COALESCE(SUM(CASE WHEN guest_name IS NULL THEN 1 ELSE 2 END), 0)"
                       " FROM bookings WHERE trip_id = ? AND status = 'going'", trip_id)[0]

    def free_places(self, trip):
        return trip["places"] - self.places_taken(trip["id"])  # negative if over-full

    def waiting(self, trip_id):
        return self.q("SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY queue_seq",
                      trip_id)

    def waiters_who_fit(self, trip, free):
        return [b for b in self.waiting(trip["id"]) if need(b) <= free]

    def started(self, trip):
        return self.now_str() >= trip["starts_at"]

    def in_late_window(self, trip):
        window_opens = parse_time(trip["starts_at"]) - dt.timedelta(hours=self.settings.late_window_hours)
        return self.now() >= window_opens

    def contacts(self, trip_id):
        return self.q("SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id"
                      " WHERE c.trip_id = ? ORDER BY c.position", trip_id)

    def reply_to(self, trip):
        emails = [c["email"] for c in self.contacts(trip["id"]) if c["active"] and c["email"]]
        if emails:
            return emails
        contact = self.club_contact()
        return [contact] if contact else []

    def my_status(self, trip, member_id):
        b = self.booking(trip["id"], member_id)
        if b is None:
            return {"status": "none"}
        if b["status"] == "going":
            return {"status": "going"}
        position = [w["member_id"] for w in self.waiting(trip["id"])].index(member_id) + 1
        offered = (not trip["cancelled"] and not self.started(trip) and self.in_late_window(trip)
                   and need(b) <= self.free_places(trip))
        return {"status": "offered" if offered else "waiting", "position": position}

    def trip_view(self, trip, caller, detail):
        rows = self.bookings(trip["id"])
        going = [b for b in rows if b["status"] == "going"]
        waiting = [b for b in rows if b["status"] == "waiting"]
        view = {
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "places": trip["places"],
            "places_taken": sum(need(b) for b in going),
            "cancelled": bool(trip["cancelled"]),
            "contacts": [{"member_id": c["id"], "name": display_name(c)} for c in self.contacts(trip["id"])],
            "me": self.my_status(trip, caller["id"]),
        }
        if caller["organiser"]:
            view["waiting_count"] = sum(need(b) for b in waiting)
            if detail:
                def person(b):
                    return {"member_id": b["member_id"], "name": display_name(b), "phone": b["phone"],
                            "guest_name": b["guest_name"]}
                view["going"] = [person(b) for b in going]
                view["waiting"] = [person(b) for b in waiting]
        elif detail and view["me"]["status"] == "going":
            # Members with a place see who else is going, by short name only.
            view["going"] = [{"name": short_name(display_name(b)) + (" + guest" if b["guest_name"] else "")}
                             for b in going]
        return view

    def list_trips(self, caller, past):
        if past:
            trips = self.q("SELECT * FROM trips ORDER BY starts_at, id")
        else:
            trips = self.q("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", self.now_str())
        return {"trips": [self.trip_view(t, caller, detail=False) for t in trips]}

    def get_trip(self, caller, trip_id):
        return self.trip_view(self.trip_row(trip_id), caller, detail=True)

    # --- trips: organising -----------------------------------------------------------

    def _future_time(self, body):
        try:
            starts_at = normalise_time(body["starts_at"])
        except (ValueError, TypeError):
            raise bad_input("starts_at must be a date and time such as 2027-05-01T08:00:00Z.")
        if starts_at <= self.now_str():
            raise bad_input("starts_at must be in the future.")
        return starts_at

    def _places(self, body):
        places = body["places"]
        if isinstance(places, bool) or not isinstance(places, int) or places < 1:
            raise bad_input("places must be a whole number of at least 1.")
        return places

    def _contact_ids(self, body):
        ids = body["contacts"]
        if not isinstance(ids, list) or any(isinstance(i, bool) or not isinstance(i, int) for i in ids):
            raise bad_input("contacts must be a list of member ids.")
        result = []
        for i in ids:
            m = self.member(i)
            if m is None or not m["active"] or not m["organiser"]:
                raise bad_input(f"Member {i} is not an organiser, so can't be a trip contact.")
            if i not in result:
                result.append(i)
        return result

    def _set_contacts(self, trip_id, ids):
        self.db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
        for pos, member_id in enumerate(ids):
            self.db.execute("INSERT INTO trip_contacts (trip_id, member_id, position) VALUES (?,?,?)",
                            (trip_id, member_id, pos))

    def create_trip(self, actor, body):
        title = text_field(body, "title", required=True)
        for key in ("starts_at", "places"):
            if key not in body:
                raise bad_input(f"{key} is required.")
        starts_at = self._future_time(body)
        places = self._places(body)
        contacts = self._contact_ids(body) if "contacts" in body else [actor["id"]]
        cur = self.db.execute(
            "INSERT INTO trips (title, starts_at, places, cancelled, created_by, created_at) VALUES (?,?,?,0,?,?)",
            (title, starts_at, places, actor["id"], self.now_str()))
        self._set_contacts(cur.lastrowid, contacts)
        self.log(actor["id"], "trip_created", trip_id=cur.lastrowid,
                 details=f"{title}, {starts_at}, {places} places")
        return {"id": cur.lastrowid}

    def _check_editable(self, trip):
        if trip["cancelled"]:
            raise ApiError(409, "trip_cancelled", "This trip has been cancelled.")
        if self.started(trip):
            raise ApiError(409, "trip_started", "This trip has already started.")

    def update_trip(self, actor, trip_id, body):
        trip = self.trip_row(trip_id)
        self._check_editable(trip)
        title = text_field(body, "title")
        starts_at = self._future_time(body) if body.get("starts_at") is not None else None
        places = self._places(body) if body.get("places") is not None else None
        contacts = self._contact_ids(body) if body.get("contacts") is not None else None

        changed = []
        if title is not None and title != trip["title"]:
            self.db.execute("UPDATE trips SET title = ? WHERE id = ?", (title, trip_id))
            changed.append(f"title -> {title}")  # no email for a new title
        if contacts is not None:
            self._set_contacts(trip_id, contacts)
            changed.append("contacts -> " + ", ".join(map(str, contacts)))
        if starts_at is not None and starts_at != trip["starts_at"]:
            self.db.execute("UPDATE trips SET starts_at = ? WHERE id = ?", (starts_at, trip_id))
            changed.append(f"starts_at {trip['starts_at']} -> {starts_at}")
        if places is not None and places != trip["places"]:
            self.db.execute("UPDATE trips SET places = ? WHERE id = ?", (places, trip_id))
            changed.append(f"places {trip['places']} -> {places}")
        if not changed:
            return {}
        self.log(actor["id"], "trip_changed", trip_id=trip_id, details="; ".join(changed))

        new = self.trip_row(trip_id)
        if starts_at is not None and starts_at != trip["starts_at"]:
            # Everyone keeps their place or spot; they hear the new time. A
            # fresh reminder follows for the new time (see queue_due_reminders).
            for b in self.bookings(trip_id):
                self.mailer.queue(self.db, b["email"], "time_changed",
                                  {"name": b["name"], "status": self.status_text(b)},
                                  trip=new, reply_to=self.reply_to(new))
        if places is not None and places > trip["places"]:
            self.fill_places(actor, new, offer=True)
        else:
            # A later start may move the trip out of the late window.
            self.fill_places(actor, new, offer=False)
        return {}

    def cancel_trip(self, actor, trip_id):
        trip = self.trip_row(trip_id)
        if trip["cancelled"]:
            return {}
        if self.started(trip):
            raise ApiError(409, "trip_started", "This trip has already started, so it can't be cancelled.")
        self.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
        self.log(actor["id"], "trip_cancelled", trip_id=trip_id)
        trip = self.trip_row(trip_id)
        for b in self.bookings(trip_id):
            self.mailer.queue(self.db, b["email"], "cancelled", {"name": b["name"]},
                              trip=trip, reply_to=self.reply_to(trip))
        return {}

    # --- places --------------------------------------------------------------------

    def status_text(self, b):
        guest = b["guest_name"]
        if b["status"] == "going":
            return f"you and your guest {guest} have places" if guest else "you have a place"
        return f"you and your guest {guest} are on the waiting list" if guest else "you are on the waiting list"

    def _target(self, caller, body):
        """Who a sign-up/drop-out is for: the caller, or (organisers only) member_id."""
        member_id = id_field(body, "member_id")
        if member_id is None or member_id == caller["id"]:
            return caller
        if not caller["organiser"]:
            raise not_allowed("Only an organiser can do this for another member.")
        m = self.member(member_id)
        if m is None or not m["active"]:
            raise not_found("No such member.")
        return m

    def _check_open(self, trip):
        if trip["cancelled"]:
            raise ApiError(409, "trip_cancelled", "This trip has been cancelled.")
        if self.started(trip):
            raise ApiError(409, "trip_started", "This trip has already started, so bookings can't be changed.")

    def _tell_member(self, member, kind, trip, booking=None, **values):
        values.setdefault("name", member["name"])
        if booking is not None:
            values.setdefault("status", self.status_text(booking))
            values.setdefault("guest_name", booking["guest_name"] or "")
        not_after = trip["starts_at"] if kind in ("reminder", "offer") else None
        self.mailer.queue(self.db, member["email"], kind, values, trip=trip,
                          reply_to=self.reply_to(trip), not_after=not_after)

    def _tell_contacts(self, trip, member, what):
        """In the late window, a trip's contacts hear about changes to who's going."""
        if not self.in_late_window(trip):
            return
        contacts = [c for c in self.contacts(trip["id"]) if c["active"] and c["email"]]
        recipients = [(c["email"], c["name"]) for c in contacts]
        if not recipients and self.club_contact():
            recipients = [(self.club_contact(), "organiser")]
        for email, name in recipients:
            self.mailer.queue(self.db, email, "contact_notice",
                              {"name": name, "member_name": display_name(member), "status": what},
                              trip=trip, reply_to=self.reply_to(trip))

    def _guest_name(self, body):
        guest = text_field(body, "guest_name")
        if guest is not None and self.settings.guest_limit < 1:
            raise ApiError(409, "guest_limit", "Guests can't be brought on trips.")
        return guest

    def signup(self, caller, trip_id, body):
        trip = self.trip_row(trip_id)
        member = self._target(caller, body)
        guest = self._guest_name(body)
        self._check_open(trip)
        b = self.booking(trip_id, member["id"])
        if b is not None:
            if guest is not None and guest != b["guest_name"]:
                self._add_guest(caller, trip, member, b, guest)
            return self.my_status(trip, member["id"])

        needed = 2 if guest else 1
        free = self.free_places(trip)
        # A newcomer takes a free place only if nobody waiting could use it.
        status = "going" if free >= needed and not self.waiters_who_fit(trip, free) else "waiting"
        seq = self.q1("SELECT COALESCE(MAX(queue_seq), 0) + 1 FROM bookings WHERE trip_id = ?", trip_id)[0]
        self.db.execute("INSERT INTO bookings (trip_id, member_id, status, guest_name, queue_seq, joined_at)"
                        " VALUES (?,?,?,?,?,?)", (trip_id, member["id"], status, guest, seq, self.now_str()))
        details = ("place" if status == "going" else "waiting list") + (f", guest {guest}" if guest else "")
        self.log(caller["id"], "signup", member["id"], trip_id, details)
        b = self.booking(trip_id, member["id"])
        mine = self.my_status(trip, member["id"])
        if status == "going":
            self._tell_member(member, "signup", trip, b)
            self._tell_contacts(trip, member, "has signed up and taken a place")
        else:
            self._tell_member(member, "waiting", trip, b, position=mine["position"])
            if mine["status"] == "offered":
                self._tell_member(member, "offer", trip, b)
        self.queue_due_reminders(trip_id)
        return {"status": "going"} if status == "going" else {"status": "waiting", "position": mine["position"]}

    def _add_guest(self, caller, trip, member, b, guest):
        if b["guest_name"] is None and b["status"] == "going":
            free = self.free_places(trip)
            if free < 1 or self.waiters_who_fit(trip, free):
                raise ApiError(409, "trip_full",
                               "There's no free place for a guest on this trip. Your own booking is unchanged.")
        self.db.execute("UPDATE bookings SET guest_name = ? WHERE trip_id = ? AND member_id = ?",
                        (guest, trip["id"], member["id"]))
        self.log(caller["id"], "guest_added", member["id"], trip["id"], guest)
        b = self.booking(trip["id"], member["id"])
        self._tell_member(member, "guest", trip, b,
                          status=f"your guest {guest} is booked with you ({self.status_text(b)})")
        if b["status"] == "going":
            self._tell_contacts(trip, member, f"has added a guest ({guest})")

    def remove_guest(self, caller, trip_id, body):
        trip = self.trip_row(trip_id)
        member = self._target(caller, body)
        self._check_open(trip)
        b = self.booking(trip_id, member["id"])
        if b is None or b["guest_name"] is None:
            return self.my_status(trip, member["id"])
        guest = b["guest_name"]
        self.db.execute("UPDATE bookings SET guest_name = NULL WHERE trip_id = ? AND member_id = ?",
                        (trip_id, member["id"]))
        self.log(caller["id"], "guest_removed", member["id"], trip_id, guest)
        b = self.booking(trip_id, member["id"])
        self._tell_member(member, "guest", trip, b,
                          status=f"your guest {guest} has been removed, and {self.status_text(b)}")
        if b["status"] == "going":
            self._tell_contacts(trip, member, f"has removed their guest ({guest})")
            self.fill_places(caller, trip, offer=True)
        else:
            self.fill_places(caller, trip, offer=False)  # they may now fit a free place
        self.queue_due_reminders(trip_id)
        return self.my_status(trip, member["id"])

    def dropout(self, caller, trip_id, body):
        trip = self.trip_row(trip_id)
        member = self._target(caller, body)
        self._check_open(trip)
        b = self.booking(trip_id, member["id"])
        if b is None:
            return {"status": "none"}  # a second click is not an error
        self._remove_booking(caller, trip, member, b, email_member=True)
        self.queue_due_reminders(trip_id)
        return {"status": "none"}

    def _remove_booking(self, actor, trip, member, b, email_member, details=None):
        self.db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", (trip["id"], member["id"]))
        self.log(actor["id"], "dropout", member["id"], trip["id"],
                 details or ("had a place" if b["status"] == "going" else "was waiting"))
        if email_member:
            self._tell_member(member, "dropout", trip, b,
                              status="You no longer have a place or a waiting-list spot")
        if b["status"] == "going":
            self._tell_contacts(trip, member, "has dropped out")
            self.fill_places(actor, trip, offer=True)

    def accept(self, caller, trip_id, body):
        trip = self.trip_row(trip_id)
        member = self._target(caller, body)
        self._check_open(trip)
        b = self.booking(trip_id, member["id"])
        if b is None or b["status"] == "going":
            return self.my_status(trip, member["id"])
        if need(b) > self.free_places(trip):
            raise ApiError(409, "place_gone",
                           "Sorry, that place has already gone. You're still on the waiting list.")
        self.db.execute("UPDATE bookings SET status = 'going' WHERE trip_id = ? AND member_id = ?",
                        (trip_id, member["id"]))
        self.log(caller["id"], "accept", member["id"], trip_id)
        b = self.booking(trip_id, member["id"])
        self._tell_member(member, "promoted", trip, b)
        self._tell_contacts(trip, member, "has accepted a freed place")
        self.queue_due_reminders(trip_id)
        return {"status": "going"}

    def fill_places(self, actor, trip, offer):
        """Pass free places on to people waiting.

        Before the late window, the first people waiting who fit get places
        automatically. Inside it, if ``offer`` is set, everyone waiting who
        fits is emailed an offer and the first to accept gets the place.
        """
        trip = self.trip_row(trip["id"])
        if trip["cancelled"] or self.started(trip):
            return
        free = self.free_places(trip)
        if free <= 0:
            return
        if self.in_late_window(trip):
            if offer:
                for w in self.waiters_who_fit(trip, free):
                    self._tell_member(self.member(w["member_id"]), "offer", trip, w)
            return
        for w in self.waiting(trip["id"]):
            if need(w) > free:
                continue  # skipped this time, but keeps their place in the queue
            self.db.execute("UPDATE bookings SET status = 'going' WHERE trip_id = ? AND member_id = ?",
                            (trip["id"], w["member_id"]))
            self.log(None, "promoted", w["member_id"], trip["id"])
            promoted = self.booking(trip["id"], w["member_id"])
            self._tell_member(self.member(w["member_id"]), "promoted", trip, promoted)
            free -= need(w)
            if free <= 0:
                break
        self.queue_due_reminders(trip["id"])

    # --- reminders -------------------------------------------------------------------

    def reminder_due(self, trip):
        tz = self.settings.tz
        local_start = parse_time(trip["starts_at"]).astimezone(tz)
        day = local_start.date() - dt.timedelta(days=self.settings.reminder_days)
        local_due = dt.datetime.combine(day, dt.time(self.settings.reminder_hour), tzinfo=tz)
        return local_due.astimezone(dt.timezone.utc)

    def queue_due_reminders(self, trip_id=None):
        """Queue every reminder that is due and not yet sent: once per member per start time."""
        now = self.now()
        sql = "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?"
        args = [format_time(now)]
        if trip_id is not None:
            sql += " AND id = ?"
            args.append(trip_id)
        for trip in self.q(sql, *args):
            if self.reminder_due(trip) > now:
                continue
            for b in self.q(
                    "SELECT b.*, m.name, m.email, m.active FROM bookings b JOIN members m ON m.id = b.member_id"
                    " WHERE b.trip_id = ? AND b.status = 'going' AND m.active = 1 AND NOT EXISTS ("
                    "  SELECT 1 FROM reminders_sent r WHERE r.trip_id = b.trip_id"
                    "  AND r.member_id = b.member_id AND r.starts_at = ?)", trip["id"], trip["starts_at"]):
                self._tell_member(b, "reminder", trip, b)
                self.db.execute("INSERT INTO reminders_sent (trip_id, member_id, starts_at, sent_at)"
                                " VALUES (?,?,?,?)", (trip["id"], b["member_id"], trip["starts_at"], format_time(now)))

    # --- the organisers' record ---------------------------------------------------------

    def _email_or_name(self, member_id):
        if member_id is None:
            return None
        m = self.member(member_id)
        if m is None:
            return None
        return FORMER_MEMBER if m["erased"] else m["email"]

    def log_view(self, row):
        return {"at": row["at"], "by": self._email_or_name(row["by_id"]), "action": row["action"],
                "member": self._email_or_name(row["member_id"]), "trip_id": row["trip_id"],
                "details": row["details"]}

    def read_log(self, query):
        sql, args = "SELECT * FROM log", []
        if query.get("trip_id", "").isdigit():
            sql += " WHERE trip_id = ?"
            args.append(int(query["trip_id"]))
        return {"log": [self.log_view(r) for r in self.q(sql + " ORDER BY id", *args)]}
