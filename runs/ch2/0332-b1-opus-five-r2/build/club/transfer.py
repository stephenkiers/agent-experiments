"""Moving house: the export file (``GET /export``) and loading it (``IMPORT_FILE``).

Client answers Q56/Q62 and plan items 51-52: everything the club needs comes
out whole as one JSON file, and a new, empty server can start from it::

    {"format_version": 1,
     "members": [{"id", "email", "name", "phone", "organiser", "active",
                  "erased", "created_at"}, ...],
     "trips": [{"id", "title", "starts_at", "places", "places_taken",
                "cancelled", "contacts": [member ids], "created_by",
                "created_at",
                "going":   [{"member_id", "guest_name"}, ...],
                "waiting": [{"member_id", "guest_name", "offer_sent"}, ...],
                "reminders_sent": {"<member id>": "<start time reminded of>"}}, ...],
     "log": [{"at", "action", "by_id", "member_id", "trip_id", "by", "member"}, ...],
     "mail_failures": [{"to", "subject", "body", "kind", "reply_to",
                        "trip_id", "created_at", "attempts", "last_error",
                        "gave_up"}, ...]}

* Records are in id order; ``waiting`` is in queue order and ``log`` oldest
  first. ``places_taken`` and the log's ``by``/``member`` addresses are there
  for people reading the file and are ignored on import.
* ``offer_sent`` and ``reminders_sent`` let the new server carry on without
  repeating offers or reminders already sent.
* Left out (plan item 51): login links, sessions, the login-link throttle,
  settings and email wording, and mail that is merely waiting to go. Failed
  login mail is left out too, since its body is a working login link.

Importing checks the whole file first and refuses to start, naming the
problem, if anything is wrong. It only ever fills an empty server, sends no
mail, and keeps imported failures for the record without retrying them.
"""

import json

from . import actionlog, trips
from .clock import parse_utc, to_iso
from .validate import looks_like_email, normalise_email

FORMAT_VERSION = 1


class ImportProblem(Exception):
    """The import file is unusable; the message says where and why."""


# -- export ----------------------------------------------------------------


def _by_id(records):
    return sorted(records, key=lambda r: r["id"])


def export_member(member):
    return {k: member[k] for k in ("id", "email", "name", "phone", "organiser", "active", "erased", "created_at")}


def export_trip(trip):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": trips.places_taken(trip),
        "cancelled": trip["cancelled"],
        "contacts": list(trip["contacts"]),
        "created_by": trip.get("created_by"),
        "created_at": trip.get("created_at"),
        "going": [{"member_id": b["member_id"], "guest_name": b.get("guest_name")} for b in trip["going"]],
        "waiting": [
            {"member_id": b["member_id"], "guest_name": b.get("guest_name"), "offer_sent": bool(b.get("offer_sent"))}
            for b in trip["waiting"]
        ],
        "reminders_sent": dict(sorted(trip.get("reminders_sent", {}).items(), key=lambda kv: int(kv[0]))),
    }


def export_log_entry(state, entry):
    shown = actionlog.show(state, entry)
    return {
        "at": entry["at"],
        "action": entry["action"],
        "by_id": entry["by_id"],
        "member_id": entry["member_id"],
        "trip_id": entry["trip_id"],
        "by": shown["by"],
        "member": shown["member"],
    }


def export_failure(entry):
    message = entry["message"]
    return {
        "to": message["to"],
        "subject": message["subject"],
        "body": message["body"],
        "kind": message["kind"],
        "reply_to": message.get("reply_to"),
        "trip_id": entry.get("trip_id"),
        "created_at": entry["created_at"],
        "attempts": entry["attempts"],
        "last_error": entry["last_error"],
        "gave_up": entry["gave_up"],
    }


def export_data(state, failure_entries):
    """The whole export document. ``failure_entries`` are the mail queue's failures."""
    return {
        "format_version": FORMAT_VERSION,
        "members": [export_member(m) for m in _by_id(state["members"].values())],
        "trips": [export_trip(t) for t in _by_id(state["trips"].values())],
        "log": [export_log_entry(state, e) for e in state["log"]],
        "mail_failures": [export_failure(e) for e in failure_entries if e["message"]["kind"] != "login"],
    }


# -- import ----------------------------------------------------------------


def read_file(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as exc:
        raise ImportProblem(f"cannot read it: {exc}") from None
    except ValueError as exc:
        raise ImportProblem(f"it is not valid JSON: {exc}") from None


class _Checker:
    """Small helpers that raise ImportProblem naming the bad field."""

    def __init__(self, where):
        self.where = where

    def fail(self, field, why):
        raise ImportProblem(f"{self.where}: '{field}' {why}")

    def get(self, record, field, kinds, optional=False):
        if not isinstance(record, dict):
            raise ImportProblem(f"{self.where} must be an object")
        value = record.get(field)
        if value is None and optional:
            return None
        if isinstance(value, bool) and bool not in kinds:
            self.fail(field, "has the wrong type")
        if not isinstance(value, kinds):
            self.fail(field, "is missing or has the wrong type")
        return value

    def time(self, record, field, optional=False):
        text = self.get(record, field, (str,), optional)
        if text is None:
            return None
        try:
            return to_iso(parse_utc(text))
        except ValueError:
            self.fail(field, "is not a time like 2027-05-01T08:00:00Z")


def _list(data, name):
    value = data.get(name)
    if not isinstance(value, list):
        raise ImportProblem(f"'{name}' must be a list")
    return value


def _members(data):
    found, emails = {}, set()
    for i, raw in enumerate(_list(data, "members")):
        c = _Checker(f"members[{i}]")
        member_id = c.get(raw, "id", (int,))
        if member_id in found:
            c.fail("id", f"repeats member id {member_id}")
        erased = bool(c.get(raw, "erased", (bool,), optional=True))
        email = c.get(raw, "email", (str,), optional=erased)
        if email is not None:
            if not looks_like_email(email):
                c.fail("email", "is not an email address")
            email = normalise_email(email)
            if email in emails:
                c.fail("email", f"repeats the address {email}")
            emails.add(email)
        found[member_id] = {
            "id": member_id,
            "email": email,
            "name": c.get(raw, "name", (str,), optional=erased) or "",
            "phone": c.get(raw, "phone", (str,), optional=True) or "",
            "organiser": c.get(raw, "organiser", (bool,)),
            "active": c.get(raw, "active", (bool,)),
            "erased": erased,
            "created_at": c.time(raw, "created_at", optional=True),
        }
    if not any(m["active"] and m["organiser"] for m in found.values()):
        raise ImportProblem("'members' has no current organiser, so nobody could run the club")
    return found


def _bookings(c, raw, field, known_members, seen, waiting):
    bookings = []
    for j, item in enumerate(c.get(raw, field, (list,))):
        b = _Checker(f"{c.where}.{field}[{j}]")
        member_id = b.get(item, "member_id", (int,))
        if member_id not in known_members:
            b.fail("member_id", f"is {member_id}, which is not in 'members'")
        if member_id in seen:
            b.fail("member_id", f"books member {member_id} on this trip twice")
        seen.add(member_id)
        booking = {"member_id": member_id, "guest_name": b.get(item, "guest_name", (str,), optional=True) or None}
        if waiting and b.get(item, "offer_sent", (bool,), optional=True):
            booking["offer_sent"] = True
        bookings.append(booking)
    return bookings


def _trips(data, known_members):
    found = {}
    for i, raw in enumerate(_list(data, "trips")):
        c = _Checker(f"trips[{i}]")
        trip_id = c.get(raw, "id", (int,))
        if trip_id in found:
            c.fail("id", f"repeats trip id {trip_id}")
        places = c.get(raw, "places", (int,))
        if places < 1:
            c.fail("places", "must be at least 1")
        contacts = c.get(raw, "contacts", (list,))
        for member_id in contacts:
            if isinstance(member_id, bool) or member_id not in known_members:
                c.fail("contacts", f"names {member_id!r}, which is not in 'members'")
        created_by = c.get(raw, "created_by", (int,), optional=True)
        if created_by is not None and created_by not in known_members:
            c.fail("created_by", f"is {created_by}, which is not in 'members'")
        seen = set()
        reminders = c.get(raw, "reminders_sent", (dict,), optional=True) or {}
        for key, start in reminders.items():
            if not key.isdigit() or int(key) not in known_members:
                c.fail("reminders_sent", f"names {key!r}, which is not in 'members'")
            c.time(reminders, key)
        found[trip_id] = {
            "id": trip_id,
            "title": c.get(raw, "title", (str,)),
            "starts_at": c.time(raw, "starts_at"),
            "places": places,
            "cancelled": c.get(raw, "cancelled", (bool,)),
            "contacts": list(dict.fromkeys(contacts)),
            "created_by": created_by,
            "created_at": c.time(raw, "created_at", optional=True),
            "going": _bookings(c, raw, "going", known_members, seen, waiting=False),
            "waiting": _bookings(c, raw, "waiting", known_members, seen, waiting=True),
            "reminders_sent": {k: to_iso(parse_utc(v)) for k, v in reminders.items()},
        }
    return found


def _log(data, known_members, known_trips):
    entries = []
    for i, raw in enumerate(_list(data, "log")):
        c = _Checker(f"log[{i}]")
        action = c.get(raw, "action", (str,))
        if action not in actionlog.ACTIONS:
            c.fail("action", f"is {action!r}, which is not a known action")
        entry = {"at": c.time(raw, "at"), "by_id": None, "action": action, "member_id": None, "trip_id": None}
        for field, known in (("by_id", known_members), ("member_id", known_members), ("trip_id", known_trips)):
            value = c.get(raw, field, (int,), optional=True)
            if value is not None and value not in known:
                c.fail(field, f"is {value}, which is not in the file")
            entry[field] = value
        entries.append(entry)
    return entries


def _failures(data):
    entries = []
    for i, raw in enumerate(_list(data, "mail_failures")):
        c = _Checker(f"mail_failures[{i}]")
        message = {
            "to": c.get(raw, "to", (str,)),
            "subject": c.get(raw, "subject", (str,)),
            "body": c.get(raw, "body", (str,)),
            "kind": c.get(raw, "kind", (str,)),
        }
        reply_to = c.get(raw, "reply_to", (list,), optional=True)
        if reply_to is not None:
            if not all(isinstance(a, str) for a in reply_to):
                c.fail("reply_to", "must be a list of addresses")
            message["reply_to"] = list(reply_to)
        created_at = c.time(raw, "created_at")
        entry = {
            "id": i + 1,
            "message": message,
            "created_at": created_at,
            "attempts": c.get(raw, "attempts", (int,)),
            "last_error": c.get(raw, "last_error", (str,), optional=True),
            "next_attempt_at": created_at,
            "gave_up": c.get(raw, "gave_up", (bool,)),
            # Kept for the record only: never retried, so nothing is sent again.
            "imported": True,
        }
        trip_id = c.get(raw, "trip_id", (int,), optional=True)
        if trip_id is not None:
            entry["trip_id"] = trip_id
        entries.append(entry)
    return entries


def import_data(state, data):
    """Check ``data`` (a parsed export) and load it into an empty ``state``.

    Raises ImportProblem before changing anything if the file is unusable.
    """
    if not isinstance(data, dict):
        raise ImportProblem("it must hold a JSON object")
    if data.get("format_version") != FORMAT_VERSION:
        raise ImportProblem(f"'format_version' must be {FORMAT_VERSION}, not {data.get('format_version')!r}")
    if state["members"] or state["counters"]:
        raise ImportProblem("the server already has data, and an import never overwrites data")
    found_members = _members(data)
    found_trips = _trips(data, found_members)
    log_entries = _log(data, found_members, found_trips)
    failures = _failures(data)

    state["members"] = {str(k): v for k, v in sorted(found_members.items())}
    state["trips"] = {str(k): v for k, v in sorted(found_trips.items())}
    state["log"] = log_entries
    state["mail"] = failures
    state["counters"] = {
        "member": max(found_members) + 1,
        "trip": max(found_trips, default=0) + 1,
        "mail": len(failures) + 1,
    }
    return {"members": len(found_members), "trips": len(found_trips), "log": len(log_entries), "mail_failures": len(failures)}
