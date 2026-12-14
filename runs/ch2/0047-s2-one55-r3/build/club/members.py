"""Members, and logging in by emailed link."""

import secrets
from datetime import timedelta

from . import mail, trips
from .clock import format_utc, parse_time
from .errors import Refused
from .validate import boolean, clean_text, email_address

LOGIN_LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def get_active(tx, member_id):
    # bool is an int in Python, and True must not mean member 1.
    valid = isinstance(member_id, int) and not isinstance(member_id, bool)
    member = tx.state["members"].get(str(member_id)) if valid else None
    if not member or not member["active"]:
        raise Refused(404, "There is no such member.")
    return member


def find_by_email(tx, email):
    return next((m for m in tx.state["members"].values() if m["email"] == email), None)


def create_first_organiser(tx, email):
    member = {"id": tx.new_id(), "email": email_address(email), "name": "Club Organiser",
              "phone": "", "organiser": True, "active": True}
    tx.state["members"][str(member["id"])] = member


def add(tx, body):
    email = email_address(body.get("email"))
    name = clean_text(body.get("name"), "name", 100)
    phone = clean_text(body.get("phone", ""), "phone", 40, required=False)
    organiser = boolean(body.get("organiser", False), "organiser")

    # A removed member who rejoins gets their old record, and so their history, back.
    member = find_by_email(tx, email)
    if member and member["active"]:
        raise Refused(409, "There is already a member with that email address.")
    member_id = member["id"] if member else tx.new_id()
    tx.state["members"][str(member_id)] = {
        "id": member_id, "email": email, "name": name, "phone": phone,
        "organiser": organiser, "active": True}
    return member_id


def _keep_an_organiser(tx, leaving):
    others = (m for m in tx.state["members"].values()
              if m["active"] and m["organiser"] and m["id"] != leaving["id"])
    if leaving["organiser"] and next(others, None) is None:
        raise Refused(409, "The club needs at least one organiser. Make someone else one first.")


def _forget_logins(tx, member_id, stores):
    for store in stores:
        for key in [k for k, v in tx.state[store].items() if v["member_id"] == member_id]:
            del tx.state[store][key]


def update(tx, member_id, actor, body):
    member = get_active(tx, member_id)
    if not actor["organiser"]:
        if actor["id"] != member["id"]:
            raise Refused(403, "Only an organiser can change someone else's details.")
        if set(body) - {"name", "phone"}:
            raise Refused(403, "Ask an organiser to change that.")
    if "name" in body:
        member["name"] = clean_text(body["name"], "name", 100)
    if "phone" in body:
        member["phone"] = clean_text(body["phone"], "phone", 40, required=False)
    if "email" in body:
        email = email_address(body["email"])
        if email != member["email"]:
            if find_by_email(tx, email):
                raise Refused(409, "That email address belongs to another member record.")
            member["email"] = email
            _forget_logins(tx, member["id"], ["login_tokens"])
    if "organiser" in body:
        organiser = boolean(body["organiser"], "organiser")
        if not organiser:
            _keep_an_organiser(tx, member)
        member["organiser"] = organiser


def remove(tx, member_id):
    """Switch a member off. The record stays, for the club's trip history. No email to them."""
    member = get_active(tx, member_id)
    _keep_an_organiser(tx, member)
    member["active"] = False
    _forget_logins(tx, member["id"], ["login_tokens", "sessions"])
    trips.release_member(tx, member["id"])


# ---- logging in ----

def _issue(tx, store, member_id, life):
    expired = [k for k, v in tx.state[store].items() if parse_time(v["expires"]) <= tx.now]
    for key in expired:
        del tx.state[store][key]
    secret = secrets.token_urlsafe(32)
    tx.state[store][secret] = {"member_id": member_id, "expires": format_utc(tx.now + life)}
    return secret


def _holder(tx, store, secret):
    """The active member a token or session belongs to, or None."""
    entry = tx.state[store].get(secret) if isinstance(secret, str) else None
    if not entry or tx.now >= parse_time(entry["expires"]):
        return None
    member = tx.state["members"][str(entry["member_id"])]
    return member if member["active"] else None


def request_login(tx, body):
    """Email a link if the address is a member's. The reply never says whether it was."""
    member = find_by_email(tx, email_address(body.get("email")))
    if member and member["active"]:
        mail.login(tx, member, _issue(tx, "login_tokens", member["id"], LOGIN_LINK_LIFE))


def log_in(tx, body):
    member = _holder(tx, "login_tokens", body.get("token"))
    if not member:
        raise Refused(401, "That login link is not valid or has expired. Ask for a new one.")
    return {"session": _issue(tx, "sessions", member["id"], SESSION_LIFE),
            "member_id": member["id"], "organiser": member["organiser"]}


def for_session(tx, session):
    member = _holder(tx, "sessions", session)
    if not member:
        raise Refused(401, "Please log in.")
    return member
