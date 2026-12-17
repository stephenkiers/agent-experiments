"""Taking everything out as one file (GET /export) and starting from it (IMPORT_FILE).

Sessions, login links, settings and email wording are deliberately left out.
"""
import json

from . import bookings, clock, validate
from .settings import BadSetting

FORMAT_VERSION = 1


def export(app):
    db = app.db
    people = {r["id"]: r for r in db.all("SELECT * FROM members ORDER BY id")}

    def address(member_id):
        if member_id is None:
            return None
        person = people[member_id]
        return person["email"] or "Former member"

    trips = []
    for trip in db.all("SELECT * FROM trips ORDER BY id"):
        # A reminder still being retried counts as unsent, so a new server sends it.
        reminded = {r["member_id"] for r in db.all(
            "SELECT member_id FROM reminders r WHERE trip_id = ? AND NOT EXISTS (SELECT 1 FROM"
            " mail m WHERE m.kind = 'reminder' AND m.gave_up = 0 AND m.trip_id = r.trip_id"
            " AND m.member_id = r.member_id)", trip["id"])}
        entries = bookings.of(app, trip["id"])
        trips.append({
            "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
            "places": trip["places"], "cancelled": bool(trip["cancelled"]),
            "contacts": [r["member_id"] for r in db.all(
                "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip["id"])],
            "going": [{"member_id": b["member_id"], "guest_name": b["guest_name"]}
                      for b in entries if b["status"] == "going"],
            "waiting": [{"member_id": b["member_id"], "guest_name": b["guest_name"],
                         "offered": bool(b["offered"])}
                        for b in entries if b["status"] == "waiting"],
            "reminded": sorted(reminded),
        })
    first = db.one("SELECT value FROM meta WHERE key = 'first_organiser_id'")
    return {
        "format_version": FORMAT_VERSION,
        "first_organiser_id": int(first["value"]) if first else None,
        "members": [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
                     "organiser": bool(m["organiser"]), "active": bool(m["active"]),
                     "erased": bool(m["erased"])} for m in people.values()],
        "trips": trips,
        "log": [{"at": e["at"], "action": e["action"], "trip_id": e["trip_id"],
                 "actor_id": e["actor_id"], "by": address(e["actor_id"]),
                 "member_id": e["member_id"], "member": address(e["member_id"])}
                for e in db.all("SELECT * FROM log ORDER BY id")],
        "mail_failures": [f for f in app.mail.failures() if f["kind"] != "login"],
    }


def load_file(app, path):
    """Fill an empty server from an export. Call inside a transaction."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if data["format_version"] != FORMAT_VERSION:
            raise ValueError("unknown format_version")
        _load(app, data)
    except Exception as error:
        raise BadSetting(f"IMPORT_FILE: cannot load {path!r}: {error!r}") from None


def _load(app, data):
    db = app.db
    for m in data["members"]:
        db.run("INSERT INTO members (id, email, email_key, name, phone, organiser, active, erased)"
               " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
               m["id"], m["email"], None if m["erased"] else validate.email_key(m["email"]),
               m["name"], m["phone"], int(m["organiser"]), int(m["active"]), int(m["erased"]))
    for trip in data["trips"]:
        db.run("INSERT INTO trips (id, title, starts_at, places, cancelled) VALUES (?, ?, ?, ?, ?)",
               trip["id"], trip["title"], clock.text(clock.parse(trip["starts_at"])),
               trip["places"], int(trip["cancelled"]))
        for member_id in trip["contacts"]:
            db.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip["id"], member_id)
        for status in ("going", "waiting"):     # keeps the waiting order
            for entry in trip[status]:
                db.run("INSERT INTO bookings (trip_id, member_id, status, guest_name, offered)"
                       " VALUES (?, ?, ?, ?, ?)", trip["id"], entry["member_id"], status,
                       entry["guest_name"], int(entry.get("offered", False)))
        for member_id in trip.get("reminded", []):
            db.run("INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)",
                   trip["id"], member_id)
    for e in data["log"]:
        db.run("INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
               e["at"], e["actor_id"], e["action"], e["member_id"], e["trip_id"])
    for failure in data["mail_failures"]:
        # Listed for the organisers, never sent again (the body isn't exported).
        db.run("INSERT INTO mail (uid, to_address, subject, body, kind, created_at, next_attempt,"
               " attempts, last_error, gave_up) VALUES ('imported', ?, ?, '', ?, ?, ?, ?, ?, 1)",
               failure["to"], failure["subject"], failure["kind"], failure["created_at"],
               failure["created_at"], failure["attempts"], failure["last_error"])
    if data.get("first_organiser_id") is not None:
        db.run("INSERT INTO meta (key, value) VALUES ('first_organiser_id', ?)",
               str(data["first_organiser_id"]))
