"""Members, login links and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, validate
from .errors import Refused

LOGIN_LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def public(member):
    return {
        "id": member["id"], "email": member["email"], "name": member["name"],
        "phone": member["phone"], "organiser": bool(member["organiser"]),
    }


def find(conn, member_id):
    """The active member with this id, or a refusal."""
    row = None
    if type(member_id) is int and 0 < member_id < 2**63:
        row = conn.execute(
            "SELECT * FROM members WHERE id = ? AND active", (member_id,)
        ).fetchone()
    if row is None:
        raise Refused(404, "There is no such member.")
    return row


def by_email(conn, email):
    return conn.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()


def add(conn, body):
    """Add a member. A removed member added again gets their old record back."""
    email = validate.email(body.get("email"))
    values = (
        validate.text(body.get("name"), "name"),
        validate.text(body.get("phone"), "phone", required=False, limit=40),
        validate.flag(body.get("organiser", False), "organiser"),
    )
    existing = by_email(conn, email)
    if existing is None:
        return conn.execute(
            "INSERT INTO members (name, phone, organiser, email) VALUES (?, ?, ?, ?)",
            (*values, email),
        ).lastrowid
    if existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    conn.execute(
        "UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
        (*values, existing["id"]),
    )
    return existing["id"]


def update(conn, member_id, body):
    member = dict(find(conn, member_id))
    if "name" in body:
        member["name"] = validate.text(body["name"], "name")
    if "phone" in body:
        member["phone"] = validate.text(body["phone"], "phone", required=False, limit=40)
    if "organiser" in body:
        organiser = validate.flag(body["organiser"], "organiser")
        if member["organiser"] and not organiser:
            require_another_organiser(conn, member_id)
            conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
        member["organiser"] = organiser
    conn.execute(
        "UPDATE members SET name = :name, phone = :phone, organiser = :organiser "
        "WHERE id = :id", member,
    )


def require_another_organiser(conn, member_id):
    if not conn.execute(
        "SELECT 1 FROM members WHERE organiser AND active AND id != ?", (member_id,)
    ).fetchone():
        raise Refused(409, "The club must keep at least one organiser.")


def ensure_first_organiser(conn, email):
    """Make sure ORGANISER_EMAIL can get in on first start, or if nobody else can."""
    email = email.strip().lower()
    existing = by_email(conn, email)
    if existing is None:
        conn.execute(
            "INSERT INTO members (email, name, organiser) VALUES (?, ?, 1)",
            (email, email.partition("@")[0]),
        )
    elif not conn.execute("SELECT 1 FROM members WHERE organiser AND active").fetchone():
        conn.execute(
            "UPDATE members SET organiser = 1, active = 1 WHERE id = ?", (existing["id"],)
        )


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(conn, kind, member_id, expires):
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO tokens (hash, kind, member_id, expires) VALUES (?, ?, ?, ?)",
        (_hash(token), kind, member_id, clock.stamp(expires)),
    )
    return token


def _holder(conn, kind, token, now):
    return conn.execute(
        "SELECT members.* FROM tokens JOIN members ON members.id = tokens.member_id "
        "WHERE hash = ? AND kind = ? AND expires > ? AND active",
        (_hash(token), kind, clock.stamp(now)),
    ).fetchone()


def request_login(conn, mailer, body, now):
    """Email a link. Says nothing about whether the address belongs to a member."""
    member = by_email(conn, validate.email(body.get("email")))
    if member is not None and member["active"]:
        token = _issue(conn, "login", member["id"], now + LOGIN_LINK_LIFE)
        mailer.login_link(conn, member, token)


def log_in(conn, body, now):
    token = body.get("token")
    member = _holder(conn, "login", token, now) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "That login link is not valid or has expired.")
    return {
        "session": _issue(conn, "session", member["id"], now + SESSION_LIFE),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def from_session(conn, session, now):
    member = _holder(conn, "session", session, now)
    if member is None:
        raise Refused(401, "Please log in.")
    return member
