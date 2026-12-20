"""Login links and sessions. Only hashes of tokens are stored. Writers hold a transaction."""
import hashlib
import secrets
from datetime import timedelta

from . import validate
from .clock import stamp
from .errors import Refused

LINK = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(club, table, member_id, days):
    token = secrets.token_urlsafe(32)
    club.db.run(f"INSERT INTO {table} VALUES (?, ?, ?)", _hash(token), member_id,
                stamp(club.clock.now() + timedelta(days=days)))
    return token


def request_link(club, data):
    """Says nothing about whether the address belongs to a member."""
    key = validate.email_key(validate.email(data))
    now = club.clock.now()
    hour_ago = stamp(now - timedelta(hours=1))
    club.db.run("DELETE FROM link_requests WHERE at <= ?", hour_ago)
    count = club.db.one("SELECT COUNT(*) FROM link_requests WHERE email_key = ?", key)[0]
    if count >= club.config["login_links_per_hour"]:
        return
    club.db.run("INSERT INTO link_requests VALUES (?, ?)", key, stamp(now))
    member = club.db.one("SELECT * FROM members WHERE email_key = ? AND active", key)
    if member:
        token = _issue(club, "login_tokens", member["id"], club.config["login_link_days"])
        club.mail.queue("login", member["email"], {"name": member["name"], "link": LINK + token})


def log_in(club, data):
    token = data.get("token")
    member = isinstance(token, str) and club.db.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires_at > ? AND m.active",
        _hash(token), stamp(club.clock.now()))
    if not member:
        raise Refused("bad_link", "That login link is not valid. Please ask for a new one.", 401)
    session = _issue(club, "sessions", member["id"], club.config["session_days"])
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def member_for(club, session):
    member = session and club.db.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.hash = ? AND s.expires_at > ? AND m.active",
        _hash(session), stamp(club.clock.now()))
    if not member:
        raise Refused("not_logged_in", "Please log in.", 401)
    return member


def log_out(club, session):
    club.db.run("DELETE FROM sessions WHERE hash = ?", _hash(session))


def log_out_everywhere(club, member_id):
    """Also cancels login links: a lost phone probably has the email on it."""
    club.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    club.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
