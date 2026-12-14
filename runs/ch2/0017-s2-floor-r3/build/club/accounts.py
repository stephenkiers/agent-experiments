"""Members, login links and sessions.

Functions take an open database connection (`conn`) from the caller.
"""

import hashlib
import secrets

from . import mail, trips, validation
from .errors import Refused, conflict, not_found

LOGIN_URL = "https://club.example/login?token="
LINK_LIFETIME = 60 * 60
SESSION_LIFETIME = 180 * 24 * 60 * 60
MAX_UNUSED_LINKS = 10  # stops anyone flooding a member's inbox


def _hash(secret):
    """Tokens and sessions are stored hashed, so a copied database can't be used to log in."""
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def ensure_first_organiser(conn, address):
    """On the first start (no organiser yet), create the one named in the environment."""
    if conn.execute("SELECT 1 FROM members WHERE organiser AND NOT removed").fetchone():
        return
    try:
        address = validation.email({"email": address})
    except Refused:
        raise ValueError("ORGANISER_EMAIL is not an email address") from None
    conn.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, 'Organiser', '', 1)"
        " ON CONFLICT (email) DO UPDATE SET organiser = 1",
        (address,),
    )


# Logging in

def request_login(conn, now, body):
    """Email a login link. Silent for unknown addresses, so membership isn't revealed."""
    address = validation.email(body)
    conn.execute("DELETE FROM login_tokens WHERE expires <= ?", (now,))
    member = conn.execute("SELECT id FROM members WHERE email = ?", (address,)).fetchone()
    if not member:
        return
    unused = conn.execute(
        "SELECT COUNT(*) FROM login_tokens WHERE member_id = ?", (member["id"],)
    ).fetchone()[0]
    if unused >= MAX_UNUSED_LINKS:
        return
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO login_tokens VALUES (?, ?, ?)",
        (_hash(token), member["id"], now + LINK_LIFETIME),
    )
    mail.queue(
        conn, address, "login", "Your login link",
        f"Use this link to log in. It works once, for one hour.\n\n{LOGIN_URL}{token}\n\n"
        "If you didn't ask for it, you can ignore this email.",
    )


def log_in(conn, now, body):
    """Swap a login token for a session."""
    token = validation.text(body, "token")
    row = conn.execute(
        "SELECT m.id, m.organiser FROM login_tokens t JOIN members m ON m.id = t.member_id"
        " WHERE t.hash = ? AND t.expires > ?",
        (_hash(token), now),
    ).fetchone()
    if not row:
        raise Refused(401, "That login link is not valid. Please ask for a new one.")
    conn.execute("DELETE FROM login_tokens WHERE hash = ?", (_hash(token),))
    conn.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
    session = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_hash(session), row["id"], now + SESSION_LIFETIME),
    )
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def member_for_session(conn, now, session):
    member = conn.execute(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.hash = ? AND s.expires > ?",
        (_hash(session), now),
    ).fetchone()
    if not member:
        raise Refused(401, "Please log in")
    return member


def log_out(conn, session):
    conn.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))


# Members

def _view(member):
    return {
        "id": member["id"],
        "email": member["email"],
        "name": member["name"],
        "phone": member["phone"],
        "organiser": bool(member["organiser"]),
    }


def _get(conn, member_id):
    member = conn.execute(
        "SELECT * FROM members WHERE id = ? AND NOT removed", (member_id,)
    ).fetchone()
    if not member:
        raise not_found("No such member")
    return member


def _check_email_free(conn, address, member_id=None):
    owner = conn.execute("SELECT id FROM members WHERE email = ?", (address,)).fetchone()
    if owner and owner["id"] != member_id:
        raise conflict("A member with that email address already exists")


def _check_another_organiser(conn, member_id):
    if not conn.execute(
        "SELECT 1 FROM members WHERE organiser AND NOT removed AND id != ?", (member_id,)
    ).fetchone():
        raise conflict("The club must keep at least one organiser")


def list_members(conn):
    rows = conn.execute("SELECT * FROM members WHERE NOT removed ORDER BY name COLLATE NOCASE, id")
    return {"members": [_view(row) for row in rows]}


def add_member(conn, body):
    address = validation.email(body)
    name = validation.text(body, "name")
    phone = validation.text(body, "phone", max_length=40, required=False)
    organiser = validation.boolean(body, "organiser")
    _check_email_free(conn, address)
    member_id = conn.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (address, name, phone, organiser),
    ).lastrowid
    mail.queue(
        conn, address, "welcome", "Welcome to the walking club",
        f"Hello {name},\n\nYou have been added as a member. You can sign up for trips by "
        "logging in with this email address.",
    )
    return {"id": member_id}


def update_member(conn, member_id, body):
    member = _get(conn, member_id)
    changed = _view(member)
    if "email" in body:
        changed["email"] = validation.email(body)
        _check_email_free(conn, changed["email"], member_id)
    if "name" in body:
        changed["name"] = validation.text(body, "name")
    if "phone" in body:
        changed["phone"] = validation.text(body, "phone", max_length=40, required=False)
    if "organiser" in body:
        changed["organiser"] = validation.boolean(body, "organiser")
        if member["organiser"] and not changed["organiser"]:
            _check_another_organiser(conn, member_id)
    conn.execute(
        "UPDATE members SET email = :email, name = :name, phone = :phone,"
        " organiser = :organiser WHERE id = :id",
        changed,
    )
    if changed["email"] != member["email"]:
        # Links and sessions belonging to the old address must stop working.
        _revoke_access(conn, member_id)
        for address in (member["email"], changed["email"]):
            mail.queue(
                conn, address, "account", "Your login email address has changed",
                f"Your club account now uses {changed['email']}. "
                "If this is wrong, please tell an organiser.",
            )


def _revoke_access(conn, member_id):
    conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))


def remove_member(conn, now, member_id):
    """Take someone out of the club.

    Their places on coming trips are freed. Their name stays on past trips so
    the record of who went is not rewritten; email and phone are erased.
    """
    member = _get(conn, member_id)
    if member["organiser"]:
        _check_another_organiser(conn, member_id)
    trips.withdraw_from_upcoming(conn, now, member_id)
    _revoke_access(conn, member_id)
    conn.execute(
        "UPDATE members SET removed = 1, organiser = 0, email = NULL, phone = '' WHERE id = ?",
        (member_id,),
    )
    mail.queue(
        conn, member["email"], "removed", "Your club membership has ended",
        f"Hello {member['name']},\n\nYou have been removed from the club's members, and from "
        "any coming trips. If this is a mistake, please tell an organiser.",
    )
