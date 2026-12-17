"""Taking everything out as one file, and filling a new server from it."""
import json
import uuid

from . import clock, validate

FORMAT_VERSION = 1


def _log_rows(club):
    return club.db.all(
        "SELECT l.*, a.email AS by_email, a.erased AS by_erased, "
        "m.email AS member_email, m.erased AS member_erased FROM log l "
        "LEFT JOIN members a ON a.id = l.actor_id "
        "LEFT JOIN members m ON m.id = l.member_id ORDER BY l.id")


def _who(email, erased):
    return "Former member" if erased else email


def log_entries(club):
    return [{"at": club.local(r["at"]), "by": _who(r["by_email"], r["by_erased"]),
             "action": r["action"], "member": _who(r["member_email"], r["member_erased"]),
             "trip_id": r["trip_id"]} for r in _log_rows(club)]


def _failed_mail(club):
    return club.db.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")


def failures(club):
    """Without the body, so that login links are not exposed."""
    return [{"to": m["to_addr"], "subject": m["subject"], "kind": m["kind"],
             "created_at": club.local(m["created_at"]), "attempts": m["attempts"],
             "last_error": m["last_error"], "gave_up": bool(m["gave_up"])}
            for m in _failed_mail(club)]


def export(club):
    db = club.db
    trips = []
    for t in db.all("SELECT * FROM trips ORDER BY id"):
        rows = db.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY seq", t["id"])

        def people(state):
            return [{"member_id": b["member_id"], "guest_name": b["guest_name"]}
                    for b in rows if b["state"] == state]

        reminded = db.all("SELECT member_id FROM reminders WHERE trip_id = ? AND time_version = ? "
                          "ORDER BY member_id", t["id"], t["time_version"])
        trips.append({
            "id": t["id"], "title": t["title"], "starts_at": t["starts_at"], "places": t["places"],
            "cancelled": bool(t["cancelled"]), "place_freed": bool(t["place_freed"]),
            "contacts": [r["member_id"] for r in db.all(
                "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", t["id"])],
            "going": people("going"), "waiting": people("waiting"),
            "reminded": [r["member_id"] for r in reminded]})
    return {
        "format_version": FORMAT_VERSION,
        "members": [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
                     "organiser": bool(m["organiser"]), "active": bool(m["active"]),
                     "erased": bool(m["erased"])}
                    for m in db.all("SELECT * FROM members ORDER BY id")],
        "trips": trips,
        "log": [{**entry, "by_id": r["actor_id"], "member_id": r["member_id"]}
                for entry, r in zip(log_entries(club), _log_rows(club))],
        "mail_failures": [
            {"to": m["to_addr"], "subject": m["subject"], "kind": m["kind"],
             "created_at": m["created_at"], "attempts": m["attempts"],
             "last_error": m["last_error"], "gave_up": bool(m["gave_up"]),
             "member_id": m["member_id"], "trip_id": m["trip_id"]}
            for m in _failed_mail(club) if m["kind"] != "login"],
    }


def load(club, path):
    """Fill an empty database. Run inside a transaction, so it is all or nothing.

    Nothing is mailed: failed mail comes back only as a record, and reminders
    already sent are remembered.
    """
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if data.get("format_version") != FORMAT_VERSION:
        raise ValueError("not an export file of a version this server understands")
    db = club.db
    for m in data["members"]:
        db.insert("members", id=m["id"], name=m["name"], email=m["email"],
                  email_key=validate.email_key(m["email"]) if m["email"] else None,
                  phone=m["phone"], organiser=int(m["organiser"]), active=int(m["active"]),
                  erased=int(m["erased"]))
    seq = 0
    for t in data["trips"]:
        db.insert("trips", id=t["id"], title=t["title"],
                  starts_at=clock.stamp(clock.parse(t["starts_at"])), places=t["places"],
                  cancelled=int(t["cancelled"]), place_freed=int(t["place_freed"]))
        for member_id in t["contacts"]:
            db.insert("contacts", trip_id=t["id"], member_id=member_id)
        for state in ("going", "waiting"):
            for b in t[state]:
                seq += 1
                db.insert("bookings", trip_id=t["id"], member_id=b["member_id"], state=state,
                          guest_name=b["guest_name"], seq=seq)
        for member_id in t["reminded"]:
            db.insert("reminders", trip_id=t["id"], member_id=member_id, time_version=1)
    for e in data["log"]:
        db.insert("log", at=clock.stamp(clock.parse(e["at"])), actor_id=e["by_id"],
                  action=e["action"], trip_id=e["trip_id"], member_id=e["member_id"])
    for m in data["mail_failures"]:
        db.insert("mail", uid=uuid.uuid4().hex, to_addr=m["to"], subject=m["subject"], body="",
                  kind=m["kind"], member_id=m["member_id"], trip_id=m["trip_id"],
                  created_at=m["created_at"], next_attempt=m["created_at"],
                  attempts=m["attempts"], last_error=m["last_error"], gave_up=1)
