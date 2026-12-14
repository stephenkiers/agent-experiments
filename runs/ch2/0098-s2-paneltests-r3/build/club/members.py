"""Adding, correcting, removing and erasing members."""
from . import places, validate
from .bookings import remove_booking
from .context import FORMER
from .errors import Refused

_NAME = "A member needs a name."
_PHONE = "The phone number must be text."


def _by_email(ctx, address):
    return ctx.one("SELECT * FROM members WHERE email_key = ?", validate.email_key(address))


def create_first_organiser(ctx, address):
    """Only on the very first start, so a removed organiser stays removed."""
    if ctx.one("SELECT 1 FROM meta WHERE key = 'first_organiser'"):
        return
    address = validate.email(address)
    member_id = ctx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) "
        "VALUES (?, ?, 'Organiser', '', 1)", address, validate.email_key(address)).lastrowid
    ctx.run("INSERT INTO meta VALUES ('first_organiser', ?)", str(member_id))


def add(ctx, actor, body):
    address = validate.email(body.get("email"))
    name = validate.text(body.get("name"), _NAME)
    phone = validate.text(body.get("phone"), _PHONE, required=False)
    organiser = validate.flag(body.get("organiser", False), "organiser")
    existing = _by_email(ctx, address)
    if existing and existing["active"]:
        raise Refused("A member with that email address already exists.")
    if existing:  # a returning member gets their old record and history back
        member_id = existing["id"]
        ctx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, "
                "hidden = 0, active = 1 WHERE id = ?",
                address, name, phone, organiser, member_id)
    else:
        member_id = ctx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) "
            "VALUES (?, ?, ?, ?, ?)",
            address, validate.email_key(address), name, phone, organiser).lastrowid
    ctx.log("member_added", actor["id"], member_id, organiser=organiser)
    ctx.mail("welcome", member_id)
    return member_id


def _keep_an_organiser(ctx, member):
    count = ctx.one("SELECT COUNT(*) FROM members WHERE active = 1 AND organiser = 1")[0]
    if member["active"] and member["organiser"] and count <= 1:
        raise Refused("The club must have at least one organiser.")


def _end_logins(ctx, member_id):
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    ctx.drop_mail(member_id, kinds=["login"])


def update(ctx, actor, member_id, body):
    validate.known_fields(body, ["name", "phone", "email", "organiser", "hidden"])
    member = ctx.member(member_id)
    if member["erased"]:
        raise Refused("This member's details have been erased.")
    changes = {}
    if "name" in body:
        changes["name"] = validate.text(body["name"], _NAME)
    if "phone" in body:
        changes["phone"] = validate.text(body["phone"], _PHONE, required=False)
    if "hidden" in body:
        changes["hidden"] = validate.flag(body["hidden"], "hidden")
    if "organiser" in body:
        changes["organiser"] = validate.flag(body["organiser"], "organiser")
        if changes["organiser"] and not member["active"]:
            raise Refused("A removed member cannot be made an organiser.")
        if not changes["organiser"] and member["organiser"]:
            _keep_an_organiser(ctx, member)
            ctx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    if "email" in body:
        address = validate.email(body["email"])
        key = validate.email_key(address)
        other = _by_email(ctx, address)
        if other and other["id"] != member_id:
            raise Refused("Another member, current or removed, has that email address.")
        changes["email"] = address
        if key != member["email_key"]:
            changes["email_key"] = key
            _end_logins(ctx, member_id)
    for column, value in changes.items():  # column names come from the list above
        ctx.run("UPDATE members SET %s = ? WHERE id = ?" % column, value, member_id)
    ctx.log("member_updated", actor["id"], member_id,
            changed=sorted(set(changes) - {"email_key"}))


def remove(ctx, actor, member_id):
    """Switches a member off and passes on their places. They are not emailed."""
    member = ctx.member(member_id)
    if not member["active"]:
        raise Refused("That member has already been removed.")
    _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    ctx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    _end_logins(ctx, member_id)
    ctx.drop_mail(member_id)
    ctx.log("member_removed", actor["id"], member_id)
    upcoming = ctx.all(
        "SELECT b.trip_id, b.status, b.guest FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ?", member_id, ctx.now)
    for entry in upcoming:
        remove_booking(ctx, entry["trip_id"], member_id)
        if entry["status"] == "going":
            guest = "" if entry["guest"] is None else " and their guest"
            places.alert_contacts(ctx, entry["trip_id"], "%s%s came off the trip." % (
                member["name"], guest))
        places.settle_places(ctx, entry["trip_id"])
        places.announce(ctx, entry["trip_id"])


def erase(ctx, actor, member_id):
    """Wipes a removed member's details, leaving an anonymous history."""
    member = ctx.member(member_id)
    if member["active"]:
        raise Refused("Remove the member before erasing their details.")
    if member["erased"]:
        return
    guests = [r["guest"] for r in ctx.all(
        "SELECT guest FROM bookings WHERE member_id = ?", member_id) if r["guest"]]
    # Unsent mail to them, or naming them, keeps no wording.
    ctx.run("UPDATE mail SET body = '', error = '' WHERE member_id = ?", member_id)
    for words in [member["name"], *guests]:
        ctx.run("UPDATE mail SET body = '' WHERE kind = 'contacts_alert' AND instr(body, ?)",
                words)
    ctx.run("DELETE FROM link_requests WHERE email_key = ?", member["email_key"])
    ctx.run("UPDATE bookings SET guest = '' WHERE member_id = ? AND guest IS NOT NULL",
            member_id)
    ctx.run("UPDATE members SET name = ?, email = '', email_key = NULL, phone = '', "
            "erased = 1 WHERE id = ?", FORMER, member_id)
    ctx.log("member_erased", actor["id"], member_id)


def listing(ctx):
    return [{
        "id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
        "organiser": bool(m["organiser"]), "hidden": bool(m["hidden"]),
        "active": bool(m["active"]),
    } for m in ctx.all("SELECT * FROM members ORDER BY id")]
