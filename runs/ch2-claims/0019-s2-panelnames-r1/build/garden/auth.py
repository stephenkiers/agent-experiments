"""Login links and sessions. Only hashes of tokens are stored."""
import hashlib
import secrets
from datetime import timedelta

from . import members
from .clock import stamp
from .errors import Refused

LINK_LIFE = timedelta(minutes=30)
LINKS_PER_HOUR = 5
MEMBER_SESSION = timedelta(days=30)
PRIVILEGED_SESSION = timedelta(hours=8)      # treasurers and the examiner
LINK = "https://garden.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(work, address):
    key = address.strip().casefold() if isinstance(address, str) else ""
    member = members.by_email(work, key)
    if member is None or member["removed"]:
        raise Refused(404, "We do not have that email address. Please ask the treasurer.", "email")

    an_hour_ago = stamp(work.now - timedelta(hours=1))
    work.db.execute("DELETE FROM login_requests WHERE at <= ?", (an_hour_ago,))
    asked = work.db.execute(
        "SELECT COUNT(*) FROM login_requests WHERE email_key = ?", (key,)).fetchone()[0]
    if asked >= LINKS_PER_HOUR:
        raise Refused(429, "Too many login links asked for. Please try again later.", "email")
    work.db.execute("INSERT INTO login_requests VALUES (?, ?)", (key, work.stamp))

    # Only the newest link works, including any still waiting to be sent.
    work.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member["id"],))
    work.db.execute("DELETE FROM mail WHERE kind = 'login' AND recipient = ?", (member["email"],))
    token = secrets.token_urlsafe(32)
    work.db.execute("INSERT INTO login_tokens VALUES (?, ?, ?)",
                    (_hash(token), member["id"], stamp(work.now + LINK_LIFE)))
    work.send(member["email"], "Your garden claims login link",
              f"Use this link to log in. It works once, for 30 minutes.\n\n{LINK}{token}\n",
              "login")


def log_in(work, token):
    row = None
    if isinstance(token, str):
        row = work.db.execute("SELECT * FROM login_tokens WHERE hash = ?",
                              (_hash(token),)).fetchone()
    if row is None or row["expires_at"] <= work.stamp:
        raise Refused(401, "That login link has been used or has expired. Please ask for a new one.",
                      "token")
    work.db.execute("DELETE FROM login_tokens WHERE hash = ?", (row["hash"],))
    member = members.find(work, row["member_id"])
    privileged = member["treasurer"] or member["examiner"]
    session = secrets.token_urlsafe(32)
    expires = work.now + (PRIVILEGED_SESSION if privileged else MEMBER_SESSION)
    work.db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                    (_hash(session), member["id"], stamp(expires)))
    return {"session": session, "member_id": member["id"],
            "treasurer": bool(member["treasurer"]), "examiner": bool(member["examiner"])}


def session_member(work, authorization):
    scheme, _, session = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and session:
        member = work.db.execute(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.hash = ? AND s.expires_at > ? AND m.removed = 0",
            (_hash(session.strip()), work.stamp)).fetchone()
        if member:
            return member
    raise Refused(401, "Please log in.")


def log_out(work, authorization):
    session = authorization.partition(" ")[2].strip()
    work.db.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))
