"""Taking everything out as one JSON file (GET /export), and starting a new
server from it (IMPORT_FILE).

Left out on purpose: login links, sessions, settings, email wording and login
emails. Nothing imported is ever sent: an imported failure that was still being
retried is only marked as given up when its retry time runs out.

The file also says who has had each trip's reminder ('reminded'), so the new
server does not send it again. A reminder that has not yet gone is left out of
that list, so the new server sends it.
"""

import json
import logging
import uuid
from datetime import timedelta

from . import actionlog, mail, trips
from .clock import iso, parse_time
from .members import email_key

log = logging.getLogger(__name__)

FORMAT_VERSION = 1


class ImportFailed(ValueError):
    pass


# --- export -----------------------------------------------------------------

def export(conn):
    return {
        "format_version": FORMAT_VERSION,
        "members": [
            {"id": r["id"], "name": r["name"], "email": r["email"], "phone": r["phone"],
             "organiser": bool(r["organiser"]), "active": bool(r["active"]),
             "created_at": r["created_at"]}
            for r in conn.execute("SELECT * FROM members ORDER BY id")],
        "trips": [_trip(conn, r)
                  for r in conn.execute("SELECT * FROM trips ORDER BY id").fetchall()],
        "log": _log(conn),
        "mail_failures": [f for f in mail.failures(conn) if f["kind"] != "login"],
    }


def _trip(conn, trip):
    on_it = trips.bookings(conn, trip["id"])
    contacts = conn.execute(
        "SELECT m.id, m.name FROM trip_contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? ORDER BY c.rowid", (trip["id"],))
    reminded = conn.execute(
        "SELECT member_id, starts_at FROM reminders r WHERE trip_id = ?"
        " AND NOT EXISTS (SELECT 1 FROM mail WHERE kind = 'reminder' AND gave_up = 0"
        " AND mail.trip_id = r.trip_id AND mail.member_id = r.member_id)"
        " ORDER BY member_id", (trip["id"],))
    reply = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "cancelled": bool(trip["cancelled"]),
        "created_at": trip["created_at"],
        "contacts": [{"member_id": c["id"], "name": c["name"]} for c in contacts],
        "reminded": [dict(r) for r in reminded],
    }
    for status in ("going", "waiting"):
        reply[status] = [{key: b[key] for key in
                          ("member_id", "name", "phone", "guest_name")}
                         for b in on_it if b["status"] == status]
    return reply


def _log(conn):
    """As GET /log, plus the ids, which still tell erased members apart."""
    ids = conn.execute("SELECT actor_id, member_id FROM log ORDER BY id").fetchall()
    return [{**entry, "by_id": row["actor_id"], "member_id": row["member_id"]}
            for entry, row in zip(actionlog.entries(conn), ids)]


# --- import -----------------------------------------------------------------

def is_empty(conn):
    return not any(conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
                   for table in ("members", "trips", "log", "mail"))


def load(conn, path, config):
    """Fill an empty database from an export file, within one transaction.

    Raises ImportFailed; the caller's transaction must then be rolled back.
    """
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or data.get("format_version") != FORMAT_VERSION:
            raise ImportFailed(f"it is not a version {FORMAT_VERSION} export")
        _load(conn, data, config)
    except ImportFailed:
        raise
    except Exception as error:  # a damaged or hand-edited file can fail many ways
        raise ImportFailed(f"{type(error).__name__}: {error}") from None
    log.info("loaded %d members and %d trips from %s",
             len(data["members"]), len(data["trips"]), path)


def _time(value):
    return iso(parse_time(value))


def _insert(conn, table, **values):
    """Column names come from this file, never from the import."""
    conn.execute(
        f"INSERT INTO {table} ({', '.join(values)})"
        f" VALUES ({', '.join('?' * len(values))})", tuple(values.values()))


def _load(conn, data, config):
    for m in data["members"]:
        _insert(conn, "members", id=int(m["id"]), name=m["name"], email=m["email"],
                email_key=email_key(m["email"]) or None, phone=m["phone"],
                organiser=bool(m["organiser"]), active=bool(m["active"]),
                created_at=_time(m["created_at"]))
    if not conn.execute(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1").fetchone():
        raise ImportFailed("it has no organiser")
    for trip in data["trips"]:
        trip_id = int(trip["id"])
        _insert(conn, "trips", id=trip_id, title=trip["title"],
                starts_at=_time(trip["starts_at"]), places=int(trip["places"]),
                cancelled=bool(trip["cancelled"]),
                created_at=_time(trip["created_at"]))
        trips.set_contacts(conn, trip_id, [c["member_id"] for c in trip["contacts"]])
        # Booking ids are the queue order, so insert in the order listed.
        for status in ("going", "waiting"):
            for b in trip[status]:
                _insert(conn, "bookings", trip_id=trip_id, member_id=b["member_id"],
                        status=status, guest_name=b["guest_name"])
        for r in trip["reminded"]:
            _insert(conn, "reminders", trip_id=trip_id, member_id=r["member_id"],
                    starts_at=_time(r["starts_at"]))
    for entry in data["log"]:
        if entry["action"] not in actionlog.ACTIONS:
            raise ImportFailed(f"unknown log action {entry['action']!r}")
        _insert(conn, "log", at=_time(entry["at"]), actor_id=entry["by_id"],
                action=entry["action"], member_id=entry["member_id"],
                trip_id=entry["trip_id"])
    for f in data["mail_failures"]:
        created = parse_time(f["created_at"])
        # Already expired, so it can never be sent; there is no body to send.
        _insert(conn, "mail", uid=uuid.uuid4().hex, recipient=f["to"],
                subject=f["subject"], body="", kind=f["kind"], created_at=iso(created),
                expires_at=iso(created), attempts=int(f["attempts"]),
                last_error=f["last_error"], gave_up=bool(f["gave_up"]),
                next_attempt_at=iso(created + timedelta(hours=config.mail_retry_hours)))
