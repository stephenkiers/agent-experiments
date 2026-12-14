"""Who is calling. AUTH=link (emailed links, the default) or AUTH=header (a national login).

To add another way of identifying members, write a class with `identify(tx, headers)` and
`login_routes`, and add it to METHODS.
"""
import hashlib
import secrets
from datetime import timedelta

from . import mailer, members, validate, wording
from .clock import to_text
from .errors import bad_input, not_logged_in

LINK = "https://club.example/login?token={}"
LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)
LINKS_PER_HOUR = 3


def _hash(secret):
    """Only hashes are stored, so a copy of the database does not let anyone log in."""
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _bearer(headers):
    scheme, _, session = (headers.get("Authorization") or "").partition(" ")
    return session.strip() if scheme.lower() == "bearer" else ""


class EmailLink:
    login_routes = True

    def identify(self, tx, headers):
        row = tx.one(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1",
            _hash(_bearer(headers)), tx.now)
        if row is None:
            raise not_logged_in()
        return row


class TrustedHeader:
    """Trusts X-Member-Email. Only safe when the other system is the sole way to reach us."""

    login_routes = False

    def identify(self, tx, headers):
        # http.server reads headers as Latin-1; addresses may be sent as UTF-8.
        address = headers.get("X-Member-Email") or ""
        address = address.encode("latin-1", "replace").decode("utf-8", "replace")
        member = members.by_email(tx, address)
        if member is None or not member["active"]:
            raise not_logged_in("This address does not belong to a club member.")
        return member


METHODS = {"link": EmailLink, "header": TrustedHeader}


def request_link(tx, body):
    """Email a login link if the address is a member's. The caller can't tell whether it was."""
    address = body.get("email")
    if not isinstance(address, str) or len(address) > 320:
        raise bad_input("email must be an email address.")
    key = _hash(validate.email_key(address))
    hour_ago = to_text(tx.moment - timedelta(hours=1))
    tx.run("DELETE FROM login_requests WHERE at <= ?", hour_ago)
    if tx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0] >= LINKS_PER_HOUR:
        return
    tx.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, tx.now)
    member = members.by_email(tx, address)
    if member is None or not member["active"]:
        return
    token = secrets.token_urlsafe(32)
    tx.run("DELETE FROM login_tokens WHERE expires_at <= ?", tx.now)
    tx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
           _hash(token), member["id"], to_text(tx.moment + LINK_LIFE))
    subject, text = wording.render("login", {"name": member["name"], "link": LINK.format(token)})
    mailer.queue(tx, member, "login", subject, text)


def log_in(tx, body):
    token = body.get("token")
    if not isinstance(token, str):
        raise bad_input("token is missing.")
    member = tx.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1", _hash(token), tx.now)
    if member is None:
        raise not_logged_in("That link is not valid or has expired. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    tx.run("DELETE FROM sessions WHERE expires_at <= ?", tx.now)
    tx.run("INSERT INTO sessions VALUES (?, ?, ?)",
           _hash(session), member["id"], to_text(tx.moment + SESSION_LIFE))
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def log_out(tx, headers):
    tx.run("DELETE FROM sessions WHERE hash = ?", _hash(_bearer(headers)))


def log_out_everywhere(tx, member_id):
    """For a lost phone: unused login links in its mail stop working too."""
    tx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
