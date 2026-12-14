"""The club's members."""
from . import audit, auth, emails, fields, roster, signups
from .errors import Refused

OWN_FIELDS = ("name", "phone")  # what members may change about themselves
ALL_FIELDS = ("email", "name", "phone", "organiser")


def _view(member):
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "former": bool(member["former"])}


def _checked(body, name):
    if name == "email":
        return fields.email(body)
    if name == "name":
        return fields.text(body, "name")
    if name == "phone":
        return fields.text(body, "phone", required=False, limit=50)
    return fields.flag(body, "organiser")


def me(tx, user, query):
    return 200, _view(user)


def list_members(tx, user, query):
    """Current members, or with ?former=true those who have left."""
    rows = tx.all("SELECT * FROM members WHERE former = ? ORDER BY name COLLATE NOCASE, id",
                  query.get("former") == "true")
    return 200, {"members": [_view(row) for row in rows]}


def add_member(tx, user, body):
    values = [_checked(body, name) for name in ALL_FIELDS]
    existing = tx.one("SELECT * FROM members WHERE email = ?", values[0])
    if existing and not existing["former"]:
        raise Refused(409, "there is already a member with that email address")
    if existing:  # someone coming back keeps their history
        member_id = existing["id"]
        tx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, former = 0 "
               "WHERE id = ?", *values, member_id)
    else:
        member_id = tx.run("INSERT INTO members (email, name, phone, organiser) "
                           "VALUES (?, ?, ?, ?)", *values).lastrowid
    emails.welcome(tx, roster.current_member(tx, member_id))
    audit.record(tx, user, "member_added", member_id, email=values[0], organiser=values[3])
    return 201, {"id": member_id}


def _keep_an_organiser(tx, member):
    if member["organiser"] and len(roster.organisers(tx)) == 1:
        raise Refused(409, "the club needs at least one organiser")


def _apply(tx, member, body, allowed):
    """Change the fields given; return {name: [old, new]} for those that differ."""
    fields.only(body, *allowed)
    values = {name: _checked(body, name) for name in allowed if name in body}
    changes = {name: [member[name], value] for name, value in values.items()
               if value != member[name]}
    if "email" in changes and tx.one("SELECT 1 FROM members WHERE email = ? AND id != ?",
                                     values["email"], member["id"]):
        raise Refused(409, "that email address belongs to another member, current or former")
    if "organiser" in changes and not values["organiser"]:
        _keep_an_organiser(tx, member)
    for name in changes:  # names come from ALL_FIELDS, never the caller
        tx.run(f"UPDATE members SET {name} = ? WHERE id = ?", values[name], member["id"])
    return changes


def update_me(tx, user, body):
    _apply(tx, user, body, OWN_FIELDS)
    return 200, _view(roster.current_member(tx, user["id"]))


def update_member(tx, user, body, member_id):
    if not user["organiser"]:
        if member_id != user["id"]:
            raise Refused(403, "only organisers can do that")
        if set(body) - set(OWN_FIELDS):
            raise Refused(403, "you can change your name and phone; ask an organiser for the rest")
        return update_me(tx, user, body)

    member = roster.current_member(tx, member_id)
    changes = _apply(tx, member, body, ALL_FIELDS)
    after = roster.current_member(tx, member_id)
    if after["email"].lower() != member["email"].lower():
        # The old address may belong to a stranger.
        auth.end_all_logins(tx, member_id)
    if changes:
        what = []
        if "email" in changes:
            what.append(f"Your email address is now {after['email']}.")
        if "name" in changes:
            what.append(f"Your name is now {after['name']}.")
        if "phone" in changes:
            what.append(f"Your phone number is now {after['phone'] or 'blank'}.")
        if "organiser" in changes:
            what.append("You are now an organiser." if after["organiser"]
                        else "You are no longer an organiser.")
        emails.details_changed(tx, after, what)
        audit.record(tx, user, "member_changed", member_id, changes=changes)
    return 200, _view(after)


def remove_member(tx, user, body, member_id):
    """Make someone a former member. Their past trips stay on record."""
    member = roster.current_member(tx, member_id)
    _keep_an_organiser(tx, member)
    signups.withdraw_from_coming_trips(tx, member)
    tx.run("UPDATE members SET former = 1, organiser = 0 WHERE id = ?", member_id)
    auth.end_all_logins(tx, member_id)
    emails.removed(tx, member)
    audit.record(tx, user, "member_removed", member_id, name=member["name"])
    return 200, {}


def ensure_organiser(tx, address):
    """At every start, the address in ORGANISER_EMAIL is made an organiser, so
    that a mistake in it can be put right by restarting."""
    address = fields.email({"email": address})
    member = tx.one("SELECT * FROM members WHERE email = ?", address)
    if member and member["organiser"] and not member["former"]:
        return
    if member:
        member_id = member["id"]
        tx.run("UPDATE members SET organiser = 1, former = 0 WHERE id = ?", member_id)
    else:
        member_id = tx.run("INSERT INTO members (email, name, organiser) "
                           "VALUES (?, 'Organiser', 1)", address).lastrowid
    audit.record(tx, None, "organiser_set_at_start", member_id, email=address)
