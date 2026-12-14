"""The membership list."""

from . import bookings, clock, messages, validate
from .errors import Refused


def get(work, member_id, active_only=True):
    member = work.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None or (active_only and not member["active"]):
        raise Refused(404, "No such member")
    return member


def by_email(work, key):
    return work.one("SELECT * FROM members WHERE email_key = ?", key)


def listing(work):
    return [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in work.all("SELECT * FROM members ORDER BY name, id")]


def add(work, body):
    """Add a member.  Adding the address of someone who was switched off brings
    them back, with the same id and history."""
    address, key = validate.email(body.get("email"))
    name = validate.text(body.get("name"), "name")
    phone = validate.text(body.get("phone"), "phone", required=False, longest=40)
    organiser = validate.flag(body.get("organiser", False), "organiser")
    old = by_email(work, key)
    if old is None:
        return work.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) "
            "VALUES (?, ?, ?, ?, ?)", address, key, name, phone, organiser).lastrowid
    if old["active"]:
        raise Refused(409, "There is already a member with that email address")
    work.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, "
             "active = 1 WHERE id = ?", address, name, phone, organiser, old["id"])
    return old["id"]


def update(work, actor, member_id, body):
    """Organisers can change anyone; members their own name and phone."""
    if not actor["organiser"]:
        if actor["id"] != member_id or set(body) - {"name", "phone"}:
            raise Refused(403, "You can change only your own name and phone number")
    member = dict(get(work, member_id))
    if "name" in body:
        member["name"] = validate.text(body["name"], "name")
    if "phone" in body:
        member["phone"] = validate.text(body["phone"], "phone", required=False, longest=40)
    if "email" in body:
        address, key = validate.email(body["email"])
        other = by_email(work, key)
        if other is not None and other["id"] != member_id:
            raise Refused(409, "There is already a member with that email address")
        if key != member["email_key"]:
            # Login links already sent went to the old address.
            work.run("DELETE FROM tokens WHERE kind = 'login' AND member_id = ?", member_id)
        member["email"], member["email_key"] = address, key
    if "organiser" in body:
        organiser = validate.flag(body["organiser"], "organiser")
        if member["organiser"] and not organiser:
            _require_another_organiser(work, member_id)
            _drop_as_contact(work, member_id, actor)
        member["organiser"] = organiser
    work.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, "
             "organiser = ? WHERE id = ?", member["email"], member["email_key"],
             member["name"], member["phone"], member["organiser"], member_id)


def remove(work, actor, member_id):
    """Switch a member off and pass on their places on trips still to come."""
    member = get(work, member_id, active_only=False)
    if not member["active"]:
        return
    if member["organiser"]:
        _require_another_organiser(work, member_id)
        _drop_as_contact(work, member_id, actor)
    work.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    work.run("DELETE FROM tokens WHERE member_id = ?", member_id)
    titles = bookings.release_all(work, member_id)
    if titles:
        messages.membership_ended(work, member, titles)


def ensure_organiser(work, address):
    """Make sure the club is never without an organiser who can log in."""
    if work.one("SELECT 1 FROM members WHERE organiser AND active"):
        return
    if not address:
        raise SystemExit("Set ORGANISER_EMAIL to the first organiser's email address")
    try:
        address, key = validate.email(address)
    except Refused:
        raise SystemExit("ORGANISER_EMAIL is not an email address")
    old = by_email(work, key)
    if old is None:
        add(work, {"email": address, "name": "Organiser", "organiser": True})
    else:
        work.run("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", old["id"])


def _require_another_organiser(work, member_id):
    if not work.one("SELECT 1 FROM members WHERE organiser AND active AND id != ?", member_id):
        raise Refused(409, "The club needs at least one organiser; appoint another first")


def _drop_as_contact(work, member_id, actor):
    """Take someone off the contacts of trips to come.  A trip left with none gets
    the organiser making the change, or another one if that is the same person."""
    replacement_id = actor["id"]
    if replacement_id == member_id:
        replacement_id = work.one(
            "SELECT id FROM members WHERE organiser AND active AND id != ? ORDER BY id",
            member_id)["id"]
    trips = work.all(
        "SELECT t.id FROM trips t JOIN contacts c ON c.trip_id = t.id "
        "WHERE c.member_id = ? AND t.starts_at > ?", member_id, clock.stored(work.now))
    for trip in trips:
        work.run("DELETE FROM contacts WHERE trip_id = ? AND member_id = ?",
                 trip["id"], member_id)
        if not work.one("SELECT 1 FROM contacts WHERE trip_id = ?", trip["id"]):
            work.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)",
                     trip["id"], replacement_id)
