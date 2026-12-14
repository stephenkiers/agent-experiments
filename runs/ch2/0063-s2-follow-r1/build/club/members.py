"""Members, login links and sessions."""

import hashlib
import secrets

from . import validate
from .errors import Refused

LINK_DAYS = 7
SESSION_DAYS = 90
DAY = 86400


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def ensure_first_organiser(app, email):
    email = email.strip().lower()
    if not app.db.execute("SELECT 1 FROM members WHERE email = ?", (email,)).fetchone():
        app.db.execute(
            "INSERT INTO members (email, name, organiser) VALUES (?, ?, 1)",
            (email, email.split("@")[0]),
        )


def find(app, member_id):
    """An active member by id."""
    row = None
    if isinstance(member_id, int) and not isinstance(member_id, bool) and 0 < member_id < 2**62:
        row = app.db.execute(
            "SELECT * FROM members WHERE id = ? AND active = 1", (member_id,)
        ).fetchone()
    if row is None:
        raise Refused(404, "there is no such member")
    return row


def request_link(app, request):
    email = validate.email(request.body.get("email"))
    member = app.db.execute(
        "SELECT * FROM members WHERE email = ? AND active = 1", (email,)
    ).fetchone()
    # The reply is the same either way, so it does not reveal who is a member.
    if member:
        token = secrets.token_urlsafe(32)
        app.db.execute("DELETE FROM login_tokens WHERE expires <= ?", (request.now,))
        app.db.execute(
            "INSERT INTO login_tokens VALUES (?, ?, ?)",
            (_hash(token), member["id"], request.now + LINK_DAYS * DAY),
        )
        app.mail.queue(
            email,
            "login",
            "Your login link",
            f"Hello {member['name']},\n\nUse this link to log in:\n\n"
            f"https://club.example/login?token={token}\n\n"
            f"It works for {LINK_DAYS} days. If you did not ask for it, ignore this email.",
        )
    return 200, {}


def log_in(app, request):
    token = request.body.get("token")
    row = None
    if isinstance(token, str):
        row = app.db.execute(
            "SELECT m.id, m.organiser FROM login_tokens t JOIN members m ON m.id = t.member_id "
            "WHERE t.hash = ? AND t.expires > ? AND m.active = 1",
            (_hash(token), request.now),
        ).fetchone()
    if row is None:
        raise Refused(401, "that link is not valid any more; ask for a new one")
    session = secrets.token_urlsafe(32)
    app.db.execute("DELETE FROM sessions WHERE expires <= ?", (request.now,))
    app.db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_hash(session), row["id"], request.now + SESSION_DAYS * DAY),
    )
    return 200, {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def signed_in(app, session, now):
    row = app.db.execute(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.hash = ? AND s.expires > ? AND m.active = 1",
        (_hash(session), now),
    ).fetchone()
    if row is None:
        raise Refused(401, "please log in")
    return row


def add(app, request):
    body = request.body
    email = validate.email(body.get("email"))
    details = (
        validate.text(body.get("name"), "name"),
        validate.text(body.get("phone"), "phone", required=False),
        validate.flag(body.get("organiser", False), "organiser"),
    )
    old = app.db.execute("SELECT id, active FROM members WHERE email = ?", (email,)).fetchone()
    if old and old["active"]:
        raise Refused(409, "there is already a member with that email address")
    if old:
        # Someone coming back gets their old record, and so their history.
        app.db.execute(
            "UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
            (*details, old["id"]),
        )
        return 201, {"id": old["id"]}
    cursor = app.db.execute(
        "INSERT INTO members (name, phone, organiser, email) VALUES (?, ?, ?, ?)",
        (*details, email),
    )
    return 201, {"id": cursor.lastrowid}


def listing(app, request):
    rows = app.db.execute("SELECT * FROM members WHERE active = 1 ORDER BY name, id")
    return 200, {
        "members": [
            {
                "id": m["id"],
                "email": m["email"],
                "name": m["name"],
                "phone": m["phone"],
                "organiser": bool(m["organiser"]),
            }
            for m in rows
        ]
    }


def remove(app, request, member_id):
    member = find(app, member_id)
    if member["organiser"]:
        others = app.db.execute(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?", (member_id,)
        ).fetchone()
        if not others:
            raise Refused(409, "the club needs at least one organiser")
    app.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    for table in ("sessions", "login_tokens", "contacts"):
        app.db.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))
    # Future places are freed (and passed on by the waiting-list rules); past
    # trips keep them as history.
    app.db.execute(
        "DELETE FROM bookings WHERE member_id = ? "
        "AND trip_id IN (SELECT id FROM trips WHERE starts_at > ?)",
        (member_id, request.now),
    )
    return 200, {}
