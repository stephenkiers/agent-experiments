"""Members and logging in."""

import hashlib
import secrets
from datetime import timedelta

from . import mail, trips
from .errors import Refused
from .fields import flag, text
from .settings import format_time

LOGIN_LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def create_first_organiser(db, email):
    """On the very first start, when there are no members at all."""
    if not db.execute("SELECT 1 FROM members").fetchone():
        db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, 'Organiser', '', 1)",
            (email,),
        )


def get(db, member_id):
    """A current member, or refuse."""
    row = None
    if type(member_id) is int and 0 < member_id < 2**63:
        row = db.execute(
            "SELECT * FROM members WHERE id = ? AND active", (member_id,)
        ).fetchone()
    if row is None:
        raise Refused(404, "There is no such member.")
    return row


def request_login(app, body):
    """Always succeeds, so that nobody can find out who is in the club."""
    email = text(body, "email", maximum=254)
    member = app.db.execute(
        "SELECT * FROM members WHERE email = ? AND active", (email,)
    ).fetchone()
    if member:
        token = secrets.token_urlsafe(32)
        app.db.execute(
            "INSERT INTO login_tokens VALUES (?, ?, ?)",
            (_hash(token), member["id"], format_time(app.now + LOGIN_LINK_LIFE)),
        )
        mail.queue(
            app.db, member["email"], "login", "Your login link",
            f"Hello {member['name']},\n\nUse this link to log in:\n"
            f"https://club.example/login?token={token}\n\n"
            "It works for 7 days. If you didn't ask for it, you can ignore this email.",
        )
    return {}


def log_in(app, body):
    token = text(body, "token", maximum=200)
    row = app.db.execute(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires > ? AND m.active",
        (_hash(token), format_time(app.now)),
    ).fetchone()
    if row is None:
        raise Refused(401, "That login link doesn't work any more. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    app.db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_hash(session), row["id"], format_time(app.now + SESSION_LIFE)),
    )
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def for_session(app, session):
    row = app.db.execute(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.hash = ? AND s.expires > ? AND m.active",
        (_hash(session), format_time(app.now)),
    ).fetchone()
    if row is None:
        raise Refused(401, "Please log in.")
    return row


def _email(body):
    email = text(body, "email", maximum=254)
    local, _, domain = email.partition("@")
    if not local or not domain or "@" in domain or any(c.isspace() for c in email):
        raise Refused(400, "That is not an email address.")
    return email


def listing(app):
    rows = app.db.execute("SELECT * FROM members WHERE active ORDER BY name, id")
    return {"members": [
        {"id": r["id"], "email": r["email"], "name": r["name"], "phone": r["phone"],
         "organiser": bool(r["organiser"])}
        for r in rows
    ]}


def add(app, body):
    email = _email(body)
    details = (
        text(body, "name", maximum=100),
        text(body, "phone", maximum=40, blank=True),
        flag(body, "organiser"),
    )
    old = app.db.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
    if old and old["active"]:
        raise Refused(409, "There is already a member with that email address.")
    if old:  # someone rejoining keeps their record and history
        member_id = old["id"]
        app.db.execute(
            "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 "
            "WHERE id = ?",
            (email, *details, member_id),
        )
    else:
        member_id = app.db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            (email, *details),
        ).lastrowid
    mail.queue(
        app.db, email, "welcome", "Welcome to the walking club",
        f"Hello {details[0]},\n\nYou have been added to the club. To see the trips and "
        "sign up, ask for a login link using this email address.",
    )
    return {"id": member_id}


def change(app, member_id, body):
    member = get(app.db, member_id)
    name = text(body, "name", maximum=100) if "name" in body else member["name"]
    phone = (
        text(body, "phone", maximum=40, blank=True) if "phone" in body else member["phone"]
    )
    app.db.execute(
        "UPDATE members SET name = ?, phone = ? WHERE id = ?", (name, phone, member_id)
    )
    return {}


def remove(app, member_id):
    member = get(app.db, member_id)
    if member["organiser"]:
        count = app.db.execute(
            "SELECT COUNT(*) FROM members WHERE organiser AND active"
        ).fetchone()[0]
        if count == 1:
            raise Refused(409, "The club's only organiser can't be removed.")
    app.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    app.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    app.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    titles = trips.release_member(app, member_id)
    if titles:
        mail.queue(
            app.db, member["email"], "removed", "Your club bookings have been cancelled",
            f"Hello {member['name']},\n\nYou are no longer on the club's member list, so "
            "you have been taken off these trips:\n" + "\n".join(f"- {t}" for t in titles),
        )
    return {}
