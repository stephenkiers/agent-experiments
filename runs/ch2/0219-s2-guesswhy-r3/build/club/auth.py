"""Login links and sessions."""
import hashlib
import secrets

from .core import normalise_email
from .errors import ApiError, bad_request

HOUR, DAY = 3600, 86400
GENERIC_REPLY = {"message": "If that address belongs to a member, a login link has been emailed."}


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def _purge_expired(club, now):
    data = club.data
    for table in ("login_tokens", "sessions"):
        for key in [k for k, v in data[table].items() if v["expires"] <= now]:
            del data[table][key]
    for key in list(data["login_requests"]):
        data["login_requests"][key] = [t for t in data["login_requests"][key] if now - t < HOUR]
        if not data["login_requests"][key]:
            del data["login_requests"][key]


def request_link(club, body):
    """The reply is identical whoever asks, so nobody can find out who is in the club."""
    email = body.get("email")
    if not isinstance(email, str) or not email.strip():
        raise bad_request("Please give an email address.")
    now = club.now().timestamp()
    _purge_expired(club, now)
    key = normalise_email(email)
    recent = club.data["login_requests"].setdefault(key, [])
    if len(recent) >= club.config.login_links_per_hour:
        return GENERIC_REPLY
    recent.append(now)
    member = club.find_member_by_email(email)
    if member and member["active"]:
        token = secrets.token_urlsafe(32)
        club.data["login_tokens"][_hash(token)] = {
            "member_id": member["id"], "expires": now + club.config.login_link_days * DAY}
        club.mail_member("login", member, link=f"{club.config.login_link_base}?token={token}",
                         days=club.config.login_link_days)
    club.mark()
    return GENERIC_REPLY


def log_in(club, body):
    token = body.get("token")
    entry = club.data["login_tokens"].get(_hash(token)) if isinstance(token, str) else None
    now = club.now().timestamp()
    member = club.data["members"].get(str(entry["member_id"])) if entry else None
    if not entry or entry["expires"] <= now or not member or not member["active"]:
        raise ApiError(401, "This login link is not valid or has expired. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    club.data["sessions"][_hash(session)] = {
        "member_id": member["id"], "expires": now + club.config.session_days * DAY}
    club.mark()
    return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}


def authenticate(club, header):
    """The active member behind an `Authorization: Bearer <session>` header."""
    if header and header.startswith("Bearer "):
        entry = club.data["sessions"].get(_hash(header[7:].strip()))
        if entry and entry["expires"] > club.now().timestamp():
            member = club.data["members"].get(str(entry["member_id"]))
            if member and member["active"]:
                return member
    raise ApiError(401, "You are not logged in. Please ask for a new login link.")


def log_out(club, header):
    club.data["sessions"].pop(_hash(header[7:].strip()), None)
    club.mark()
    return {}


def end_sessions(club, member_id):
    sessions = club.data["sessions"]
    for key in [k for k, v in sessions.items() if v["member_id"] == member_id]:
        del sessions[key]
