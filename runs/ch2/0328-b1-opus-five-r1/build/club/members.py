"""Member records and their lifecycle.

A member record in ``state["members"]["<id>"]``:

    id          whole number, never reused
    email       normalised address (lower case, no spaces); unique among
                members, switched-off ones included.  None once erased.
    name        full name ("" once erased)
    phone       may be ""
    organiser   true/false
    active      false once switched off; switched-off members cannot log in
    erased      true once their personal details have been wiped
    created_at  UTC time string

Members are never deleted, so trip history keeps pointing at them.  An
erased member is shown everywhere as "Former member" (``display_name``).

Rules kept here, whoever calls:

* The club always has at least one active organiser: switching off, erasing
  or demoting the last one is refused (``last_organiser``).
* Switching someone off logs them out at once and kills their login links.
* Adding the address of a switched-off member brings their old record back
  (``revive``); old links and bookings are not restored.

**Hooks.**  Other features react to these changes without this module
knowing about them.  From a module's ``setup(app)``:

    app.member_hooks.switched_off.append(free_places)   # fn(state, member, now)
    app.member_hooks.demoted.append(drop_from_contacts)  # fn(state, member, now)

``switched_off`` runs when an active member is switched off (or erased),
after ``active`` is already false; ``demoted`` runs when an active member
stops being an organiser.  Switching off an organiser runs only
``switched_off``.  Hooks run inside the action's transaction, so anything
they change or mail is saved with it.
"""

from . import auth
from .clock import format_utc
from .errors import EMAIL_TAKEN, LAST_ORGANISER, ApiError
from .store import next_id
from .validate import normalise_email

FORMER_MEMBER = "Former member"


class Hooks:
    """Functions other features run when a member is switched off or demoted."""

    def __init__(self):
        self.switched_off = []
        self.demoted = []

    def run(self, kind, state, member, now):
        for hook in getattr(self, kind):
            hook(state, member, now)


def get(state, member_id):
    """The member with this id, or None."""
    return state["members"].get(str(member_id))


def find_by_email(state, address):
    """The member with this address (compared ignoring case and spaces), or None."""
    wanted = normalise_email(address)
    for member in state["members"].values():
        if member["email"] == wanted:
            return member
    return None


def display_name(member):
    """The name to show for a member; "Former member" once erased."""
    return FORMER_MEMBER if member.get("erased") else member["name"]


def short_name(member):
    """First name and last initial ("Mary O."), as members see each other.

    A single name is shown whole; an erased member is "Former member".
    """
    if member.get("erased"):
        return FORMER_MEMBER
    parts = member["name"].split()
    if len(parts) < 2:
        return member["name"]
    return f"{parts[0]} {parts[-1][0].upper()}."


def view(member):
    """A member as organisers see them in ``GET /members``."""
    return {
        "id": member["id"],
        "name": display_name(member),
        "email": member["email"],
        "phone": member["phone"],
        "organiser": member["organiser"],
        "active": member["active"],
    }


def own_view(member):
    """A member as they see themselves in ``GET /members/me``."""
    return {key: member[key] for key in ("id", "name", "email", "phone", "organiser")}


def add(state, email, name, phone="", organiser=False, now=None):
    """Create a member record and return it.  The caller checks the address is free."""
    member_id = next_id(state, "member")
    member = {
        "id": member_id,
        "email": normalise_email(email),
        "name": name,
        "phone": phone,
        "organiser": organiser,
        "active": True,
        "erased": False,
        "created_at": format_utc(now) if now else None,
    }
    state["members"][str(member_id)] = member
    return member


def seed_first_organiser(state, email, now):
    """On the very first start, make ORGANISER_EMAIL an organiser."""
    name = email.split("@", 1)[0]
    return add(state, email, name=name, organiser=True, now=now)


def revive(member, name, phone, organiser):
    """Bring a switched-off member back with fresh details."""
    member.update(active=True, name=name, phone=phone, organiser=organiser)


def check_email_free(state, email, member=None):
    """Refuse if another record (switched off or not) already has this address."""
    holder = find_by_email(state, email)
    if holder is not None and holder is not member:
        raise ApiError(EMAIL_TAKEN, "Another member already has that email address.")


def check_not_last_organiser(state, member):
    """Refuse if ``member`` is the club's only active organiser."""
    if not (member["organiser"] and member["active"]):
        return
    others = [m for m in state["members"].values()
              if m["organiser"] and m["active"] and m["id"] != member["id"]]
    if not others:
        raise ApiError(LAST_ORGANISER, "The club must always have an organiser. "
                                       "Make someone else an organiser first.")


def set_email(state, member, email):
    """Change a member's address; links sent to the old one stop working."""
    check_email_free(state, email, member)
    member["email"] = email
    auth.drop_login_links(state, member["id"])


def demote(state, member, now, hooks):
    check_not_last_organiser(state, member)
    member["organiser"] = False
    if member["active"]:
        hooks.run("demoted", state, member, now)


def switch_off(state, member, now, hooks):
    """Switch a member off: logged out at once, links dead, hooks run.  True if it changed."""
    if not member["active"]:
        return False
    check_not_last_organiser(state, member)
    member["active"] = False
    auth.log_out_everywhere(state, member["id"])
    hooks.run("switched_off", state, member, now)
    return True


def erase(state, member, now, hooks):
    """Switch a member off and wipe their name, email and phone.  True if it changed.

    Undelivered mail to them is dropped too, so their address does not linger
    in the failed-mail list.
    """
    if member.get("erased"):
        return False
    switch_off(state, member, now, hooks)
    address = member["email"]
    for key in [k for k, m in state["mail"].items() if m["message"]["to"] == address]:
        del state["mail"][key]
    member.update(name="", email=None, phone="", organiser=False, erased=True)
    return True
