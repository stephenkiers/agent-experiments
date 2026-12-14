"""Logging in by emailed link, and sessions.

Only hashes of link tokens and session ids are kept, so reading the data folder
does not let anyone in.
"""
import hashlib
import secrets
from datetime import timedelta

from . import mail, members
from .clock import format_time, parse_time
from .errors import Refusal, invalid

LINK_LIFETIME = timedelta(minutes=30)
MEMBER_SESSION = timedelta(days=30)
# For those who can see everyone's claims, perhaps on the shared laptop in the hall.
OFFICER_SESSION = timedelta(hours=8)
LINK = "https://garden.example/login?token="


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(state, now, email):
    if not valid_request(email):
        raise invalid("email", "Give your email address.")
    member = members.find_by_email(state, email)
    if not member or member["removed"]:
        raise Refusal(404, "That address is not on the members' list. Ask the treasurer to add you.",
                      "email")
    # Only the newest link works.
    state["logins"] = {k: v for k, v in state["logins"].items()
                       if v["member_id"] != member["id"] and parse_time(v["expires"]) > now}
    state["outbox"] = [m for m in state["outbox"]
                       if not (m["kind"] == "login" and m["member_id"] == member["id"])]
    token = secrets.token_urlsafe(32)
    expires = format_time(now + LINK_LIFETIME)
    state["logins"][_digest(token)] = {"member_id": member["id"], "expires": expires}
    mail.queue(
        state, member["email"], "Your login link for garden expenses",
        f"Hello {member['name']},\n\nUse this link to log in. It works once, for 30 minutes.\n\n"
        f"{LINK}{token}\n\nIf you did not ask for it, you can ignore this email.\n",
        "login", member_id=member["id"], expires=expires)


def valid_request(email):
    return isinstance(email, str) and bool(email.strip())


def log_in(state, now, token):
    login = state["logins"].pop(_digest(token), None) if isinstance(token, str) else None
    if not login or parse_time(login["expires"]) <= now:
        raise Refusal(401, "That login link does not work any more. Ask for a new one.", "token")
    member = state["members"][str(login["member_id"])]
    state["sessions"] = {k: v for k, v in state["sessions"].items()
                         if parse_time(v["created"]) + MEMBER_SESSION > now}
    session = secrets.token_urlsafe(32)
    state["sessions"][_digest(session)] = {"member_id": member["id"], "created": format_time(now)}
    return {"session": session, "member_id": member["id"], "treasurer": member["treasurer"]}


def member_for(state, now, session):
    """The member this session belongs to, or a 401."""
    record = state["sessions"].get(_digest(session)) if session else None
    if record:
        member = state["members"][str(record["member_id"])]
        officer = member["treasurer"] or member["examiner"]
        lifetime = OFFICER_SESSION if officer else MEMBER_SESSION
        if not member["removed"] and now < parse_time(record["created"]) + lifetime:
            return member
    raise Refusal(401, "Please log in.")


def log_out(state, session):
    state["sessions"].pop(_digest(session), None)
