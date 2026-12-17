"""Moving house: everything out as one JSON file, and a new server started from it.

``GET /export`` (organisers) returns ``export(state)``.  Starting a server
with ``IMPORT_FILE`` set to such a file and an empty ``DATA_DIR`` loads it
with ``load(state, data)``.  Export, import, export gives the same file.

The file (``format_version`` 1)::

    {"format_version": 1,
     "members": [{"id", "email", "name", "phone", "organiser", "active",
                  "erased", "created_at"}],              by id
     "trips": [{"id", "title", "starts_at", "places", "cancelled",
                "created_at", "created_by",
                "contacts": [member id, ...],
                "going":   [{"member_id", "guest_name", "since"}],  in the order places were taken
                "waiting": [{"member_id", "guest_name", "since", "offer_sent"}],  first in line first
                "reminders_sent": [{"member_id", "starts_at"}]}],   by id
     "log": [{"at", "action", "by", "member", "trip_id",
              "by_id", "member_id"}],                    oldest first
     "mail_failures": [{"to", "subject", "body", "kind", "reply_to", "trip_id",
                        "created_at", "attempts", "last_error",
                        "last_attempt_at", "gave_up"}]}  oldest first

``by`` and ``member`` in the log are the addresses ``GET /log`` shows, for
people reading the file; ``by_id`` and ``member_id`` are what an import uses.
``reminders_sent`` and ``offer_sent`` make sure the new server does not send
reminders or offers again.

**Left out, as agreed:** login links, sessions, the login-link throttle,
settings (``config.json`` and the environment) and email wording.  Whoever
moves the service copies the settings and templates across, and members log
in again.  Login emails are never in ``mail_failures``; mail not yet tried
and timed jobs are not exported either (jobs are worked out again from the
trips at start-up).

**Import rules.**  The file only fills a server with no members and no trips;
it never overwrites anything.  It is checked in full first, and if anything
is wrong the server refuses to start and says what, having saved nothing.
Loading sends no mail: imported failures are kept for organisers to see but
not retried (see mail.py).
"""

import json

from . import actionlog
from .clock import parse_utc
from .store import StoreError
from .validate import is_email, normalise_email

FORMAT_VERSION = 1

MEMBER_FIELDS = ("id", "email", "name", "phone", "organiser", "active", "erased", "created_at")
TRIP_FIELDS = ("id", "title", "starts_at", "places", "cancelled", "created_at", "created_by")
FAILURE_FIELDS = ("created_at", "attempts", "last_error", "last_attempt_at", "gave_up")
MESSAGE_FIELDS = ("to", "subject", "body", "kind", "reply_to")


class ImportProblem(StoreError):
    """The import file cannot be used; the server must not start."""


# --- Export -----------------------------------------------------------------------

def _by_id(records):
    return sorted(records, key=lambda r: r["id"])


def _booking(booking, waiting):
    out = {"member_id": booking["member_id"], "guest_name": booking.get("guest_name"),
           "since": booking["since"]}
    if waiting:
        out["offer_sent"] = bool(booking.get("offer_sent"))
    return out


def _trip(trip):
    out = {field: trip[field] for field in TRIP_FIELDS}
    out["contacts"] = list(trip["contacts"])
    out["going"] = [_booking(b, waiting=False) for b in trip["going"]]
    out["waiting"] = [_booking(b, waiting=True) for b in trip["waiting"]]
    out["reminders_sent"] = [{"member_id": int(key), "starts_at": start}
                             for key, start in sorted(trip.get("reminded", {}).items(),
                                                      key=lambda item: int(item[0]))]
    return out


def _log(state):
    readable = actionlog.entries(state)
    return [dict(shown, by_id=raw["by_id"], member_id=raw["member_id"])
            for raw, shown in zip(state["log"], readable)]


def _failure(entry):
    out = {field: entry["message"].get(field) for field in MESSAGE_FIELDS}
    out["trip_id"] = entry.get("trip_id")
    out.update({field: entry.get(field) for field in FAILURE_FIELDS})
    return out


def export(state):
    """Everything the club takes with it, as one JSON-ready dict."""
    failures = _by_id(e for e in state["mail"].values()
                      if e["attempts"] > 0 and e["message"]["kind"] != "login")
    return {
        "format_version": FORMAT_VERSION,
        "members": [{field: m[field] for field in MEMBER_FIELDS}
                    for m in _by_id(state["members"].values())],
        "trips": [_trip(t) for t in _by_id(state["trips"].values())],
        "log": _log(state),
        "mail_failures": [_failure(e) for e in failures],
    }


# --- Import -----------------------------------------------------------------------

def is_empty(state):
    return not state["members"] and not state["trips"]


def read_file(path):
    """The parsed import file.  Raises ImportProblem."""
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as error:
        raise ImportProblem(f"IMPORT_FILE {path!r} cannot be read as JSON ({error}).")


class _Checker:
    """Small helpers that raise ImportProblem naming the bad part of the file."""

    def fail(self, where, what):
        raise ImportProblem(f"The import file is not usable: {where} {what}.")

    def obj(self, value, where, fields):
        if not isinstance(value, dict):
            self.fail(where, "must be an object")
        missing = [f for f in fields if f not in value]
        if missing:
            self.fail(where, f"is missing {', '.join(missing)}")
        return value

    def items(self, value, where):
        if not isinstance(value, list):
            self.fail(where, "must be a list")
        return value

    def whole(self, value, where, minimum=0, optional=False):
        if optional and value is None:
            return value
        if type(value) is not int or value < minimum:
            self.fail(where, f"must be a whole number of {minimum} or more")
        return value

    def flag(self, value, where):
        if type(value) is not bool:
            self.fail(where, "must be true or false")
        return value

    def text(self, value, where, optional=False):
        if optional and value is None:
            return value
        if not isinstance(value, str):
            self.fail(where, "must be text")
        return value

    def time(self, value, where, optional=False):
        if optional and value is None:
            return value
        try:
            parse_utc(self.text(value, where))
        except ValueError:
            self.fail(where, "must be an ISO 8601 time with a zone")
        return value


def _load_members(check, data):
    loaded = {}
    emails = set()
    for n, raw in enumerate(check.items(data["members"], "members")):
        where = f"members[{n}]"
        check.obj(raw, where, MEMBER_FIELDS)
        member_id = check.whole(raw["id"], f"{where}.id", minimum=1)
        if str(member_id) in loaded:
            check.fail(f"{where}.id", f"repeats member id {member_id}")
        erased = check.flag(raw["erased"], f"{where}.erased")
        email = raw["email"]
        if email is None and not erased:
            check.fail(f"{where}.email", "is needed unless the member was erased")
        if email is not None:
            if not is_email(email):
                check.fail(f"{where}.email", "must be an email address")
            email = normalise_email(email)
            if email in emails:
                check.fail(f"{where}.email", f"repeats the address {email}")
            emails.add(email)
        loaded[str(member_id)] = {
            "id": member_id,
            "email": email,
            "name": check.text(raw["name"], f"{where}.name"),
            "phone": check.text(raw["phone"], f"{where}.phone"),
            "organiser": check.flag(raw["organiser"], f"{where}.organiser"),
            "active": check.flag(raw["active"], f"{where}.active"),
            "erased": erased,
            "created_at": check.time(raw["created_at"], f"{where}.created_at", optional=True),
        }
    if not any(m["organiser"] and m["active"] for m in loaded.values()):
        check.fail("members", "must include at least one active organiser")
    return loaded


def _load_bookings(check, raw_list, where, member_ids, seen, waiting):
    fields = ("member_id", "guest_name", "since") + (("offer_sent",) if waiting else ())
    bookings = []
    for n, raw in enumerate(check.items(raw_list, where)):
        here = f"{where}[{n}]"
        check.obj(raw, here, ("member_id", "guest_name", "since"))
        member_id = raw["member_id"]
        if member_id not in member_ids:
            check.fail(f"{here}.member_id", "is not a member in the file")
        if member_id in seen:
            check.fail(f"{here}.member_id", f"books member {member_id} twice on one trip")
        seen.add(member_id)
        guest = check.text(raw["guest_name"], f"{here}.guest_name", optional=True)
        booking = {"member_id": member_id, "guest_name": guest or None,
                   "since": check.time(raw["since"], f"{here}.since")}
        if waiting:
            booking["offer_sent"] = check.flag(raw.get("offer_sent", False), f"{here}.offer_sent")
        bookings.append({k: booking[k] for k in fields})
    return bookings


def _load_trips(check, data, member_ids):
    loaded = {}
    for n, raw in enumerate(check.items(data["trips"], "trips")):
        where = f"trips[{n}]"
        check.obj(raw, where, TRIP_FIELDS + ("contacts", "going", "waiting"))
        trip_id = check.whole(raw["id"], f"{where}.id", minimum=1)
        if str(trip_id) in loaded:
            check.fail(f"{where}.id", f"repeats trip id {trip_id}")
        contacts = check.items(raw["contacts"], f"{where}.contacts")
        if any(c not in member_ids for c in contacts) or len(set(contacts)) != len(contacts):
            check.fail(f"{where}.contacts", "must list members in the file, once each")
        created_by = raw["created_by"]
        if created_by is not None and created_by not in member_ids:
            check.fail(f"{where}.created_by", "is not a member in the file")
        seen = set()
        trip = {
            "id": trip_id,
            "title": check.text(raw["title"], f"{where}.title"),
            "starts_at": check.time(raw["starts_at"], f"{where}.starts_at"),
            "places": check.whole(raw["places"], f"{where}.places", minimum=1),
            "cancelled": check.flag(raw["cancelled"], f"{where}.cancelled"),
            "contacts": list(contacts),
            "going": _load_bookings(check, raw["going"], f"{where}.going", member_ids, seen,
                                    waiting=False),
            "waiting": _load_bookings(check, raw["waiting"], f"{where}.waiting", member_ids,
                                      seen, waiting=True),
            "created_at": check.time(raw["created_at"], f"{where}.created_at"),
            "created_by": created_by,
        }
        reminded = {}
        for m, sent in enumerate(check.items(raw.get("reminders_sent", []),
                                             f"{where}.reminders_sent")):
            here = f"{where}.reminders_sent[{m}]"
            check.obj(sent, here, ("member_id", "starts_at"))
            if sent["member_id"] not in member_ids:
                check.fail(f"{here}.member_id", "is not a member in the file")
            reminded[str(sent["member_id"])] = check.time(sent["starts_at"], f"{here}.starts_at")
        if reminded:
            trip["reminded"] = reminded
        loaded[str(trip_id)] = trip
    return loaded


def _load_log(check, data, member_ids, trip_ids):
    entries = []
    for n, raw in enumerate(check.items(data["log"], "log")):
        where = f"log[{n}]"
        check.obj(raw, where, ("at", "action", "by_id", "member_id", "trip_id"))
        if raw["action"] not in actionlog.ACTIONS:
            check.fail(f"{where}.action", f"is not a known action ({raw['action']!r})")
        for field, known in (("by_id", member_ids), ("member_id", member_ids),
                             ("trip_id", trip_ids)):
            if raw[field] is not None and raw[field] not in known:
                check.fail(f"{where}.{field}", "does not match anything in the file")
        entries.append({"at": check.time(raw["at"], f"{where}.at"), "action": raw["action"],
                        "by_id": raw["by_id"], "member_id": raw["member_id"],
                        "trip_id": raw["trip_id"]})
    return entries


def _load_failures(check, data):
    entries = []
    for n, raw in enumerate(check.items(data["mail_failures"], "mail_failures")):
        where = f"mail_failures[{n}]"
        check.obj(raw, where, ("to", "subject", "body", "kind", "created_at", "attempts",
                               "gave_up"))
        if raw["kind"] == "login":
            continue  # login links are never carried across
        reply_to = raw.get("reply_to") or []
        if not all(isinstance(a, str) for a in check.items(reply_to, f"{where}.reply_to")):
            check.fail(f"{where}.reply_to", "must be a list of addresses")
        entries.append({
            "message": {"to": check.text(raw["to"], f"{where}.to"),
                        "subject": check.text(raw["subject"], f"{where}.subject"),
                        "body": check.text(raw["body"], f"{where}.body"),
                        "kind": check.text(raw["kind"], f"{where}.kind"),
                        "reply_to": list(reply_to)},
            "created_at": check.time(raw["created_at"], f"{where}.created_at"),
            "attempts": check.whole(raw["attempts"], f"{where}.attempts", minimum=1),
            "last_error": check.text(raw.get("last_error"), f"{where}.last_error", optional=True),
            "last_attempt_at": check.time(raw.get("last_attempt_at"), f"{where}.last_attempt_at",
                                          optional=True),
            "gave_up": check.flag(raw["gave_up"], f"{where}.gave_up"),
            "trip_id": raw.get("trip_id"),
        })
    return entries


def load(state, data):
    """Fill an empty state from an export file's contents.  Raises ImportProblem.

    Everything is checked before anything is changed.
    """
    if not is_empty(state):
        raise ImportProblem("The import file can only fill an empty server; this one has data.")
    check = _Checker()
    check.obj(data, "the file", ("format_version", "members", "trips", "log", "mail_failures"))
    if data["format_version"] != FORMAT_VERSION:
        check.fail("format_version", f"must be {FORMAT_VERSION}")
    loaded_members = _load_members(check, data)
    member_ids = {m["id"] for m in loaded_members.values()}
    loaded_trips = _load_trips(check, data, member_ids)
    trip_ids = {t["id"] for t in loaded_trips.values()}
    for trip in loaded_trips.values():
        # Only current organisers can be contacts (as when a trip is changed).
        trip["contacts"] = [c for c in trip["contacts"]
                            if loaded_members[str(c)]["organiser"]
                            and loaded_members[str(c)]["active"]]
    log_entries = _load_log(check, data, member_ids, trip_ids)
    failures = _load_failures(check, data)

    state["members"] = loaded_members
    state["trips"] = loaded_trips
    state["log"] = log_entries
    state["next_id"]["member"] = max(member_ids, default=0) + 1
    state["next_id"]["trip"] = max(trip_ids, default=0) + 1
    for number, entry in enumerate(failures, start=1):
        entry.update(id=number, next_attempt_at=entry["created_at"], expires_at=None,
                     imported=True)
        state["mail"][str(number)] = entry
    state["next_id"]["mail"] = len(failures) + 1
    return {"members": len(loaded_members), "trips": len(loaded_trips),
            "log": len(log_entries), "mail_failures": len(failures)}
