"""The club's rules: members, logging in, trips, places and the waiting list.

Everything here works on a `Transaction` from the store and knows nothing
about HTTP. A refused request raises `ApiError`, which the HTTP layer turns
into a 4xx reply.

Decisions made where the request was silent (see README.md for the full list):

* A trip's going list and waiting list are lists of member ids, in the order
  people joined. Whenever a place frees up, the first person waiting gets it.
* Sign-ups and drop-outs close when the trip starts. Cancelled trips stay
  visible (with "status": "cancelled") but can't be changed.
* If an organiser lowers `places` below the number going, the people who
  signed up most recently lose their place and go to the *front* of the
  waiting list, in their original order, and are emailed.
* Reminders go to everyone with a place 24 hours before the trip. Anyone who
  gets a place after that point (but before the start) is reminded at once.
* Deleting a member removes their personal data and their places; anyone
  waiting behind them moves up.
"""

import hashlib
import re
import secrets
from datetime import timedelta

from .clock import format_time, parse_time

LOGIN_LINK = "https://club.example/login?token={token}"
LOGIN_TOKEN_LIFETIME = timedelta(hours=24)
REMINDER_BEFORE = timedelta(hours=24)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def _when(trip):
    """Human-friendly start time for emails."""
    return parse_time(trip["starts_at"]).strftime("%A %d %B %Y at %H:%M UTC")


# --------------------------------------------------------------------------
# Input checking

def _require_object(body):
    if not isinstance(body, dict):
        raise ApiError(400, "the request body must be a JSON object")
    return body


def _text(body, field, required=True):
    value = body.get(field)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise ApiError(400, f"'{field}' must be a non-empty string")
    return value.strip()


def _email(body):
    value = _text(body, "email").lower()
    if not EMAIL_RE.match(value):
        raise ApiError(400, "'email' is not a valid email address")
    return value


def _places(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ApiError(400, "'places' must be a whole number of at least 1")
    return value


def _start_time(value, now):
    try:
        when = parse_time(value)
    except (ValueError, TypeError):
        raise ApiError(400, "'starts_at' must be an ISO 8601 time, e.g. 2027-05-01T08:00:00Z")
    if when <= now:
        raise ApiError(400, "'starts_at' must be in the future")
    return format_time(when)


# --------------------------------------------------------------------------
# Setup

def ensure_first_organiser(tx, email, now):
    """Create the club's first organiser on a fresh data directory."""
    email = (email or "").strip().lower()
    if not email:
        return
    if any(m["email"] == email for m in tx.state["members"].values()):
        return
    member_id = tx.new_id("member")
    tx.state["members"][str(member_id)] = {
        "id": member_id,
        "email": email,
        "name": "Organiser",
        "phone": "",
        "organiser": True,
        "created_at": format_time(now),
    }


# --------------------------------------------------------------------------
# Logging in

def _member_by_email(tx, email):
    for member in tx.state["members"].values():
        if member["email"] == email:
            return member
    return None


def request_login(tx, body, now):
    """Email a single-use login link.

    Always succeeds for a well-formed address, so the reply never reveals who
    is or isn't a member; unknown addresses simply get no email.
    """
    email = _email(_require_object(body))
    member = _member_by_email(tx, email)
    if member is None:
        return {}
    _drop_expired_tokens(tx, now)
    token = secrets.token_urlsafe(32)
    tx.state["login_tokens"][_hash(token)] = {
        "member_id": member["id"],
        "expires_at": format_time(now + LOGIN_TOKEN_LIFETIME),
    }
    link = LOGIN_LINK.format(token=token)
    tx.send(
        member["email"],
        "Your login link for the walking club",
        f"Hello {member['name']},\n\n"
        f"Use this link to log in:\n\n{link}\n\n"
        f"It works once and expires in 24 hours. If you didn't ask for it, "
        f"you can ignore this email.\n",
        "login",
    )
    return {}


def _drop_expired_tokens(tx, now):
    tokens = tx.state["login_tokens"]
    for key in [k for k, t in tokens.items() if parse_time(t["expires_at"]) <= now]:
        del tokens[key]


def login(tx, body, now):
    body = _require_object(body)
    token = body.get("token")
    if not isinstance(token, str) or not token:
        raise ApiError(400, "'token' is required")
    entry = tx.state["login_tokens"].pop(_hash(token), None)
    if entry is None or parse_time(entry["expires_at"]) <= now:
        raise ApiError(401, "this login link is invalid, already used or expired")
    member = tx.state["members"].get(str(entry["member_id"]))
    if member is None:
        raise ApiError(401, "this login link is invalid, already used or expired")
    session = secrets.token_urlsafe(32)
    tx.state["sessions"][_hash(session)] = {
        "member_id": member["id"],
        "created_at": format_time(now),
    }
    return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}


def logout(tx, session):
    tx.state["sessions"].pop(_hash(session), None)
    return {}


def authenticate(tx, session):
    """Return the member a session belongs to, or raise 401."""
    entry = tx.state["sessions"].get(_hash(session)) if session else None
    member = tx.state["members"].get(str(entry["member_id"])) if entry else None
    if member is None:
        raise ApiError(401, "please log in")
    return member


def _require_organiser(actor):
    if not actor["organiser"]:
        raise ApiError(403, "only organisers can do this")


# --------------------------------------------------------------------------
# Members

def _public_member(member):
    return {
        "id": member["id"],
        "email": member["email"],
        "name": member["name"],
        "phone": member["phone"],
        "organiser": member["organiser"],
    }


def _get_member(tx, member_id):
    member = tx.state["members"].get(str(member_id))
    if member is None:
        raise ApiError(404, "no such member")
    return member


def list_members(tx, actor):
    _require_organiser(actor)
    members = sorted(tx.state["members"].values(), key=lambda m: m["name"].lower())
    return {"members": [_public_member(m) for m in members]}


def get_member(tx, actor, member_id):
    if actor["id"] != member_id:
        _require_organiser(actor)
    return _public_member(_get_member(tx, member_id))


def add_member(tx, actor, body, now):
    _require_organiser(actor)
    body = _require_object(body)
    email = _email(body)
    name = _text(body, "name")
    phone = _text(body, "phone", required=False)
    organiser = body.get("organiser", False)
    if not isinstance(organiser, bool):
        raise ApiError(400, "'organiser' must be true or false")
    if _member_by_email(tx, email) is not None:
        raise ApiError(409, "there is already a member with that email address")
    member_id = tx.new_id("member")
    tx.state["members"][str(member_id)] = {
        "id": member_id,
        "email": email,
        "name": name,
        "phone": phone,
        "organiser": organiser,
        "created_at": format_time(now),
    }
    tx.send(
        email,
        "Welcome to the walking club",
        f"Hello {name},\n\nYou've been added to the walking club's trip sign-up. "
        f"To log in, ask for a login link with this email address and we'll "
        f"email it to you.\n",
        "welcome",
    )
    return {"id": member_id}


def delete_member(tx, actor, member_id, now):
    _require_organiser(actor)
    member = _get_member(tx, member_id)
    if member["organiser"]:
        organisers = [m for m in tx.state["members"].values() if m["organiser"]]
        if len(organisers) == 1:
            raise ApiError(409, "can't delete the club's last organiser")
    for trip in tx.state["trips"].values():
        was_going = member_id in trip["going"]
        _remove_from_lists(trip, member_id)
        if member_id in trip["reminded"]:
            trip["reminded"].remove(member_id)
        if was_going and _is_open(trip, now):
            _fill_places(tx, trip, now)
    del tx.state["members"][str(member_id)]
    sessions = tx.state["sessions"]
    for key in [k for k, s in sessions.items() if s["member_id"] == member_id]:
        del sessions[key]
    tokens = tx.state["login_tokens"]
    for key in [k for k, t in tokens.items() if t["member_id"] == member_id]:
        del tokens[key]
    return {}


# --------------------------------------------------------------------------
# Trips: helpers

def _get_trip(tx, trip_id):
    trip = tx.state["trips"].get(str(trip_id))
    if trip is None:
        raise ApiError(404, "no such trip")
    return trip


def _has_started(trip, now):
    return parse_time(trip["starts_at"]) <= now


def _is_open(trip, now):
    """Can people still sign up, drop out, and be moved up from the waiting list?"""
    return not trip["cancelled"] and not _has_started(trip, now)


def _status(trip, now):
    if trip["cancelled"]:
        return "cancelled"
    if _has_started(trip, now):
        return "started"
    return "open"


def _remove_from_lists(trip, member_id):
    if member_id in trip["going"]:
        trip["going"].remove(member_id)
    if member_id in trip["waiting"]:
        trip["waiting"].remove(member_id)


def _fill_places(tx, trip, now):
    """Give free places to the people at the front of the waiting list."""
    while trip["waiting"] and len(trip["going"]) < trip["places"]:
        member_id = trip["waiting"].pop(0)
        trip["going"].append(member_id)
        member = tx.state["members"][str(member_id)]
        tx.send(
            member["email"],
            f"You have a place on {trip['title']}",
            f"Hello {member['name']},\n\nA place has come up on {trip['title']} "
            f"({_when(trip)}) and it's yours. If you can no longer come, please "
            f"drop out so the next person can have it.\n",
            "place_offered",
        )
        # Someone given a place inside the reminder window is reminded straight
        # away by the scheduler; nothing extra is needed here.


def _trim_places(tx, trip):
    """After places shrink, move the most recent sign-ups to the front of the queue."""
    bumped = []
    while len(trip["going"]) > trip["places"]:
        bumped.insert(0, trip["going"].pop())
    trip["waiting"][:0] = bumped
    for position, member_id in enumerate(bumped, start=1):
        member = tx.state["members"][str(member_id)]
        tx.send(
            member["email"],
            f"Fewer places on {trip['title']}",
            f"Hello {member['name']},\n\nThe number of places on {trip['title']} "
            f"({_when(trip)}) has been reduced, and as one of the most recent "
            f"to sign up you've lost your place. You're number {position} on "
            f"the waiting list and will be emailed if a place comes up.\n",
            "place_lost",
        )


def _notify_everyone(tx, trip, subject, body, kind):
    for member_id in trip["going"] + trip["waiting"]:
        member = tx.state["members"][str(member_id)]
        tx.send(member["email"], subject, f"Hello {member['name']},\n\n{body}", kind)


def _people(tx, member_ids):
    result = []
    for member_id in member_ids:
        member = tx.state["members"][str(member_id)]
        result.append({"member_id": member_id, "name": member["name"], "phone": member["phone"]})
    return result


def _trip_view(tx, trip, actor, now):
    view = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": len(trip["going"]),
        "waiting_count": len(trip["waiting"]),
        "status": _status(trip, now),
    }
    if actor["id"] in trip["going"]:
        view["my_status"] = "going"
    elif actor["id"] in trip["waiting"]:
        view["my_status"] = "waiting"
        view["my_position"] = trip["waiting"].index(actor["id"]) + 1
    else:
        view["my_status"] = None
    return view


# --------------------------------------------------------------------------
# Trips: calls

def list_trips(tx, actor, now):
    trips = sorted(tx.state["trips"].values(), key=lambda t: (t["starts_at"], t["id"]))
    return {"trips": [_trip_view(tx, t, actor, now) for t in trips]}


def get_trip(tx, actor, trip_id, now):
    trip = _get_trip(tx, trip_id)
    view = _trip_view(tx, trip, actor, now)
    if actor["organiser"]:
        view["going"] = _people(tx, trip["going"])
        view["waiting"] = _people(tx, trip["waiting"])
    return view


def create_trip(tx, actor, body, now):
    _require_organiser(actor)
    body = _require_object(body)
    trip_id = tx.new_id("trip")
    tx.state["trips"][str(trip_id)] = {
        "id": trip_id,
        "title": _text(body, "title"),
        "starts_at": _start_time(body.get("starts_at"), now),
        "places": _places(body.get("places")),
        "cancelled": False,
        "going": [],
        "waiting": [],
        "reminded": [],
        "created_by": actor["id"],
        "created_at": format_time(now),
    }
    return {"id": trip_id}


def update_trip(tx, actor, trip_id, body, now):
    _require_organiser(actor)
    body = _require_object(body)
    trip = _get_trip(tx, trip_id)
    if not _is_open(trip, now):
        raise ApiError(409, f"this trip is {_status(trip, now)} and can't be changed")
    unknown = set(body) - {"title", "starts_at", "places"}
    if unknown:
        raise ApiError(400, f"can't change: {', '.join(sorted(unknown))}")

    changes = []
    if "title" in body:
        title = _text(body, "title")
        if title != trip["title"]:
            changes.append(f"The trip is now called {title} (it was {trip['title']}).")
            trip["title"] = title
    if "starts_at" in body:
        starts_at = _start_time(body["starts_at"], now)
        if starts_at != trip["starts_at"]:
            old = _when(trip)
            trip["starts_at"] = starts_at
            changes.append(f"It now starts {_when(trip)} (it was {old}).")
            # A new time means a new reminder, even for those already reminded.
            trip["reminded"] = []
    if "places" in body:
        places = _places(body["places"])
        if places != trip["places"]:
            grew = places > trip["places"]
            trip["places"] = places
            if grew:
                _fill_places(tx, trip, now)
            else:
                _trim_places(tx, trip)

    if changes:
        _notify_everyone(
            tx, trip,
            f"Change to {trip['title']}",
            "There's been a change to a trip you're signed up for:\n\n"
            + "\n".join(changes) + "\n",
            "trip_changed",
        )
    return {}


def cancel_trip(tx, actor, trip_id, now):
    _require_organiser(actor)
    trip = _get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise ApiError(409, "this trip is already cancelled")
    if _has_started(trip, now):
        raise ApiError(409, "this trip has already started")
    trip["cancelled"] = True
    _notify_everyone(
        tx, trip,
        f"Cancelled: {trip['title']}",
        f"Sorry, {trip['title']} ({_when(trip)}) has been cancelled.\n",
        "trip_cancelled",
    )
    return {}


def signup(tx, actor, trip_id, now):
    trip = _get_trip(tx, trip_id)
    member_id = actor["id"]
    if not _is_open(trip, now):
        raise ApiError(409, f"this trip is {_status(trip, now)}; sign-up is closed")
    # Asking again is harmless: just report where they stand.
    if member_id in trip["going"]:
        return {"status": "going"}
    if member_id in trip["waiting"]:
        return {"status": "waiting", "position": trip["waiting"].index(member_id) + 1}

    if len(trip["going"]) < trip["places"] and not trip["waiting"]:
        trip["going"].append(member_id)
        tx.send(
            actor["email"],
            f"You're going on {trip['title']}",
            f"Hello {actor['name']},\n\nYou have a place on {trip['title']} "
            f"({_when(trip)}). We'll send a reminder the day before.\n",
            "signed_up",
        )
        return {"status": "going"}

    trip["waiting"].append(member_id)
    position = len(trip["waiting"])
    tx.send(
        actor["email"],
        f"You're on the waiting list for {trip['title']}",
        f"Hello {actor['name']},\n\n{trip['title']} ({_when(trip)}) is full, so "
        f"you're number {position} on the waiting list. We'll email you if a "
        f"place comes up.\n",
        "waiting_list",
    )
    return {"status": "waiting", "position": position}


def dropout(tx, actor, trip_id, now):
    trip = _get_trip(tx, trip_id)
    member_id = actor["id"]
    was_going = member_id in trip["going"]
    if not was_going and member_id not in trip["waiting"]:
        raise ApiError(409, "you aren't signed up for this trip")
    if not _is_open(trip, now):
        raise ApiError(409, f"this trip is {_status(trip, now)} and can't be changed")
    _remove_from_lists(trip, member_id)
    tx.send(
        actor["email"],
        f"You've dropped out of {trip['title']}",
        f"Hello {actor['name']},\n\nYou're no longer "
        f"{'going on' if was_going else 'waiting for'} {trip['title']} ({_when(trip)}).\n",
        "dropped_out",
    )
    if was_going:
        _fill_places(tx, trip, now)
    return {}


# --------------------------------------------------------------------------
# Timed work

def send_due_reminders(tx, now):
    """Remind everyone with a place on a trip starting within REMINDER_BEFORE."""
    for trip in tx.state["trips"].values():
        if not _is_open(trip, now):
            continue
        if now < parse_time(trip["starts_at"]) - REMINDER_BEFORE:
            continue
        for member_id in trip["going"]:
            if member_id in trip["reminded"]:
                continue
            trip["reminded"].append(member_id)
            member = tx.state["members"][str(member_id)]
            tx.send(
                member["email"],
                f"Reminder: {trip['title']}",
                f"Hello {member['name']},\n\nA reminder that you have a place on "
                f"{trip['title']}, starting {_when(trip)}. If you can't make it, "
                f"please drop out so someone on the waiting list can go.\n",
                "reminder",
            )


def reminders_due(state, now):
    """Cheap read-only check, so the scheduler only writes when there is work."""
    for trip in state["trips"].values():
        if not _is_open(trip, now):
            continue
        if now < parse_time(trip["starts_at"]) - REMINDER_BEFORE:
            continue
        if any(m not in trip["reminded"] for m in trip["going"]):
            return True
    return False
