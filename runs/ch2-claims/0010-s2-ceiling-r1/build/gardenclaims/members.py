"""Who belongs to the group, and what they may do."""
import re

from .errors import Refusal, conflict, invalid

_EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+")


def valid_email(value):
    return isinstance(value, str) and len(value) <= 254 and bool(_EMAIL.fullmatch(value.strip()))


def active_treasurers(state):
    return [m for m in state["members"].values() if m["treasurer"] and not m["removed"]]


def find_by_email(state, email):
    wanted = email.strip().casefold()
    return next((m for m in state["members"].values() if m["email"].casefold() == wanted), None)


def create(state, email, name, treasurer=False, examiner=False):
    """Add a member. Someone who was removed gets their old record (and claims) back."""
    member = find_by_email(state, email)
    if member and not member["removed"]:
        raise Refusal(409, "There is already a member with that email address.", "email")
    if not member:
        member = {"id": state["next_member_id"]}
        state["next_member_id"] += 1
        state["members"][str(member["id"])] = member
    member.update(email=email.strip(), name=name, treasurer=treasurer,
                  examiner=examiner, removed=False)
    return member


def add(state, body):
    email, name = body.get("email"), body.get("name")
    if not valid_email(email):
        raise invalid("email", "Give a valid email address.")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100 \
            or not name.strip().isprintable():
        raise invalid("name", "Give the member's name, on one line, up to 100 characters.")
    roles = {}
    for role in ("treasurer", "examiner"):
        roles[role] = body.get(role) or False
        if not isinstance(roles[role], bool):
            raise invalid(role, f'"{role}" must be true or false.')
    if roles["treasurer"] and roles["examiner"]:
        raise invalid("examiner", "The independent examiner cannot also be a treasurer.")
    return create(state, email, name.strip(), **roles)


def remove(state, member_id):
    member = state["members"].get(member_id)
    if not member or member["removed"]:
        raise Refusal(404, "There is no member with that number.")
    if member["treasurer"] and len(active_treasurers(state)) == 1:
        raise conflict("This is the only treasurer. Add another treasurer first.")
    member["removed"] = True
    for table in ("sessions", "logins"):
        state[table] = {k: v for k, v in state[table].items() if v["member_id"] != member["id"]}
    state["outbox"] = [m for m in state["outbox"]
                       if not (m["kind"] == "login" and m["member_id"] == member["id"])]
