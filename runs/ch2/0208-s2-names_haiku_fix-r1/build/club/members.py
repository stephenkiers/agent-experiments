"""Member administration: adding, changing, switching off, and erasing members.

Members are never deleted. "Remove" switches a member off: they can't log in,
and their places on future trips are given up and passed on. "Erase" also
removes their name, email, phone and guest names from the record, leaving an
unnamed entry in trip history.
"""

from .errors import ApiError
from .fields import flag, text
from .history import audit, scrub_member
from .mail import club_contact_list, queue
from .people import (
    ERASED_NAME,
    active_organisers,
    find_by_email,
    get_member,
    is_organiser,
    parse_email,
    require_member,
)
from .trips import release_member_places


def member_view(member):
    """The member as organisers see them (GET /members)."""
    return {
        "id": member["id"],
        "email": member["email"],
        "name": member["name"],
        "phone": member["phone"],
        "organiser": member["organiser"],
        "active": member["active"],
    }


def list_members(state):
    return [member_view(m) for m in sorted(state["members"].values(), key=lambda m: m["id"])]


def _new_member(state, email, name, phone, organiser):
    state["counters"]["member"] += 1
    member = {
        "id": state["counters"]["member"],
        "email": email,
        "name": name,
        "phone": phone,
        "organiser": organiser,
        "active": True,
        "erased": False,
    }
    state["members"][str(member["id"])] = member
    return member


def create_first_organiser(ctx, state, email, name):
    """Set up the club's first organiser, when the service starts for the first time."""
    member = _new_member(state, email, name, "", True)
    audit(state, ctx, "member_add", member=member)
    state["initialised"] = True
    return member


def add_member(ctx, state, actor, body):
    """Add a member, or switch an earlier one back on, and send them a welcome email."""
    email = parse_email(body.get("email"))
    name = text(body.get("name"), "name", 200, required=True)
    phone = text(body.get("phone"), "phone number", 50)
    organiser = flag(body.get("organiser"), "organiser", False)

    existing = find_by_email(state, email)
    if existing is not None and existing["active"]:
        raise ApiError(409, "A member with that email address already exists.")
    if existing is not None:
        # Switched off earlier: back on, with the history it had. Lost bookings are not restored.
        member = existing
        member.update(active=True, name=name, phone=phone, organiser=organiser)
    else:
        member = _new_member(state, email, name, phone, organiser)
    audit(state, ctx, "member_add", member=member, by=actor)
    queue(
        ctx,
        state,
        "welcome",
        email,
        {"member_name": name, "link": f"{ctx.settings['site_url']}/login"},
        club_contact_list(ctx.settings),
    )
    return member["id"]


def import_members(ctx, state, rows):
    """Load members from (line number, row) pairs of a CSV file. No welcome emails are sent.

    Addresses already on file are skipped. Returns (added, skipped, errors).
    """
    added, skipped, errors = 0, 0, []
    for line, row in rows:
        try:
            email = parse_email(row.get("email"))
            name = text(row.get("name"), "name", 200, required=True)
            phone = text(row.get("phone"), "phone number", 50)
        except ApiError as exc:
            errors.append((line, exc.message))
            continue
        if find_by_email(state, email) is not None:
            skipped += 1
            continue
        member = _new_member(state, email, name, phone, False)
        audit(state, ctx, "member_add", member=member)
        added += 1
    return added, skipped, errors


def _ensure_another_organiser(state, member):
    if not [o for o in active_organisers(state) if o["id"] != member["id"]]:
        raise ApiError(
            409,
            "This is the only organiser left, so the club would have nobody to run it. "
            "Make someone else an organiser first.",
        )


def _prune_contacts(state):
    """Take people who are no longer organisers off every trip's contact list."""
    for trip in state["trips"].values():
        trip["contacts"] = [c for c in trip["contacts"] if is_organiser(get_member(state, c))]


def update_member(ctx, state, actor, member_id, body):
    member = require_member(state, member_id)
    if member["erased"]:
        raise ApiError(409, "This member's details have been erased, so they can't be changed.")

    changes = {}
    if "email" in body:
        email = parse_email(body["email"])
        other = find_by_email(state, email)
        if other is not None and other["id"] != member["id"]:
            raise ApiError(409, "Another member already uses that email address.")
        changes["email"] = email
    if "name" in body:
        changes["name"] = text(body["name"], "name", 200, required=True)
    if "phone" in body:
        changes["phone"] = text(body["phone"], "phone number", 50)
    if "organiser" in body:
        changes["organiser"] = flag(body["organiser"], "organiser", member["organiser"])

    if changes.get("organiser") is False and is_organiser(member):
        _ensure_another_organiser(state, member)
    member.update(changes)
    if changes.get("organiser") is False:
        _prune_contacts(state)
    audit(state, ctx, "member_update", member=member, by=actor)
    return member_view(member)


def remove_member(ctx, state, actor, member):
    """Switch a member off and give up their places on future trips."""
    if not member["active"]:
        return
    if is_organiser(member):
        _ensure_another_organiser(state, member)
    member["active"] = False
    release_member_places(ctx, state, member)
    _prune_contacts(state)
    audit(state, ctx, "member_remove", member=member, by=actor)


def erase_member(ctx, state, actor, member):
    """Remove a member and blank their personal details everywhere they appear."""
    if member["erased"]:
        return
    remove_member(ctx, state, actor, member)
    member_id = member["id"]
    member.update(name=ERASED_NAME, email=None, phone="", erased=True)
    for trip in state["trips"].values():
        for booking in trip["bookings"]:
            if booking["member_id"] == member_id and booking["guest_name"]:
                booking["guest_name"] = ERASED_NAME
    scrub_member(state, member_id)
    audit(state, ctx, "member_erase", by=actor)
