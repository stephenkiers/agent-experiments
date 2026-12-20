"""Members, organisers, login links and sessions."""
import hashlib
import re
import secrets
from datetime import timedelta

from . import booking, mail
from .common import Refused, format_time

LINK = "https://club.example/login?token="
LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)
LINKS_PER_HOUR = 3
FORMER = "Former member"
EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+')


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).casefold()


def clean_email(value):
    address = "".join(value.split()) if isinstance(value, str) else ""
    if len(address) > 254 or not EMAIL.fullmatch(address):
        raise Refused(400, "Please give a valid email address.")
    return address


def _name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise Refused(400, "Please give a name of up to 200 characters.")
    return " ".join(value.split())


def _phone(value):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > 50:
        raise Refused(400, "Please give the phone number as text.")
    return value.strip()


def _flag(value):
    if not isinstance(value, bool):
        raise Refused(400, "Organiser must be true or false.")
    return value


def find(work, member_id):
    row = work.conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if row is None:
        raise Refused(404, "That member could not be found.")
    return row


def find_active(work, member_id):
    row = find(work, member_id)
    if not row["active"]:
        raise Refused(409, "That person is no longer a member.")
    return row


def _by_email(work, address):
    return work.conn.execute("SELECT * FROM members WHERE email_key = ?",
                             (email_key(address),)).fetchone()


def shape(row):
    return {"id": row["id"], "email": row["email"], "name": row["name"], "phone": row["phone"],
            "organiser": bool(row["organiser"]), "active": bool(row["active"])}


def everyone(work):
    return [shape(r) for r in work.conn.execute("SELECT * FROM members ORDER BY id")]


def add(work, body, welcome=True):
    """Add a member, or switch a removed one back on with their history."""
    address = clean_email(body.get("email"))
    name, phone = _name(body.get("name")), _phone(body.get("phone"))
    organiser = _flag(body.get("organiser", False))
    old = _by_email(work, address)
    if old is not None and old["active"]:
        raise Refused(409, "There is already a member with that email address.")
    if old is not None:
        member_id = old["id"]
        work.conn.execute(
            "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 "
            "WHERE id = ?", (address, name, phone, organiser, member_id))
    else:
        member_id = work.conn.execute(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?,?,?,?,?)",
            (address, email_key(address), name, phone, organiser)).lastrowid
    work.record("member_add", member_id)
    if welcome:
        mail.queue(work, "welcome", find(work, member_id))
    return member_id


def seed_first_organiser(work, address):
    """Once only, on the first start, so a removed organiser stays removed."""
    if work.conn.execute("SELECT 1 FROM meta WHERE key = 'seeded'").fetchone():
        return
    address = clean_email(address)
    row = _by_email(work, address)
    if row is None:
        work.conn.execute(
            "INSERT INTO members (email, email_key, name, organiser) VALUES (?,?,?,1)",
            (address, email_key(address), "Organiser"))
    else:
        work.conn.execute("UPDATE members SET organiser = 1, active = 1 WHERE id = ?",
                          (row["id"],))
    work.conn.execute("INSERT INTO meta VALUES ('seeded', '1')")


def _keep_an_organiser(work, member):
    if member["organiser"] and member["active"] and not work.conn.execute(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?",
            (member["id"],)).fetchone():
        raise Refused(409, "The club must have at least one organiser. "
                           "Make someone else an organiser first.")


def update(work, member_id, body):
    member = find(work, member_id)
    if not member["active"]:      # removed, which includes erased
        raise Refused(404, "That member could not be found.")
    changes = {}
    if "name" in body:
        changes["name"] = _name(body["name"])
    if "phone" in body:
        changes["phone"] = _phone(body["phone"])
    if "email" in body:
        address = clean_email(body["email"])
        other = _by_email(work, address)
        if other is not None and other["id"] != member_id:
            raise Refused(409, "Another member record already has that email address.")
        if email_key(address) != member["email_key"]:
            _leave_old_address(work, member_id, address)
        changes.update(email=address, email_key=email_key(address))
    if "organiser" in body:
        changes["organiser"] = _flag(body["organiser"])
        if not changes["organiser"]:
            _keep_an_organiser(work, member)
            work.conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    # Column names come from the fixed keys above, never from the request.
    for column, value in changes.items():
        work.conn.execute(f"UPDATE members SET {column} = ? WHERE id = ?", (value, member_id))
    work.record("member_update", member_id)
    return shape(find(work, member_id))


def _leave_old_address(work, member_id, new_address):
    """Cancel login links sent to the old address and redirect mail still waiting."""
    work.conn.execute("DELETE FROM tokens WHERE member_id = ? AND kind = 'link'", (member_id,))
    # A waiting login email holds a link that no longer works, so it isn't sent at all.
    work.conn.execute("UPDATE mail SET done = 1 WHERE member_id = ? AND kind = 'login' "
                      "AND NOT done AND NOT gave_up", (member_id,))
    work.conn.execute("UPDATE mail SET recipient = ? WHERE member_id = ? "
                      "AND NOT done AND NOT gave_up", (new_address, member_id))


def _switch_off(work, member):
    _keep_an_organiser(work, member)
    member_id = member["id"]
    work.conn.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    work.conn.execute("DELETE FROM tokens WHERE member_id = ?", (member_id,))
    work.conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    work.conn.execute("UPDATE mail SET done = 1 WHERE member_id = ?", (member_id,))
    rows = work.conn.execute(
        "SELECT b.*, t.cancelled FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ?",
        (member_id, format_time(work.now))).fetchall()
    for row in rows:
        if row["cancelled"]:
            # It may be reopened. Nothing to pass on or tell anyone until then.
            work.conn.execute("DELETE FROM bookings WHERE id = ?", (row["id"],))
        else:
            booking.release(work, booking.get_trip(work, row["trip_id"]), row)


def remove(work, member_id):
    member = find(work, member_id)
    if member["active"]:
        work.record("member_remove", member_id)
        _switch_off(work, member)


def erase(work, member_id):
    """Forget who someone was, keeping an unnamed entry in past trips."""
    member = find(work, member_id)
    if member["erased"]:
        return
    work.record("member_erase", member_id)
    if member["active"]:
        _switch_off(work, member)
    work.conn.execute("DELETE FROM mail WHERE member_id = ?", (member_id,))
    work.conn.execute("DELETE FROM login_requests WHERE email_key = ?", (_digest(member["email_key"]),))
    work.conn.execute("UPDATE bookings SET guest_name = ? WHERE member_id = ? "
                      "AND guest_name IS NOT NULL", (FORMER, member_id))
    work.conn.execute(
        "UPDATE members SET email = '', email_key = NULL, name = ?, phone = '', "
        "organiser = 0, erased = 1 WHERE id = ?", (FORMER, member_id))


# --- logging in ---------------------------------------------------------------

def _digest(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _new_token(work, kind, member_id, life):
    token = secrets.token_urlsafe(32)
    work.conn.execute("DELETE FROM tokens WHERE expires_at <= ?", (format_time(work.now),))
    work.conn.execute("INSERT INTO tokens VALUES (?,?,?,?)",
                      (_digest(token), kind, member_id, format_time(work.now + life)))
    return token


def _token_owner(work, kind, token):
    return work.conn.execute(
        "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.kind = ? AND t.expires_at > ? AND m.active",
        (_digest(token), kind, format_time(work.now))).fetchone()


def request_link(work, address):
    """Email a login link. The caller can't tell whether anything was sent."""
    if not isinstance(address, str) or not email_key(address):
        raise Refused(400, "Please give your email address.")
    key = _digest(email_key(address))     # no need to keep strangers' addresses
    since = format_time(work.now - timedelta(hours=1))
    work.conn.execute("DELETE FROM login_requests WHERE at <= ?", (since,))
    recent = work.conn.execute("SELECT COUNT(*) FROM login_requests WHERE email_key = ?",
                               (key,)).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        return
    work.conn.execute("INSERT INTO login_requests VALUES (?, ?)", (key, format_time(work.now)))
    member = _by_email(work, address)
    if member is not None and member["active"]:
        token = _new_token(work, "link", member["id"], LINK_LIFE)
        mail.queue(work, "login", member, link=LINK + token)


def log_in(work, token):
    member = _token_owner(work, "link", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "That login link doesn't work any more. Please ask for a new one.")
    return {"session": _new_token(work, "session", member["id"], SESSION_LIFE),
            "member_id": member["id"], "organiser": bool(member["organiser"])}


def session_member(work, session):
    member = _token_owner(work, "session", session)
    if member is None:
        raise Refused(401, "Please log in.")
    return member


def log_out(work, session):
    work.conn.execute("DELETE FROM tokens WHERE hash = ?", (_digest(session),))


def log_out_everywhere(work, member_id):
    """Also cancels unused login links, in case the lost phone holds one."""
    work.conn.execute("DELETE FROM tokens WHERE member_id = ?", (member_id,))
