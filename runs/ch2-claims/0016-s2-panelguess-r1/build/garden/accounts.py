"""Members, login links and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import fields, mail
from .clock import stamp
from .errors import Refused

LINK_MINUTES = 30
LINKS_PER_HOUR = 5
SHORT_SESSION = timedelta(hours=8)  # treasurers and the examiner
MEMBER_SESSION = timedelta(days=30)


def _digest(token):
    """Only hashes of tokens are stored, so the database cannot be used to log in."""
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def create_first_treasurer(db, address):
    """Only on an empty database, so a removed first treasurer stays removed."""
    if db.execute("SELECT 1 FROM members").fetchone():
        return
    if not address:
        raise ValueError("TREASURER_EMAIL must be set the first time the server starts")
    try:
        address = fields.email(address)
    except Refused:
        raise ValueError("TREASURER_EMAIL is not a valid email address")
    db.execute("INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, ?, 1)",
               (address, fields.email_key(address), address))


# Logging in ----------------------------------------------------------------

def request_link(db, now, login_url, body):
    key = fields.email_key(fields.email(body.get("email")))
    member = db.execute("SELECT * FROM members WHERE email_key = ? AND NOT removed",
                        (key,)).fetchone()
    if not member:
        raise Refused(404, "That address is not on the members' list. Please ask the treasurer.")
    recent = db.execute("SELECT COUNT(*) FROM login_tokens WHERE email_key = ? AND created_at > ?",
                        (key, stamp(now - timedelta(hours=1)))).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        raise Refused(429, "Too many login links have been sent to that address. "
                           "Please try again later.")
    cancel_links(db, member["id"])  # only the newest link works
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO login_tokens (token_hash, member_id, email_key, created_at, expires_at)"
               " VALUES (?, ?, ?, ?, ?)",
               (_digest(token), member["id"], key, stamp(now),
                stamp(now + timedelta(minutes=LINK_MINUTES))))
    separator = "&" if "?" in login_url else "?"
    mail.login_link(db, member, f"{login_url}{separator}token={token}", LINK_MINUTES)


def log_in(db, now, body):
    token = body.get("token")
    row = None
    if isinstance(token, str):
        row = db.execute(
            "SELECT members.*, login_tokens.expires_at, login_tokens.token_hash"
            " FROM login_tokens JOIN members ON members.id = member_id"
            " WHERE token_hash = ? AND NOT dead AND NOT removed", (_digest(token),)).fetchone()
    if not row or stamp(now) >= row["expires_at"]:
        raise Refused(401, "That login link is no longer good. Please ask for a new one.")
    db.execute("UPDATE login_tokens SET dead = 1 WHERE token_hash = ?", (row["token_hash"],))
    session = secrets.token_urlsafe(32)
    lifetime = SHORT_SESSION if row["treasurer"] or row["examiner"] else MEMBER_SESSION
    db.execute("INSERT INTO sessions (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
               (_digest(session), row["id"], stamp(now + lifetime)))
    return {"session": session, "member_id": row["id"],
            "treasurer": bool(row["treasurer"]), "examiner": bool(row["examiner"])}


def _bearer_token(authorization):
    scheme, _, token = (authorization or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def signed_in_member(db, now, authorization):
    member = db.execute(
        "SELECT members.* FROM sessions JOIN members ON members.id = member_id"
        " WHERE token_hash = ? AND expires_at > ? AND NOT removed",
        (_digest(_bearer_token(authorization)), stamp(now))).fetchone()
    if not member:
        raise Refused(401, "Please log in.")
    return member


def log_out(db, authorization):
    db.execute("DELETE FROM sessions WHERE token_hash = ?",
               (_digest(_bearer_token(authorization)),))


def cancel_links(db, member_id):
    db.execute("UPDATE login_tokens SET dead = 1 WHERE member_id = ?", (member_id,))
    mail.drop_login_mail(db, member_id)


def end_sessions(db, member_id):
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))


# Members -------------------------------------------------------------------

def _public(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"],
            "treasurer": bool(member["treasurer"]), "examiner": bool(member["examiner"])}


def _find(db, member_id):
    member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not member:
        raise Refused(404, "There is no such member.")
    return member


def _check_roles(treasurer, examiner):
    if treasurer and examiner:
        raise Refused(400, "The examiner cannot also be a treasurer.")


def _check_not_last_treasurer(db, member):
    others = db.execute("SELECT COUNT(*) FROM members WHERE treasurer AND NOT removed AND id != ?",
                        (member["id"],)).fetchone()[0]
    if not others:
        raise Refused(409, "This is the last treasurer. Make someone else a treasurer first.")


def _announce(db, member_id, what_happened):
    """Tell every treasurer, and the person it happened to."""
    for person in db.execute("SELECT * FROM members WHERE (treasurer AND NOT removed) OR id = ?",
                             (member_id,)):
        mail.role_change(db, person, what_happened)


def list_members(db):
    rows = db.execute("SELECT * FROM members WHERE NOT removed ORDER BY name COLLATE NOCASE, id")
    return {"members": [_public(row) for row in rows]}


def add_member(db, actor, body):
    """Add someone, or bring back a former member with the same address."""
    address = fields.email(body.get("email"))
    name = fields.person_name(body.get("name"))
    treasurer = fields.flag(body.get("treasurer", False), "treasurer")
    examiner = fields.flag(body.get("examiner", False), "examiner")
    _check_roles(treasurer, examiner)

    key = fields.email_key(address)
    former = db.execute("SELECT * FROM members WHERE email_key = ?", (key,)).fetchone()
    if former and not former["removed"]:
        raise Refused(409, "A member with that email address already exists.")
    values = (address, key, name, treasurer, examiner)
    if former:
        member_id = former["id"]
        db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?,"
                   " examiner = ?, removed = 0 WHERE id = ?", (*values, member_id))
    else:
        member_id = db.execute("INSERT INTO members (email, email_key, name, treasurer, examiner)"
                               " VALUES (?, ?, ?, ?, ?)", values).lastrowid
    if treasurer:
        _announce(db, member_id, f"{actor['name']} made {name} ({address}) a treasurer.")
    return {"id": member_id}


def update_member(db, actor, member_id, body):
    """Correct a name or address, or change a role."""
    member = _find(db, member_id)
    name = fields.person_name(body["name"]) if "name" in body else member["name"]
    address = fields.email(body["email"]) if "email" in body else member["email"]
    treasurer = fields.flag(body.get("treasurer", bool(member["treasurer"])), "treasurer")
    examiner = fields.flag(body.get("examiner", bool(member["examiner"])), "examiner")
    _check_roles(treasurer, examiner)

    role_changed = (treasurer, examiner) != (bool(member["treasurer"]), bool(member["examiner"]))
    if role_changed and member["removed"]:
        raise Refused(409, "That person has been removed. Add them again to give them a role.")
    if member["treasurer"] and not treasurer and not member["removed"]:
        _check_not_last_treasurer(db, member)

    key = fields.email_key(address)
    if db.execute("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                  (key, member_id)).fetchone():
        raise Refused(409, "That email address belongs to another current or former member.")
    db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?, examiner = ?"
               " WHERE id = ?", (address, key, name, treasurer, examiner, member_id))

    if key != member["email_key"]:
        cancel_links(db, member_id)
    if role_changed or key != member["email_key"]:
        end_sessions(db, member_id)
    if treasurer != bool(member["treasurer"]):
        verb = "made {} a treasurer" if treasurer else "stopped {} being a treasurer"
        _announce(db, member_id, f"{actor['name']} {verb.format(name)}.")
    return _public(_find(db, member_id))


def remove_member(db, actor, member_id):
    """Their claims and name stay; they can no longer log in."""
    member = _find(db, member_id)
    if member["removed"]:
        raise Refused(404, "That member has already been removed.")
    if member["treasurer"]:
        _check_not_last_treasurer(db, member)
    cancel_links(db, member_id)
    end_sessions(db, member_id)
    db.execute("UPDATE members SET removed = 1 WHERE id = ?", (member_id,))
    if member["treasurer"]:
        _announce(db, member_id,
                  f"{actor['name']} removed {member['name']}, who was a treasurer.")
