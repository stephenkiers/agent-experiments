"""Taking everything out (``GET /export``) and loading it into a new server (``IMPORT_FILE``).

The export is one JSON object holding members, trips (with contacts, who is
going and the waiting order), the organisers' log, failed mail and which
reminders have gone. It leaves out login links, sessions, settings and email
wording: whoever moves the service copies config.json and templates/ across,
and members log in again.

An import only fills an empty server and never resends old email.
"""

import json

from .clock import normalise_time
from .mailer import failure_rows

FORMAT_VERSION = 1


class TransferError(Exception):
    pass


def export_all(club):
    q = club.q
    members = [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
                "organiser": bool(m["organiser"]), "active": bool(m["active"]), "erased": bool(m["erased"]),
                "created_at": m["created_at"]}
               for m in q("SELECT * FROM members ORDER BY id")]
    trips = []
    for t in q("SELECT * FROM trips ORDER BY id"):
        rows = q("SELECT * FROM bookings WHERE trip_id = ? ORDER BY queue_seq", t["id"])

        def entry(b):
            return {"member_id": b["member_id"], "guest_name": b["guest_name"], "joined_at": b["joined_at"]}
        trips.append({
            "id": t["id"], "title": t["title"], "starts_at": t["starts_at"], "places": t["places"],
            "cancelled": bool(t["cancelled"]), "created_by": t["created_by"], "created_at": t["created_at"],
            "contacts": [c["member_id"] for c in
                         q("SELECT member_id FROM trip_contacts WHERE trip_id = ? ORDER BY position", t["id"])],
            "going": [entry(b) for b in rows if b["status"] == "going"],
            "waiting": [entry(b) for b in rows if b["status"] == "waiting"],
        })
    log = []
    for r in q("SELECT * FROM log ORDER BY id"):
        entry = club.log_view(r)
        entry.update({"by_id": r["by_id"], "member_id": r["member_id"]})
        log.append(entry)
    failures = [{"to": r["to_addr"], "subject": r["subject"], "body": r["body"], "kind": r["kind"],
                 "reply_to": json.loads(r["reply_to"]) if r["reply_to"] else None, "trip_id": r["trip_id"],
                 "created_at": r["created_at"], "attempts": r["attempts"], "last_error": r["last_error"],
                 "gave_up": r["status"] != "pending"}
                for r in failure_rows(club.db, include_login=False)]
    reminders = [dict(r) for r in q("SELECT trip_id, member_id, starts_at, sent_at FROM reminders_sent")]
    return {
        "format_version": FORMAT_VERSION,
        "exported_at": club.now_str(),
        "members": members,
        "trips": trips,
        "log": log,
        "mail_failures": failures,
        "reminders_sent": reminders,
    }


def import_all(conn, path, now_str):
    """Load an export into an empty database (inside the caller's transaction)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise TransferError(f"IMPORT_FILE {path!r} can't be read as JSON: {e}")
    if not isinstance(data, dict) or data.get("format_version") != FORMAT_VERSION:
        raise TransferError(f"IMPORT_FILE {path!r} is not a format_version {FORMAT_VERSION} export")
    try:
        for m in data["members"]:
            conn.execute(
                "INSERT INTO members (id, email, name, phone, organiser, active, erased, created_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (int(m["id"]), m.get("email"), m.get("name"), m.get("phone") or "",
                 int(bool(m.get("organiser"))), int(bool(m.get("active", True))),
                 int(bool(m.get("erased"))), m.get("created_at") or now_str))
        for t in data["trips"]:
            conn.execute(
                "INSERT INTO trips (id, title, starts_at, places, cancelled, created_by, created_at)"
                " VALUES (?,?,?,?,?,?,?)",
                (int(t["id"]), t["title"], normalise_time(t["starts_at"]), int(t["places"]),
                 int(bool(t.get("cancelled"))), t.get("created_by"), t.get("created_at") or now_str))
            for pos, member_id in enumerate(t.get("contacts", [])):
                conn.execute("INSERT INTO trip_contacts (trip_id, member_id, position) VALUES (?,?,?)",
                             (t["id"], member_id, pos))
            seq = 0
            for status in ("going", "waiting"):  # the waiting list keeps its order
                for b in t.get(status, []):
                    seq += 1
                    conn.execute(
                        "INSERT INTO bookings (trip_id, member_id, status, guest_name, queue_seq, joined_at)"
                        " VALUES (?,?,?,?,?,?)",
                        (t["id"], b["member_id"], status, b.get("guest_name"), seq, b.get("joined_at") or now_str))
        for e in data.get("log", []):
            conn.execute("INSERT INTO log (at, by_id, action, member_id, trip_id, details) VALUES (?,?,?,?,?,?)",
                         (e["at"], e.get("by_id"), e["action"], e.get("member_id"), e.get("trip_id"),
                          e.get("details")))
        for r in data.get("reminders_sent", []):
            conn.execute("INSERT OR IGNORE INTO reminders_sent (trip_id, member_id, starts_at, sent_at)"
                         " VALUES (?,?,?,?)", (r["trip_id"], r["member_id"], r["starts_at"], r["sent_at"]))
        for f in data.get("mail_failures", []):
            # Kept for the record only; old mail is never resent after a move.
            conn.execute(
                "INSERT INTO mail (to_addr, subject, body, kind, reply_to, trip_id, created_at, status,"
                " attempts, last_error, next_attempt_at) VALUES (?,?,?,?,?,?,?,'failed',?,?,?)",
                (f["to"], f["subject"], f.get("body") or "", f["kind"],
                 json.dumps(f["reply_to"]) if f.get("reply_to") is not None else None, f.get("trip_id"),
                 f["created_at"], max(1, int(f.get("attempts") or 1)), f.get("last_error") or "not sent",
                 f["created_at"]))
    except (KeyError, TypeError, ValueError) as e:
        raise TransferError(f"IMPORT_FILE {path!r} is incomplete or damaged: {e!r}")
    except Exception as e:  # e.g. sqlite3.IntegrityError
        raise TransferError(f"IMPORT_FILE {path!r} could not be loaded: {e}")
