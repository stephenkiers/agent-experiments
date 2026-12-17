"""Members, login links and sessions."""
import hashlib
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from . import messages, trips, validate
from .clock import format_time
from .errors import ApiError
from .store import queue_email

LOGIN_LINK_LIFETIME = timedelta(hours=1)
SESSION_LIFETIME = timedelta(days=180)
# Stops the login form being used to flood someone's inbox.
MAX_UNUSED_LOGIN_LINKS = 5


def ensure_organiser(store, clock, address):
    """Create the first organiser. Does nothing once there is an organiser."""
    address = validate.email(address)
    with store.transaction() as db:
        if db.execute("SELECT 1 FROM members WHERE organiser AND removed_at IS NULL").fetchone():
            return
        db.execute("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, '', 1)",
                   (address, "Organiser"))


def request_login(store, clock, login_url, body):
    """Email a login link. Says nothing about whether the address is a member's."""
    address = validate.email(body.get("email"))
    with store.transaction() as db:
        now = clock.now()
        db.execute("DELETE FROM credentials WHERE expires_at <= ?", (format_time(now),))
        member = db.execute("SELECT id, name FROM members WHERE email = ? AND removed_at IS NULL",
                            (address,)).fetchone()
        if member is None:
            return
        unused = db.execute("SELECT COUNT(*) FROM credentials WHERE member_id = ? AND kind = 'login'",
                            (member["id"],)).fetchone()[0]
        if unused >= MAX_UNUSED_LOGIN_LINKS:
            return
        token = _issue(db, "login", member["id"], now + LOGIN_LINK_LIFETIME)
        link = f"{login_url}?{urlencode({'token': token})}"
        queue_email(db, address, "login", *messages.login(member["name"], link))


def log_in(store, clock, body):
    """Exchange a login token, which works once, for a session."""
    token = body.get("token")
    if not isinstance(token, str):
        raise ApiError(400, "token is required")
    with store.transaction() as db:
        now = clock.now()
        member = _holder(db, "login", token, now)
        if member is None:
            raise ApiError(401, "This login link is not valid or has expired")
        db.execute("DELETE FROM credentials WHERE hash = ?", (_hash(token),))
        session = _issue(db, "session", member["id"], now + SESSION_LIFETIME)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def log_out(db, session):
    db.execute("DELETE FROM credentials WHERE hash = ?", (_hash(session),))


def member_for_session(db, session, now):
    return _holder(db, "session", session, now)


def add_member(db, body):
    address = validate.email(body.get("email"))
    name = validate.text(body.get("name"), "name")
    phone = validate.text(body.get("phone", ""), "phone", max_length=50, required=False)
    organiser = validate.boolean(body.get("organiser", False), "organiser")
    if db.execute("SELECT 1 FROM members WHERE email = ? AND removed_at IS NULL",
                  (address,)).fetchone():
        raise ApiError(409, "There is already a member with that email address")
    member_id = db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (address, name, phone, organiser)).lastrowid
    queue_email(db, address, "welcome", *messages.welcome(name))
    return member_id


def list_members(db):
    rows = db.execute("SELECT id, email, name, phone, organiser FROM members"
                      " WHERE removed_at IS NULL ORDER BY name COLLATE NOCASE, id")
    return [{**row, "organiser": bool(row["organiser"])} for row in map(dict, rows)]


def remove_member(db, now, member_id):
    member = db.execute("SELECT * FROM members WHERE id = ? AND removed_at IS NULL",
                        (member_id,)).fetchone()
    if member is None:
        raise ApiError(404, "No such member")
    if member["organiser"]:
        organisers = db.execute(
            "SELECT COUNT(*) FROM members WHERE organiser AND removed_at IS NULL").fetchone()[0]
        if organisers == 1:
            raise ApiError(409, "The club must keep at least one organiser")
    affected = trips.withdraw_member(db, now, member_id)
    db.execute("DELETE FROM credentials WHERE member_id = ?", (member_id,))
    db.execute("UPDATE members SET removed_at = ? WHERE id = ?", (format_time(now), member_id))
    queue_email(db, member["email"], "removed", *messages.removed(member["name"], affected))


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(db, kind, member_id, expires_at):
    secret = secrets.token_urlsafe(32)
    db.execute("INSERT INTO credentials (hash, kind, member_id, expires_at) VALUES (?, ?, ?, ?)",
               (_hash(secret), kind, member_id, format_time(expires_at)))
    return secret


def _holder(db, kind, secret, now):
    return db.execute(
        "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id"
        " WHERE c.hash = ? AND c.kind = ? AND c.expires_at > ? AND m.removed_at IS NULL",
        (_hash(secret), kind, format_time(now))).fetchone()
