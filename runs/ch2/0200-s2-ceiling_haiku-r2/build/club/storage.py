"""Saving the club's data to disk, and the export and import files."""

import json
import os

from .clock import parse_time
from .errors import StartupError

STATE_FILE = "state.json"
FORMAT = 1
BOOKING_STATES = ("going", "waiting", "offered")


def new_state():
    return {
        "version": FORMAT,
        # Last number handed out for each kind of id or sequence.
        "counters": {"member": 0, "trip": 0, "seq": 0},
        "members": [],
        "trips": [],
        "log": [],
        "mail_failures": [],
        # Login and session secrets are stored as digests and never exported.
        "login_tokens": {},
        "sessions": {},
        "link_requests": {},
    }


def atomic_write_json(path, value):
    """Write JSON so a crash leaves the old file or the new one, never a mixture."""
    temp = f"{path}.tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=1, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


class Store:
    """The state file in DATA_DIR."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, STATE_FILE)

    def exists(self):
        return os.path.exists(self._path)

    def load(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                state = json.load(handle)
        except (OSError, ValueError) as exc:
            raise StartupError(f"{STATE_FILE} in DATA_DIR cannot be read ({exc}).") from exc
        if not isinstance(state, dict) or state.get("version") != FORMAT:
            raise StartupError(f"{STATE_FILE} in DATA_DIR is not in a format this server understands.")
        return state

    def save(self, state):
        atomic_write_json(self._path, state)


def export_document(state):
    """Everything the club owns, as one document. Logins and sessions are left out."""
    return {
        "format": FORMAT,
        "members": state["members"],
        "trips": state["trips"],
        "log": state["log"],
        "mail_failures": state["mail_failures"],
    }


def read_import(path):
    """Read an export file and build a state from it. Raises StartupError if it is not valid."""
    try:
        with open(path, encoding="utf-8") as handle:
            document = json.load(handle)
    except (OSError, ValueError) as exc:
        raise StartupError(f"IMPORT_FILE cannot be read ({exc}).") from exc
    return state_from_export(document)


def _fail(detail):
    raise StartupError(f"IMPORT_FILE is not a valid club export: {detail}.")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _expect(record, kinds, where):
    for key, kind in kinds.items():
        value = record.get(key)
        if kind is int:
            ok = _is_int(value)
        else:
            ok = isinstance(value, kind)
        if not ok:
            _fail(f"{where} has a bad {key}")


def _records(document, key):
    value = document.get(key, [])
    if not isinstance(value, list) or not all(isinstance(r, dict) for r in value):
        _fail(f"{key} must be a list of records")
    return value


def _check_member(member):
    _expect(member, {"id": int, "email": str, "name": str, "phone": str,
                     "organiser": bool, "active": bool}, "a member")


def _check_trip(trip, member_ids):
    _expect(trip, {"id": int, "title": str, "starts_at": str, "places": int, "cancelled": bool,
                   "alert_sent": bool, "contacts": list, "late_recipients": list,
                   "bookings": list}, "a trip")
    try:
        parse_time(trip["starts_at"])
    except ValueError:
        _fail(f"trip {trip['id']} has a bad start time")
    if trip["places"] < 1:
        _fail(f"trip {trip['id']} has fewer than one place")
    for key in ("contacts", "late_recipients"):
        if not all(_is_int(x) for x in trip[key]):
            _fail(f"trip {trip['id']} has a bad {key} list")
    offer = trip.get("offer")
    if offer is not None:
        if not isinstance(offer, dict) or not _is_int(offer.get("member_id")) \
                or not isinstance(offer.get("expires_at"), str):
            _fail(f"trip {trip['id']} has a bad offer")
    seen = set()
    for booking in trip["bookings"]:
        _expect(booking, {"member_id": int, "state": str, "seq": int, "reminded": bool}, "a booking")
        if booking["state"] not in BOOKING_STATES:
            _fail(f"trip {trip['id']} has a booking in an unknown state")
        if booking["guest_name"] is not None and not isinstance(booking["guest_name"], str):
            _fail(f"trip {trip['id']} has a bad guest name")
        if booking["member_id"] not in member_ids or booking["member_id"] in seen:
            _fail(f"trip {trip['id']} has a booking for an unknown or repeated member")
        seen.add(booking["member_id"])


def state_from_export(document):
    """Build a fresh state from an export document, checking its shape as it goes."""
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        _fail("the format is not one this server understands")
    members = _records(document, "members")
    trips = _records(document, "trips")
    log = _records(document, "log")
    failures = _records(document, "mail_failures")

    member_ids = set()
    for member in members:
        _check_member(member)
        if member["id"] in member_ids:
            _fail(f"member {member['id']} appears twice")
        member_ids.add(member["id"])

    trip_ids = set()
    for trip in trips:
        _check_trip(trip, member_ids)
        if trip["id"] in trip_ids:
            _fail(f"trip {trip['id']} appears twice")
        trip_ids.add(trip["id"])

    state = new_state()
    state["members"] = members
    state["trips"] = trips
    state["log"] = log
    state["mail_failures"] = failures
    state["counters"] = {
        "member": max(member_ids, default=0),
        "trip": max(trip_ids, default=0),
        "seq": max((b["seq"] for t in trips for b in t["bookings"]), default=0),
    }
    return state
