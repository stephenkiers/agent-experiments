"""The whole club as one JSON object, and loading it into an empty server.

Ids are kept. Left out: login links, sessions, login emails, settings and email
wording. Unsent mail that has failed keeps its text and retry times, so the new
server carries on with it; mail already sent is not in the file at all.
"""
import json
import logging

from . import actionlog, emails, reminders, trips
from .clock import parse_iso, to_iso
from .errors import StartupError

log = logging.getLogger(__name__)

FORMAT_VERSION = 1


def export(db):
    members = [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
                "organiser": bool(m["organiser"]), "active": bool(m["active"])}
               for m in db.execute("SELECT * FROM members ORDER BY id")]
    mail_rows = db.execute("SELECT * FROM mail ORDER BY id").fetchall()
    # A reminder not yet even tried is not in the file, so it must not count as had.
    untried = {row["about"] for row in mail_rows if not row["attempts"] and not row["gave_up"]}

    trip_list = []
    for trip in db.execute("SELECT * FROM trips ORDER BY id").fetchall():
        booked = trips.bookings(db, trip["id"])
        entry = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
                 "places": trip["places"], "cancelled": bool(trip["cancelled"]),
                 "contacts": [c["id"] for c in trips.contacts(db, trip["id"])]}
        for status in ("going", "waiting"):  # each in booking order
            entry[status] = [{"member_id": b["member_id"], "guest_name": b["guest_name"]}
                             for b in booked if b["status"] == status]
        entry["reminded"] = [
            row["member_id"] for row in db.execute(
                "SELECT member_id FROM reminders WHERE trip_id = ? ORDER BY member_id", (trip["id"],))
            if reminders.mail_label(trip["id"], row["member_id"]) not in untried]
        trip_list.append(entry)

    ids = db.execute("SELECT actor_id, member_id FROM log ORDER BY id").fetchall()
    log_entries = [dict(entry, by_id=row["actor_id"], member_id=row["member_id"])
                   for entry, row in zip(actionlog.entries(db), ids)]

    failures = []
    for row in mail_rows:
        message = json.loads(row["message"])
        if message["kind"] == "login" or not (row["attempts"] or row["gave_up"]):
            continue
        failures.append({
            "to": message["to"], "subject": message["subject"], "kind": message["kind"],
            "created_at": row["created_at"], "attempts": row["attempts"],
            "last_error": row["last_error"], "gave_up": bool(row["gave_up"]),
            "message": message, "about": row["about"], "expires_at": row["expires_at"],
            "next_attempt_at": row["next_attempt_at"]})

    return {"format_version": FORMAT_VERSION, "members": members, "trips": trip_list,
            "log": log_entries, "mail_failures": failures}


def import_if_empty(store, path):
    """Fill an empty server from `path`; all of it or nothing. Says whether it did."""
    with store.transaction() as db:
        if db.execute("SELECT 1 FROM members LIMIT 1").fetchone():
            log.info("IMPORT_FILE ignored: this server already has data")
            return False
        try:
            with open(path, encoding="utf-8-sig") as f:
                _load(db, json.load(f))
        except Exception as e:  # unreadable, or not shaped like an export
            raise StartupError(f"IMPORT_FILE {path!r} cannot be loaded: {type(e).__name__}: {e}")
    log.info("loaded %s", path)
    return True


def _time(text):
    return to_iso(parse_iso(text))


def _load(db, data):
    if data["format_version"] != FORMAT_VERSION:
        raise ValueError(f"format_version must be {FORMAT_VERSION}")
    if not any(m["organiser"] and m["active"] for m in data["members"]):
        raise ValueError("there is no current organiser in it")
    for m in data["members"]:
        email = m["email"]
        db.execute("INSERT INTO members (id, name, email, email_key, phone, organiser, active) "
                   "VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (m["id"], m["name"], email, None if email is None else emails.key(email),
                    m["phone"], bool(m["organiser"]), bool(m["active"])))
    for trip in data["trips"]:
        db.execute("INSERT INTO trips (id, title, starts_at, places, cancelled) VALUES (?, ?, ?, ?, ?)",
                   (trip["id"], trip["title"], _time(trip["starts_at"]), trip["places"],
                    bool(trip["cancelled"])))
        db.executemany("INSERT INTO trip_contacts (trip_id, member_id) VALUES (?, ?)",
                       [(trip["id"], member_id) for member_id in trip["contacts"]])
        for status in ("going", "waiting"):
            db.executemany(
                "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
                [(trip["id"], b["member_id"], status, b["guest_name"]) for b in trip[status]])
        db.executemany("INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)",
                       [(trip["id"], member_id) for member_id in trip["reminded"]])
    for entry in data["log"]:
        if entry["action"] not in actionlog.ACTIONS:
            raise ValueError(f"unknown log action {entry['action']!r}")
        db.execute("INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
                   (_time(entry["at"]), entry["by_id"], entry["action"], entry["member_id"],
                    entry["trip_id"]))
    for failure in data["mail_failures"]:
        message = failure["message"]
        if not all(isinstance(message[key], str) for key in ("id", "to", "subject", "body", "kind")):
            raise ValueError("a failed email is incomplete")
        db.execute("INSERT INTO mail (message, about, created_at, expires_at, next_attempt_at, "
                   "attempts, last_error, gave_up) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (json.dumps(message), failure["about"], _time(failure["created_at"]),
                    None if failure["expires_at"] is None else _time(failure["expires_at"]),
                    _time(failure["next_attempt_at"]), failure["attempts"], failure["last_error"],
                    bool(failure["gave_up"])))
