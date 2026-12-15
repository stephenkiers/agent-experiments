"""Member calls: add, list, change, switch off."""

from .bookings import find, is_open, release, settle, tell_contacts
from .errors import bad_input, conflict, not_found
from . import validate


def normalise_email(address):
    return address.strip().lower()


def find_by_email(ctx, address):
    wanted = normalise_email(address)
    for m in ctx.state["members"].values():
        if normalise_email(m["email"]) == wanted:
            return m
    return None


def active_organisers(ctx):
    return [m for m in ctx.state["members"].values() if m["active"] and m["organiser"]]


def get_member(ctx, params):
    m = ctx.member(params["id"])
    if not m:
        raise not_found("There is no member with that number.")
    return m


def member_view(m):
    return {k: m[k] for k in ("id", "name", "email", "phone", "organiser", "active")}


def list_members(ctx, actor, params, query, body):
    members = sorted(ctx.state["members"].values(), key=lambda m: m["id"])
    return 200, {"members": [member_view(m) for m in members]}


def create_member(ctx, actor, params, query, body):
    address = validate.email(body.get("email"))
    name = validate.text(body, "name", what="The name")
    phone = validate.optional_text(body, "phone", "The phone number") or ""
    organiser = validate.boolean(body, "organiser", "The organiser flag") or False
    existing = find_by_email(ctx, address)
    if existing and existing["active"]:
        raise conflict("A member with that email address already exists.")
    if existing:
        # Same address as a removed member: switch the old record back on, keeping its id and history.
        existing.update(name=name, phone=phone, organiser=organiser, email=address, active=True)
        ctx.record("member_restored", actor, existing)
        return 201, {"id": existing["id"]}
    state = ctx.state
    member = {"id": state["next_member"], "name": name, "email": address, "phone": phone,
              "organiser": organiser, "active": True}
    state["next_member"] += 1
    state["members"][str(member["id"])] = member
    ctx.record("member_added", actor, member)
    return 201, {"id": member["id"]}


def require_not_last_organiser(ctx, member):
    if member["active"] and member["organiser"] and len(active_organisers(ctx)) <= 1:
        raise conflict("The club must always have at least one organiser, so the last organiser "
                       "cannot be removed or made an ordinary member.")


def update_member(ctx, actor, params, query, body):
    member = get_member(ctx, params)
    if not member["active"]:
        raise conflict("This member has been removed and cannot be changed.")
    new = {}
    if "name" in body:
        new["name"] = validate.text(body, "name", what="The name")
    if "phone" in body:
        new["phone"] = validate.optional_text(body, "phone", "The phone number") or ""
    if "email" in body:
        address = validate.email(body["email"])
        other = find_by_email(ctx, address)
        if other and other["id"] != member["id"]:
            raise conflict("Another member already has that email address.")
        new["email"] = address
    if "organiser" in body:
        flag = validate.boolean(body, "organiser", "The organiser flag")
        if flag is None:
            raise bad_input("The organiser flag must be true or false.")
        if not flag:
            require_not_last_organiser(ctx, member)
        new["organiser"] = flag
    member.update(new)
    if not member["organiser"]:
        for trip in ctx.state["trips"].values():
            if member["id"] in trip["contacts"]:
                trip["contacts"].remove(member["id"])
    if new:
        ctx.record("member_changed", actor, member)
    return 200, {}


def remove_member(ctx, actor, params, query, body):
    member = get_member(ctx, params)
    if not member["active"]:
        return 200, {}
    require_not_last_organiser(ctx, member)
    member["active"] = False
    state = ctx.state
    for table in ("sessions", "tokens"):
        for key in [k for k, v in state[table].items() if v["member_id"] == member["id"]]:
            del state[table][key]
    for trip in state["trips"].values():
        if member["id"] in trip["contacts"]:
            trip["contacts"].remove(member["id"])
        if not is_open(ctx, trip):
            continue  # past and cancelled trips keep their record
        section, _ = find(trip, member["id"])
        if section:
            release(ctx, trip, member["id"])
            ctx.record("dropout", actor, member, trip)
            if section == "going":
                tell_contacts(ctx, trip, "%s was removed from the club and gave up a place." % member["name"])
            settle(ctx, trip)
    ctx.record("member_removed", actor, member)
    return 200, {}
