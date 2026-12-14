"""Members, login links and sessions."""
import hashlib
import secrets

from . import mail, rules
from .errors import Refused

LINK_LASTS = 30 * 60
LINKS_PER_HOUR = 5
OFFICER_SESSION = 8 * 3600  # treasurers and the examiner
MEMBER_SESSION = 30 * 24 * 3600


def _hash(token):
    """Only hashes are stored, so a copy of the database logs nobody in."""
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _by_email(db, address):
    return db.execute("SELECT * FROM members WHERE email_key = ?",
                      (address.casefold(),)).fetchone()


def treasurers(db):
    return db.execute("SELECT * FROM members WHERE treasurer AND active ORDER BY id").fetchall()


def create_first_treasurer(db, address):
    """On the very first start only; later changes are made through the service."""
    if db.execute("SELECT 1 FROM members").fetchone():
        return
    address = rules.email(address)
    db.execute("INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, ?, 1)",
               (address, address.casefold(), address))


def _tell_of_treasurer_change(db, actor, person, what):
    recipients = [row["email"] for row in treasurers(db)]
    if person["email"] not in recipients:
        recipients.append(person["email"])
    for address in recipients:
        mail.queue(db, address, "Garden claims: treasurers changed",
                   f"{actor['name']} {what} {person['name']} ({person['email']}) "
                   "as a treasurer.", "treasurer_change")


def add(db, actor, body):
    address = rules.email(body.get("email"))
    name = rules.text(body.get("name"), "name", 100, one_line=True).strip()
    treasurer = rules.flag(body, "treasurer")
    examiner = rules.flag(body, "examiner")
    if treasurer and examiner:
        raise Refused(400, "the examiner cannot also be a treasurer")
    existing = _by_email(db, address)
    if existing and existing["active"]:
        raise Refused(409, "someone already has that email address")
    values = (address, address.casefold(), name, treasurer, examiner)
    if existing:  # someone who left: the same person, with their old claims
        member_id = existing["id"]
        db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?, "
                   "examiner = ?, active = 1 WHERE id = ?", values + (member_id,))
    else:
        member_id = db.execute(
            "INSERT INTO members (email, email_key, name, treasurer, examiner) "
            "VALUES (?, ?, ?, ?, ?)", values).lastrowid
    if treasurer:
        _tell_of_treasurer_change(db, actor, _by_email(db, address), "added")
    return member_id


def remove(db, actor, member_id):
    person = db.execute("SELECT * FROM members WHERE id = ? AND active", (member_id,)).fetchone()
    if not person:
        raise Refused(404, "no such member")
    if person["treasurer"] and len(treasurers(db)) == 1:
        raise Refused(409, "the last treasurer cannot be removed")
    db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    db.execute("UPDATE login_tokens SET usable = 0 WHERE member_id = ?", (member_id,))
    mail.cancel_login_mail(db, member_id)
    if person["treasurer"]:
        _tell_of_treasurer_change(db, actor, person, "removed")


def listing(db):
    return [{"id": row["id"], "name": row["name"], "email": row["email"],
             "treasurer": bool(row["treasurer"]), "examiner": bool(row["examiner"]),
             "removed": not row["active"]}
            for row in db.execute("SELECT * FROM members ORDER BY id")]


def request_link(db, now, base_url, body):
    address = rules.email(body.get("email"))
    person = _by_email(db, address)
    if not person or not person["active"]:
        raise Refused(404, "That address is not on the member list. Please ask the treasurer.")
    when = now.timestamp()
    recent = db.execute(
        "SELECT COUNT(*) FROM login_tokens WHERE member_id = ? AND requested_at > ?",
        (person["id"], when - 3600)).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        raise Refused(429, "Too many login links asked for. Please try again in an hour.")
    # Only the newest link works.
    db.execute("UPDATE login_tokens SET usable = 0 WHERE member_id = ?", (person["id"],))
    mail.cancel_login_mail(db, person["id"])
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO login_tokens (token_hash, member_id, requested_at) VALUES (?, ?, ?)",
               (_hash(token), person["id"], when))
    mail.queue(db, person["email"], "Your garden claims login link",
               f"Use this link to log in:\n\n{base_url}/login?token={token}\n\n"
               "It works once, for 30 minutes.", "login", login_member_id=person["id"])


def log_in(db, now, body):
    token = body.get("token")
    when = now.timestamp()
    row = None
    if isinstance(token, str):
        row = db.execute(
            "SELECT m.*, t.token_hash, t.requested_at FROM login_tokens t "
            "JOIN members m ON m.id = t.member_id "
            "WHERE t.token_hash = ? AND t.usable AND m.active", (_hash(token),)).fetchone()
    if not row or when >= row["requested_at"] + LINK_LASTS:
        raise Refused(401, "that login link is no longer good; please ask for a new one")
    db.execute("UPDATE login_tokens SET usable = 0 WHERE token_hash = ?", (row["token_hash"],))
    session = secrets.token_urlsafe(32)
    lasts = OFFICER_SESSION if row["treasurer"] or row["examiner"] else MEMBER_SESSION
    db.execute("INSERT INTO sessions (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
               (_hash(session), row["id"], when + lasts))
    return {"session": session, "member_id": row["id"],
            "treasurer": bool(row["treasurer"]), "examiner": bool(row["examiner"])}


def authenticate(db, now, header):
    """The member behind an `Authorization: Bearer ...` header."""
    scheme, _, session = (header or "").partition(" ")
    row = None
    if scheme.lower() == "bearer" and session:
        row = db.execute(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.token_hash = ? AND s.expires_at > ? AND m.active",
            (_hash(session.strip()), now.timestamp())).fetchone()
    if not row:
        raise Refused(401, "please log in")
    return row


def log_out(db, header):
    db.execute("DELETE FROM sessions WHERE token_hash = ?",
               (_hash(header.partition(" ")[2].strip()),))
