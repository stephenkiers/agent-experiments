"""Members: finding them, and the rules for names and addresses."""

from .errors import Refusal


def address_key(email):
    """Two addresses are the same if they differ only in case or spaces."""
    return "".join(email.split()).casefold()


def first_name(name):
    return name.split()[0]


def short_name(name):
    """How other walkers see someone: "Mary O.". A single name is shown whole."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def by_email(state, email):
    key = address_key(email)
    return next((m for m in state["members"].values()
                 if address_key(m["email"]) == key), None)


def get(state, member_id):
    member = state["members"].get(str(member_id))
    if member is None:
        raise Refusal(404, "We could not find that member.")
    return member


def get_active(state, member_id):
    member = get(state, member_id)
    if not member["active"]:
        raise Refusal(409, "That person is no longer a member of the club.")
    return member


def add_record(state, email, name, phone, organiser):
    member = {"id": state["next_member_id"], "email": email, "name": name,
              "phone": phone, "organiser": organiser, "active": True}
    state["members"][str(member["id"])] = member
    state["next_member_id"] += 1
    return member


def active_organisers(state):
    return [m for m in state["members"].values() if m["organiser"] and m["active"]]
