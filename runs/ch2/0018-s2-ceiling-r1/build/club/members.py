"""Adding and removing members (organisers only)."""

from . import auth, fields, journal, people, places
from .errors import Refusal


def add(app, state, now, actor, body):
    email = fields.email(body)
    name = fields.text(body, "name", "a name")
    phone = fields.text(body, "phone", "a phone number", required=False, limit=50)
    organiser = fields.flag(body, "organiser", "whether this person is an organiser")

    member = people.by_email(state, email)
    if member is None:
        member = people.add_record(state, email, name, phone, organiser)
    elif member["active"]:
        raise Refusal(409, "There is already a member with that email address.")
    else:  # someone coming back keeps their history
        member.update(email=email, name=name, phone=phone,
                      organiser=organiser, active=True)
    journal.record(state, now, actor, "added member", member=member)
    return 201, {"id": member["id"]}


def remove(app, state, now, actor, member_id):
    """Switch a member off. Past trips keep them; future places are freed."""
    member = people.get(state, member_id)
    if not member["active"]:
        return 200, {}
    if member["organiser"] and len(people.active_organisers(state)) == 1:
        raise Refusal(409, "The club needs at least one organiser, so this one cannot be removed.")

    member["active"] = False
    auth.forget(state, member["id"])
    for trip in state["trips"].values():
        if member["id"] in trip["contacts"]:
            trip["contacts"].remove(member["id"])
        if not trip["cancelled"] and not places.has_started(trip, now):
            trip["bookings"] = [b for b in trip["bookings"] if b["member_id"] != member["id"]]
    journal.record(state, now, actor, "removed member", member=member)
    return 200, {}


def listing(app, state, now, actor):
    """Organisers need ids to act for people and to choose trip contacts."""
    keys = ("id", "email", "name", "phone", "organiser", "active")
    return 200, {"members": [{k: m[k] for k in keys}
                             for m in state["members"].values()]}
