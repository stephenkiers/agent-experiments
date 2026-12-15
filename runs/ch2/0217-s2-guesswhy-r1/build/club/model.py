"""Small helpers for reading the saved data: members, trips, places, the audit log.

Data shapes (all in ctx.state):
  member: id, email (normalised), name, phone, organiser, active, created
  trip:   id, title, starts_at, places, cancelled, cancel_reason, contacts [member ids],
          signups [ {member_id, guest_name|None, status: going|waiting, at} ] in joining order,
          reminded [member ids], offered, alerted (flags for the late-window mail), created
A waiting list is simply the 'waiting' signups in order; a guest takes a place of their own.
"""
import re
from datetime import timedelta

from .errors import bad_request, not_found
from .timeutil import format_time, parse_time

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalise_email(text):
    """Compare addresses ignoring case and spaces. Returns None if it isn't an address."""
    if not isinstance(text, str):
        return None
    cleaned = re.sub(r"\s+", "", text).lower()
    return cleaned if EMAIL_PATTERN.match(cleaned) else None


def next_id(state, kind):
    number = state["counters"][kind]
    state["counters"][kind] = number + 1
    return number


# ---- members -------------------------------------------------------------------------------

def get_member(ctx, member_id):
    return ctx.state["members"].get(str(member_id))


def require_member(ctx, member_id):
    member = get_member(ctx, member_id) if isinstance(member_id, int) else None
    if member is None:
        raise not_found("There is no such member.")
    return member


def find_by_email(ctx, address):
    norm = normalise_email(address)
    for member in ctx.state["members"].values():
        if member["email"] == norm:
            return member
    return None


def active_organisers(ctx):
    return [m for m in ctx.state["members"].values() if m["active"] and m["organiser"]]


def short_name(name):
    """'Mary O'Brien' -> 'Mary O.'; a single name is shown as it is."""
    parts = name.split()
    if len(parts) < 2:
        return name.strip()
    return f"{parts[0]} {parts[-1][0].upper()}."


# ---- trips ---------------------------------------------------------------------------------

def get_trip(ctx, trip_id):
    trip = ctx.state["trips"].get(str(trip_id))
    if trip is None:
        raise not_found("There is no such trip.")
    return trip


def trip_start(trip):
    return parse_time(trip["starts_at"])


def has_started(ctx, trip):
    return ctx.now() >= trip_start(trip)


def in_late_window(ctx, trip):
    """True in the last `late_window_hours` before the start: freed places are offered, not given."""
    return trip_start(trip) - ctx.now() <= timedelta(hours=ctx.config.late_window_hours)


def entry_size(entry):
    return 2 if entry["guest_name"] else 1


def going(trip):
    return [e for e in trip["signups"] if e["status"] == "going"]


def waiting(trip):
    return [e for e in trip["signups"] if e["status"] == "waiting"]


def places_taken(trip):
    return sum(entry_size(e) for e in going(trip))


def free_places(trip):
    return trip["places"] - places_taken(trip)  # negative when places were cut below the going


def find_entry(trip, member_id):
    for entry in trip["signups"]:
        if entry["member_id"] == member_id:
            return entry
    return None


def waiting_position(trip, member_id):
    for position, entry in enumerate(waiting(trip), start=1):
        if entry["member_id"] == member_id:
            return position
    return None


def require_text(data, field, limit=200):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise bad_request(f"{field} must be some text.")
    if len(value) > limit:
        raise bad_request(f"{field} is too long.")
    return value.strip()


# ---- audit log -----------------------------------------------------------------------------

def record(ctx, actor, action, trip=None, member=None, on_behalf=False, detail=""):
    """Add an entry to the audit log (read by organisers at GET /log)."""
    state = ctx.state
    state["log"].append({
        "id": next_id(state, "log"),
        "at": format_time(ctx.now()),
        "actor_id": actor["id"] if actor else None,
        "actor_name": actor["name"] if actor else "the system",
        "action": action,
        "trip_id": trip["id"] if trip else None,
        "member_id": member["id"] if member else None,
        "member_name": member["name"] if member else None,
        "on_behalf": on_behalf,
        "detail": detail,
    })
