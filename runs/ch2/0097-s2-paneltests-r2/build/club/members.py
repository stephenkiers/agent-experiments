"""Members, and logging in and out."""
import secrets
from datetime import timedelta

from . import places
from .bookings import remove_booking
from .clock import stamp
from .operation import Refused

LOGIN_URL = "https://club.example/login?token="


def email_key(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).lower()


def _email(value):
    if isinstance(value, str):
        address = "".join(value.split())
        name, at, domain = address.partition("@")
        if name and at and domain and "@" not in domain and len(address) <= 254 \
                and not any(c in address for c in ",;<>\"") and address.isprintable():
            return address
    raise Refused("A valid email address is needed", 400)


def _name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise Refused("A name is needed", 400)
    return " ".join(value.split())


def _phone(value):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > 50:
        raise Refused("phone must be text", 400)
    return value.strip()


def _flag(value):
    if not isinstance(value, bool):
        raise Refused("organiser must be true or false", 400)
    return value


def by_email(op, email):
    return op.db.one("SELECT * FROM members WHERE email_key = ?", email_key(email))


def active_member(op, member_id):
    member = op.member(member_id) if type(member_id) is int else None
    if member is None or not member["active"]:
        raise Refused("There is no such member", 404)
    return member


def ensure_first_organiser(op, email):
    """Only used while there are no members at all."""
    if op.db.one("SELECT 1 FROM members"):
        return
    address = _email(email)
    op.db.run("INSERT INTO members (email, email_key, name, phone, organiser, organiser_since) "
              "VALUES (?, ?, 'Organiser', '', 1, ?)", address, email_key(address), stamp(op.now))


def add(op, actor, body):
    """A removed member added again gets their old record back."""
    email = _email(body.get("email"))
    name, phone = _name(body.get("name")), _phone(body.get("phone"))
    organiser = _flag(body.get("organiser", False))
    existing = by_email(op, email)
    since = stamp(op.now) if organiser else None
    values = (email, email_key(email), name, phone, organiser, since)
    if existing is None:
        member_id = op.db.run("INSERT INTO members (email, email_key, name, phone, organiser, "
                              "organiser_since) VALUES (?, ?, ?, ?, ?, ?)", *values)
    elif not existing["active"]:
        member_id = existing["id"]
        op.db.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, "
                  "organiser = ?, organiser_since = ?, active = 1 WHERE id = ?",
                  *values, member_id)
    else:
        raise Refused("There is already a member with that email address")
    op.record(actor, "member_added", member_id=member_id,
              detail="as organiser" if organiser else "")
    return member_id


def _require_another_organiser(op, member):
    if member["organiser"] and not op.db.one(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?", member["id"]):
        raise Refused("The club must have at least one organiser")


def update(op, actor, member_id, body):
    member = active_member(op, member_id)
    changes = {}
    if "name" in body:
        changes["name"] = _name(body["name"])
    if "phone" in body:
        changes["phone"] = _phone(body["phone"])
    if "email" in body:
        changes["email"] = _email(body["email"])
        other = by_email(op, changes["email"])
        if other and other["id"] != member_id:
            raise Refused("That email address belongs to another member or a removed one")
        changes["email_key"] = email_key(changes["email"])
    if "organiser" in body:
        changes["organiser"] = _flag(body["organiser"])
    changes = {k: v for k, v in changes.items() if v != member[k]}

    if changes.get("organiser") is False:
        _require_another_organiser(op, member)
        op.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    elif changes.get("organiser"):
        changes["organiser_since"] = stamp(op.now)
    for column, value in changes.items():  # column names are the fixed ones above
        op.db.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
    if "email_key" in changes:
        sign_out_everywhere(op, member_id)
        op.withdraw(member_id, kinds=["login"])  # its link no longer works
    op.record(actor, "member_changed", member_id=member_id,
              detail="; ".join(f"{k}: {member[k]} -> {v}" for k, v in changes.items()
                               if k not in ("email_key", "organiser_since")))


def remove(op, actor, member_id):
    """Switch a member off. Past trips still show them."""
    member = active_member(op, member_id)
    _require_another_organiser(op, member)
    op.db.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    op.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    sign_out_everywhere(op, member_id)
    for booking in op.db.all("SELECT * FROM bookings WHERE member_id = ?", member_id):
        trip = places.trip_by_id(op.db, booking["trip_id"])
        if trip["cancelled"] or op.started(trip):
            continue
        remove_booking(op, trip, booking)
        op.record(actor, "taken_off", trip["id"], member_id,
                  "had a place" if booking["going"] else "was waiting")
        if booking["going"] and op.is_late(trip):
            op.notify_contacts(trip["id"], f"{member['name']} has left the club, so their "
                                           f"{places.size(booking)} place(s) are free.")
        places.update(op, trip["id"])
    op.withdraw(member_id)
    op.record(actor, "member_removed", member_id=member_id)


def listing(op, include_removed):
    return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in op.db.all("SELECT * FROM members ORDER BY name, id")
            if m["active"] or include_removed]


def request_link(op, email):
    """Says nothing about whether the address belongs to anyone."""
    if not isinstance(email, str) or not email_key(email):
        raise Refused("An email address is needed", 400)
    key = email_key(email)[:254]
    op.db.run("DELETE FROM login_requests WHERE at <= ?", stamp(op.now - timedelta(hours=1)))
    recent = op.db.one("SELECT COUNT(*) AS n FROM login_requests WHERE email_key = ?", key)["n"]
    if recent >= op.config["login_links_per_hour"]:
        return
    op.db.run("INSERT INTO login_requests VALUES (?, ?)", key, stamp(op.now))
    member = by_email(op, key)
    if member is None or not member["active"]:
        return
    token = secrets.token_urlsafe(24)
    days = op.config["login_link_days"]
    op.db.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
              token, member["id"], stamp(op.now + timedelta(days=days)))
    op.send("login", member, link=LOGIN_URL + token, days=days)


def log_in(op, token):
    row = op.db.one("SELECT * FROM login_tokens WHERE token = ? AND expires_at > ?",
                    token if isinstance(token, str) else "", stamp(op.now))
    if row is None:
        raise Refused("That link is no longer valid. Please ask for a new one.", 401)
    member = op.member(row["member_id"])
    session = secrets.token_urlsafe(32)
    op.db.run("INSERT INTO sessions VALUES (?, ?, ?)", session, member["id"],
              stamp(op.now + timedelta(days=op.config["session_days"])))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def authenticate(op, session):
    row = op.db.one("SELECT members.* FROM sessions JOIN members ON members.id = member_id "
                    "WHERE token = ? AND expires_at > ? AND active = 1", session, stamp(op.now))
    if row is None:
        raise Refused("Please log in", 401)
    return row


def log_out(op, session):
    op.db.run("DELETE FROM sessions WHERE token = ?", session)


def sign_out_everywhere(op, member_id):
    """Sessions and unused links both: a lost phone has the emails on it too."""
    op.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    op.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
