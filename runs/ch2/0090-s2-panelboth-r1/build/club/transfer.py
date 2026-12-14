"""Everything out as one JSON file (GET /export), and into an empty server (IMPORT_FILE)."""
import json
import uuid

from . import clock, mail, validate

FORMAT_VERSION = 1


def log_entries(tx, with_ids=False):
    rows = tx.all("SELECT l.*, a.email AS by_email, a.erased AS by_erased, m.email AS email,"
                  " m.erased AS erased FROM log l JOIN members a ON a.id = l.by_id"
                  " LEFT JOIN members m ON m.id = l.member_id ORDER BY l.id")
    entries = []
    for row in rows:
        entry = {"at": row["at"], "action": row["action"], "trip_id": row["trip_id"],
                 "by": "Former member" if row["by_erased"] else row["by_email"],
                 "member": "Former member" if row["erased"] else row["email"]}
        if with_ids:
            entry.update(by_id=row["by_id"], member_id=row["member_id"])
        entries.append(entry)
    return entries


def export(tx):
    members = [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
                "organiser": bool(m["organiser"]), "active": bool(m["active"]),
                "erased": bool(m["erased"])}
               for m in tx.all("SELECT * FROM members ORDER BY id")]
    trips = []
    for trip in tx.all("SELECT * FROM trips ORDER BY id"):
        entry = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
                 "places": trip["places"], "cancelled": bool(trip["cancelled"])}
        for key, table in (("contacts", "contacts"), ("reminded", "reminders")):
            entry[key] = [r[0] for r in tx.all(
                "SELECT member_id FROM %s WHERE trip_id = ? ORDER BY member_id" % table,
                trip["id"])]
        for status in ("going", "waiting"):
            entry[status] = [
                {"member_id": b["member_id"], "guest_name": b["guest_name"],
                 "order": b["id"], "offer_sent": bool(b["offer_sent"])}
                for b in tx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = ?"
                                " ORDER BY id", trip["id"], status)]
        trips.append(entry)
    return {"format_version": FORMAT_VERSION, "exported_at": tx.now, "members": members,
            "trips": trips, "log": log_entries(tx, with_ids=True),
            "mail_failures": [f for f in mail.failures(tx, include_body=True)
                              if f["kind"] != "login"]}


def load(tx, path):
    """Fill an empty database. Any problem raises, and nothing is kept."""
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if data.get("format_version") != FORMAT_VERSION:
        raise ValueError("this is not a version %d export" % FORMAT_VERSION)
    for m in data["members"]:
        email = m["email"]
        tx.run("INSERT INTO members (id, email, email_key, name, phone, organiser, active, erased)"
               " VALUES (?,?,?,?,?,?,?,?)", m["id"], email,
               validate.email_key(email) if email else None, m["name"], m["phone"],
               int(m["organiser"]), int(m["active"]), int(m["erased"]))
    queue = []
    for t in data["trips"]:
        tx.run("INSERT INTO trips (id, title, starts_at, places, cancelled) VALUES (?,?,?,?,?)",
               t["id"], t["title"], clock.stamp(clock.parse(t["starts_at"])), t["places"],
               int(t["cancelled"]))
        for member_id in t["contacts"]:
            tx.run("INSERT INTO contacts VALUES (?, ?)", t["id"], member_id)
        for member_id in t["reminded"]:
            tx.run("INSERT INTO reminders VALUES (?, ?)", t["id"], member_id)
        for status in ("going", "waiting"):
            queue += [(b["order"], t["id"], b["member_id"], status, b["guest_name"],
                       int(b["offer_sent"])) for b in t[status]]
    for row in sorted(queue, key=lambda r: r[0]):
        tx.run("INSERT INTO bookings (id, trip_id, member_id, status, guest_name, offer_sent)"
               " VALUES (?,?,?,?,?,?)", *row)
    for entry in data["log"]:
        tx.run("INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
               entry["at"], entry["by_id"], entry["action"], entry["member_id"], entry["trip_id"])
    for f in data["mail_failures"]:
        # Kept as a record only: old emails are never sent again.
        tx.run("INSERT INTO mail (uid, recipient, member_id, trip_id, kind, subject, body,"
               " reply_to, created_at, next_attempt_at, attempts, last_error, gave_up)"
               " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)", uuid.uuid4().hex, f["to"], f["member_id"],
               f["trip_id"], f["kind"], f["subject"], f["body"],
               json.dumps(f["reply_to"]) if f["reply_to"] else None, f["created_at"],
               f["created_at"], f["attempts"], f["last_error"])
    if not tx.one("SELECT 1 FROM members WHERE organiser = 1 AND active = 1"):
        raise ValueError("the file has no current organiser")
