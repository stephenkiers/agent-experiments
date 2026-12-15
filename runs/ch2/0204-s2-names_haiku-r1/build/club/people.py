"""Looking up members, and how their names may be shown."""

import re

from .errors import ApiError

ERASED_NAME = "Former member"
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalise_email(raw):
    """Addresses are compared ignoring case and spaces."""
    return "".join(str(raw).split()).lower()


def is_valid_email(email):
    return bool(_EMAIL.match(email))


def parse_email(raw):
    """Return the normalised address, or raise ApiError(400)."""
    if not isinstance(raw, str):
        raise ApiError(400, "Please give an email address.")
    email = normalise_email(raw)
    if not is_valid_email(email):
        raise ApiError(400, "That doesn't look like a valid email address.")
    return email


def find_by_email(state, email):
    """The member record with this (normalised) address, active or switched off."""
    return next((m for m in state["members"].values() if m["email"] == email), None)


def get_member(state, member_id):
    return state["members"].get(str(member_id))


def require_member(state, member_id):
    member = get_member(state, member_id)
    if member is None:
        raise ApiError(404, "There's no member with that number.")
    return member


def is_organiser(member):
    """True for a member who is switched on and is an organiser."""
    return member is not None and member["active"] and member["organiser"]


def active_organisers(state):
    return sorted((m for m in state["members"].values() if is_organiser(m)), key=lambda m: m["id"])


def contact_members(state, trip):
    """The trip's contacts who are still organisers, in the trip's order."""
    members = []
    for member_id in trip["contacts"]:
        member = get_member(state, member_id)
        if is_organiser(member):
            members.append(member)
    return members


def public_name(member):
    """The name other members see: first name and the initial of the last word, e.g. 'Mary O.'.

    A one-word name is shown as it is. Erased members show as 'Former member'.
    """
    if member["erased"]:
        return ERASED_NAME
    words = member["name"].split()
    if len(words) <= 1:
        return " ".join(words)
    return f"{words[0]} {words[-1][0]}."
