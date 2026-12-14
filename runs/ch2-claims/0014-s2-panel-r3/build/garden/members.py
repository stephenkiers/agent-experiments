"""Members, their roles, and logging in."""
import hashlib
import re
import secrets
from datetime import timedelta

from . import messages
from .clock import format_time
from .common import Refused, text_field

LOGIN_LINK_LIFE = timedelta(minutes=30)
TREASURER_SESSION = timedelta(hours=8)   # treasurers may use the shared laptop
MEMBER_SESSION = timedelta(days=30)
LOGIN_LINKS_PER_HOUR = 10


def _hash(secret):
    # Only hashes are stored, so a copy of the database cannot be used to log in.
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def find(conn, member_id):
    return conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()


def _find_by_email(conn, email):
    return conn.execute("SELECT * FROM members WHERE email_key = ?",
                        (email.strip().lower(),)).fetchone()


def treasurers(conn):
    return conn.execute(
        "SELECT * FROM members WHERE treasurer = 1 AND active = 1 ORDER BY id").fetchall()


def create_first_treasurer(conn, email):
    """Only on the very first start, when there is nobody at all."""
    if conn.execute("SELECT 1 FROM members").fetchone():
        return
    if not email or "@" not in email:
        raise SystemExit("Set TREASURER_EMAIL to the first treasurer's email address.")
    email = email.strip()
    conn.execute("INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, ?, 1)",
                 (email, email.lower(), email.split("@")[0]))


# --- logging in ---

def request_login(request):
    email = text_field(request.body, "email", 254)
    member = _find_by_email(request.conn, email)
    if not member or not member["active"]:
        raise Refused(404, "That address is not on the members' list. Please ask the treasurer.")
    hour_ago = format_time(request.now - timedelta(hours=1))
    recent = request.conn.execute(
        "SELECT COUNT(*) FROM login_tokens WHERE member_id = ? AND created_at > ? "
        "AND created_at <= ?", (member["id"], hour_ago, format_time(request.now))).fetchone()[0]
    if recent >= LOGIN_LINKS_PER_HOUR:
        raise Refused(429, "Too many login links asked for. Use the newest one, or try later.")
    # Only the newest link works.
    request.conn.execute("UPDATE login_tokens SET usable = 0 WHERE member_id = ?", (member["id"],))
    token = secrets.token_urlsafe(32)
    request.conn.execute("INSERT INTO login_tokens (hash, member_id, created_at) VALUES (?, ?, ?)",
                         (_hash(token), member["id"], format_time(request.now)))
    messages.login(request.conn, member, token)
    return 200, {"message": "Check your email for a login link."}


def login(request):
    token = text_field(request.body, "token", 200)
    row = request.conn.execute("SELECT * FROM login_tokens WHERE hash = ? AND usable = 1",
                               (_hash(token),)).fetchone()
    if not row or format_time(request.now - LOGIN_LINK_LIFE) >= row["created_at"]:
        raise Refused(401, "That login link is no longer good. Please ask for a new one.")
    request.conn.execute("UPDATE login_tokens SET usable = 0 WHERE hash = ?", (row["hash"],))
    member = find(request.conn, row["member_id"])
    life = TREASURER_SESSION if member["treasurer"] else MEMBER_SESSION
    session = secrets.token_urlsafe(32)
    request.conn.execute("INSERT INTO sessions VALUES (?, ?, ?, ?)",
                         (_hash(session), member["id"], format_time(request.now),
                          format_time(request.now + life)))
    return 200, {"session": session, "member_id": member["id"],
                 "treasurer": bool(member["treasurer"]), "examiner": bool(member["examiner"])}


def session_member(conn, session, now):
    """The member a session belongs to, or None if it is no longer good."""
    row = conn.execute("SELECT * FROM sessions WHERE hash = ?", (_hash(session),)).fetchone()
    if not row or format_time(now) >= row["expires_at"]:
        return None
    member = find(conn, row["member_id"])
    if not member["active"]:
        return None
    # Someone made treasurer since logging in gets the shorter treasurer limit.
    if member["treasurer"] and format_time(now - TREASURER_SESSION) >= row["created_at"]:
        return None
    return member


def logout(request):
    request.conn.execute("DELETE FROM sessions WHERE hash = ?", (_hash(request.session),))
    return 200, {}


def _end_access(conn, member_id):
    conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    conn.execute("UPDATE login_tokens SET usable = 0 WHERE member_id = ?", (member_id,))


# --- managing members ---

def _email(body):
    email = text_field(body, "email", 254).strip()
    if not re.fullmatch(r"[^@\s,<>]+@[^@\s,<>]+", email):
        raise Refused(400, "'email' is not an email address")
    return email


def _name(body):
    name = text_field(body, "name", 100).strip()
    if not name.isprintable():
        raise Refused(400, "'name' must be a single line of text")
    return name


def _flag(body, name, default=False):
    value = body.get(name, default)
    if not isinstance(value, bool):
        raise Refused(400, f"'{name}' must be true or false")
    return value


def _check_roles(treasurer, examiner):
    if treasurer and examiner:
        raise Refused(400, "The independent examiner cannot also be a treasurer")


def _as_json(member):
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "treasurer": bool(member["treasurer"]), "examiner": bool(member["examiner"]),
            "removed": not member["active"]}


def _announce_treasurer_change(request, person, became_treasurer):
    change = "is now a treasurer" if became_treasurer else "is no longer a treasurer"
    audience = {t["id"]: t for t in treasurers(request.conn)}
    audience[person["id"]] = person
    audience.pop(request.user["id"], None)
    for recipient in audience.values():
        messages.notice(request.conn, recipient, "Change of treasurers",
                        f"{person['name']} ({person['email']}) {change}. "
                        f"The change was made by {request.user['name']}.")


def list_all(request):
    request.require_reader_of_everything()
    rows = request.conn.execute("SELECT * FROM members ORDER BY id")
    return 200, {"members": [_as_json(row) for row in rows]}


def add(request):
    request.require_treasurer()
    email, name = _email(request.body), _name(request.body)
    treasurer, examiner = _flag(request.body, "treasurer"), _flag(request.body, "examiner")
    _check_roles(treasurer, examiner)
    existing = _find_by_email(request.conn, email)
    if existing and existing["active"]:
        raise Refused(409, "Someone with that email address is already a member")
    if existing:  # a former member coming back keeps their number and old claims
        member_id = existing["id"]
        request.conn.execute(
            "UPDATE members SET email = ?, name = ?, treasurer = ?, examiner = ?, active = 1 "
            "WHERE id = ?", (email, name, treasurer, examiner, member_id))
    else:
        member_id = request.conn.execute(
            "INSERT INTO members (email, email_key, name, treasurer, examiner) "
            "VALUES (?, ?, ?, ?, ?)",
            (email, email.lower(), name, treasurer, examiner)).lastrowid
    if treasurer:
        _announce_treasurer_change(request, find(request.conn, member_id), True)
    return 201, {"id": member_id}


def _active_member(request, member_id):
    member = find(request.conn, member_id)
    if not member or not member["active"]:
        raise Refused(404, "There is no such member")
    return member


def update(request, member_id):
    """Corrects a name or address, or changes roles. Fields left out stay as they are."""
    request.require_treasurer()
    member = _active_member(request, member_id)
    body = request.body
    email = _email(body) if "email" in body else member["email"]
    name = _name(body) if "name" in body else member["name"]
    treasurer = _flag(body, "treasurer", bool(member["treasurer"]))
    examiner = _flag(body, "examiner", bool(member["examiner"]))
    _check_roles(treasurer, examiner)
    if member["treasurer"] and not treasurer and len(treasurers(request.conn)) == 1:
        raise Refused(409, "The last treasurer cannot stop being treasurer")
    other = _find_by_email(request.conn, email)
    if other and other["id"] != member_id:
        raise Refused(409, "That email address belongs to another member or former member")

    request.conn.execute(
        "UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?, examiner = ? "
        "WHERE id = ?", (email, email.lower(), name, treasurer, examiner, member_id))
    updated = find(request.conn, member_id)
    if email.lower() != member["email_key"]:
        _end_access(request.conn, member_id)
        # Tell the old address, so that nobody's login is moved without their knowing.
        messages.notice(request.conn, member, "Your email address was changed",
                        f"{request.user['name']} changed your login address to {email}.")
    if treasurer != bool(member["treasurer"]):
        _announce_treasurer_change(request, updated, treasurer)
    return 200, _as_json(updated)


def remove(request, member_id):
    """Ends someone's access. Their claims and name stay on record."""
    request.require_treasurer()
    member = _active_member(request, member_id)
    if member["treasurer"] and len(treasurers(request.conn)) == 1:
        raise Refused(409, "The last treasurer cannot be removed")
    request.conn.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    _end_access(request.conn, member_id)
    if member["treasurer"]:
        _announce_treasurer_change(request, member, False)
    return 200, {}
