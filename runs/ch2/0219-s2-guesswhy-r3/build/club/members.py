"""Members: adding, changing and switching off."""
from . import trips
from .errors import bad_request, conflict
from .auth import end_sessions


def _text(body, field, required):
    value = body.get(field)
    if value is None and not required:
        return None
    if not isinstance(value, str) or (required and not value.strip()):
        raise bad_request(f"{field} must be {'a non-empty ' if required else ''}text.")
    return value.strip()


def _email(club, body, own_id=None):
    email = _text(body, "email", True)
    if "@" not in email or " " in email.strip():
        raise bad_request("email must be an email address.")
    other = club.find_member_by_email(email)
    if other and other["id"] != own_id and other["active"]:
        raise conflict("Another member already has that email address.")
    return email


def _flag(body):
    value = body.get("organiser", False)
    if not isinstance(value, bool):
        raise bad_request("organiser must be true or false.")
    return value


def public(member):
    return {k: member[k] for k in ("id", "email", "name", "phone", "organiser", "active")}


def create_first_organiser(club, email):
    """Make sure the club's first organiser exists (only ever created once)."""
    if not email or club.find_member_by_email(email):
        return
    _add(club, None, email.strip(), email.split("@")[0], None, True)


def _add(club, actor, email, name, phone, organiser):
    member_id = club.store.next_id("member")
    member = {"id": member_id, "email": email, "name": name, "phone": phone,
              "organiser": organiser, "active": True}
    club.data["members"][str(member_id)] = member
    club.audit(actor, "member_added", member_id=member_id)
    return member


def add(club, actor, body):
    email = _email(club, body)
    name = _text(body, "name", True)
    phone = _text(body, "phone", False)
    organiser = _flag(body)
    old = club.find_member_by_email(email)
    if old:  # a removed member coming back: same record, so their trip history stays joined up
        old.update(email=email, name=name, phone=phone, organiser=organiser, active=True)
        club.audit(actor, "member_readded", member_id=old["id"])
        return {"id": old["id"]}
    return {"id": _add(club, actor, email, name, phone, organiser)["id"]}


def list_all(club):
    return {"members": [public(m) for m in club.data["members"].values()]}


def _check_organiser_left(club, member):
    if member["organiser"] and member["active"] and len(club.active_organisers()) <= 1:
        raise conflict("The club must always have an organiser.")


def update(club, actor, member_id, body):
    member = club.member(member_id)
    changes = {}
    if "name" in body:
        changes["name"] = _text(body, "name", True)
    if "phone" in body:
        changes["phone"] = _text(body, "phone", False)
    if "email" in body:
        changes["email"] = _email(club, body, own_id=member["id"])
    if "organiser" in body:
        changes["organiser"] = _flag(body)
        if not changes["organiser"]:
            _check_organiser_left(club, member)
    if not changes:
        raise bad_request("Nothing to change: give name, phone, email or organiser.")
    member.update(changes)
    if "organiser" in changes and not changes["organiser"]:
        trips.remove_contact(club, member["id"])
    club.audit(actor, "member_changed", member_id=member["id"], fields=sorted(changes))
    return {}


def remove(club, actor, member_id):
    """Switch a member off: no login, no places on future trips. History is kept."""
    member = club.member(member_id)
    if not member["active"]:
        return {}
    _check_organiser_left(club, member)
    member["active"] = False
    end_sessions(club, member["id"])
    trips.remove_contact(club, member["id"])
    trips.drop_from_future_trips(club, actor, member)
    club.audit(actor, "member_removed", member_id=member["id"])
    return {}
