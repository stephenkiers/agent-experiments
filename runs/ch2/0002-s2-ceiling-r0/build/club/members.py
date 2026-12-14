"""Adding, listing and removing members."""

from . import fields, places, timers
from .errors import Refused


def find(service, member_id, active_only=True):
    member = service.db.one("SELECT * FROM members WHERE id = ?",
                            fields.whole_number(member_id, "member number", high=2**62))
    if member is None:
        raise Refused(404, "We could not find that member.")
    if active_only and not member["active"]:
        raise Refused(409, "That person is no longer a member of the club.")
    return member


def by_email(service, address):
    """The current member with this address, or None."""
    return service.db.one("SELECT * FROM members WHERE email_key = ? AND active = 1",
                          fields.email_key(address))


def insert(service, address, name, phone, organiser):
    return service.db.run(
        "INSERT INTO members (email, email_key, name, phone, organiser, active) "
        "VALUES (?, ?, ?, ?, ?, 1)",
        address, fields.email_key(address), name, phone, int(organiser))


def add(service, actor, body, now):
    address = fields.email(body)
    name = fields.text(body, "name", "name")
    phone = fields.text(body, "phone", "phone number", required=False, limit=50)
    organiser = fields.flag(body, "organiser", "organiser")

    existing = service.db.one("SELECT * FROM members WHERE email_key = ?",
                              fields.email_key(address))
    if existing and existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    if existing:  # someone who left has come back: same record, so history stays joined
        service.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, "
                       "active = 1 WHERE id = ?",
                       address, name, phone, int(organiser), existing["id"])
        member_id = existing["id"]
    else:
        member_id = insert(service, address, name, phone, organiser)
    service.record(now, actor, "added member", find(service, member_id))
    return member_id


def listing(service):
    return [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
             "organiser": bool(m["organiser"])}
            for m in service.db.all("SELECT * FROM members WHERE active = 1 ORDER BY name, id")]


def remove(service, actor, member_id, now):
    """Switch a member off and pass on their places on trips that have not started."""
    member = find(service, member_id, active_only=False)
    if not member["active"]:
        return
    if member["organiser"] and service.db.one(
            "SELECT COUNT(*) AS n FROM members WHERE organiser = 1 AND active = 1")["n"] == 1:
        raise Refused(409, "The club needs at least one organiser, so add another one first.")

    db = service.db
    db.run("UPDATE members SET active = 0 WHERE id = ?", member["id"])
    for table in ("sessions", "login_tokens", "contacts"):
        db.run(f"DELETE FROM {table} WHERE member_id = ?", member["id"])
    upcoming = db.all("SELECT t.id FROM bookings b JOIN trips t ON t.id = b.trip_id "
                      "WHERE b.member_id = ? AND t.starts_at > ?", member["id"], now)
    for trip in upcoming:
        db.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
               trip["id"], member["id"])
        places.places_freed(db, trip["id"])
        timers.refresh(service, trip["id"], now)
    service.record(now, actor, "removed member", member)
