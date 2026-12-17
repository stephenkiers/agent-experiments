"""Member records, shared by everything that needs to know who someone is.

A member is stored in ``state["members"][str(id)]`` as::

    {"id": 1, "email": "mary@example.org", "name": "Mary Oak", "phone": "",
     "organiser": true, "active": true, "erased": false,
     "created_at": "2027-...Z"}

Members are never deleted: switching someone off sets ``active`` to false so
trip history keeps them (client answer Q18/Q19). ``email`` is stored
normalised (lower case, no spaces) so comparisons are simple.

Erasing (plan item 29) switches the member off and wipes ``email`` (to null),
``name`` and ``phone`` (to ""), setting ``erased``. Wherever the member is
shown after that, use ``display_name`` / ``log_name``, which give
"Former member". An erased record can never be revived, since it no longer
has an address to match.
"""

from . import clock
from .store import next_id
from .validate import normalise_email

FORMER_MEMBER = "Former member"


def get_member(state, member_id):
    return state["members"].get(str(member_id))


def find_by_email(state, email):
    """The member (active or not) with this address, or None."""
    wanted = normalise_email(email)
    for member in state["members"].values():
        if member["email"] and member["email"] == wanted:
            return member
    return None


def active_organisers(state):
    return [m for m in state["members"].values() if m["active"] and m["organiser"]]


def is_last_organiser(state, member):
    """True if switching off or demoting ``member`` would leave no organiser."""
    if not (member["active"] and member["organiser"]):
        return False
    return all(m["id"] == member["id"] for m in active_organisers(state))


def is_erased(member):
    return bool(member.get("erased"))


def add_member(state, email, name, phone="", organiser=False, now=None):
    member_id = next_id(state, "member")
    member = {
        "id": member_id,
        "email": normalise_email(email),
        "name": name,
        "phone": phone or "",
        "organiser": bool(organiser),
        "active": True,
        "erased": False,
        "created_at": clock.to_iso(now) if now else None,
    }
    state["members"][str(member_id)] = member
    return member


def erase_details(member):
    """Wipe the personal details of an (already switched-off) member."""
    member["email"] = None
    member["name"] = ""
    member["phone"] = ""
    member["organiser"] = False
    member["erased"] = True


def display_name(member):
    """The member's full name, or "Former member" once erased."""
    if is_erased(member):
        return FORMER_MEMBER
    return member["name"]


def log_name(member):
    """How the organiser log names someone: their address, or "Former member"."""
    if is_erased(member) or not member["email"]:
        return FORMER_MEMBER
    return member["email"]


def short_name(member):
    """First name and initial of the last name, e.g. "Mary O." (plan item 40).

    Someone with a single name is shown by that name; an erased member is
    "Former member".
    """
    if is_erased(member):
        return FORMER_MEMBER
    words = member["name"].split()
    if not words:
        return FORMER_MEMBER
    if len(words) == 1:
        return words[0]
    return f"{words[0]} {words[-1][0].upper()}."


def describe(member):
    """The organiser's view of a member (``GET /members``)."""
    return {
        "id": member["id"],
        "name": display_name(member),
        "email": member["email"],
        "phone": member["phone"],
        "organiser": member["organiser"],
        "active": member["active"],
    }


def describe_self(member):
    """A member's view of their own record (``GET /members/me``)."""
    return {
        "id": member["id"],
        "name": member["name"],
        "email": member["email"],
        "phone": member["phone"],
        "organiser": member["organiser"],
    }


def default_name_for(email):
    """A starting name for someone known only by address (the first organiser)."""
    local = normalise_email(email).split("@", 1)[0]
    words = [w for w in local.replace(".", " ").replace("_", " ").replace("-", " ").split() if w]
    return " ".join(w.capitalize() for w in words) or "Organiser"
