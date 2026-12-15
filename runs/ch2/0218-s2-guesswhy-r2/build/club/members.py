"""Members, login links and sessions."""
import secrets
from datetime import timedelta

from .clock import format_time, parse_time
from .errors import bad_request, conflict, forbidden, not_found, unauthorised

MEMBER_FIELDS = {"email", "name", "phone", "organiser"}


def norm_email(address):
    return address.strip().lower()


def _clean_text(body, field, required, limit):
    value = body.get(field, "" if not required else None)
    if not isinstance(value, str) or (required and not value.strip()):
        raise bad_request("%s must be %s." % (field, "a non-empty text" if required else "text"))
    value = value.strip()
    if len(value) > limit:
        raise bad_request("%s is too long (at most %d characters)." % (field, limit))
    return value


def _clean_email(body):
    address = body.get("email")
    if (not isinstance(address, str) or address.strip().count("@") != 1
            or any(ch.isspace() for ch in address.strip())
            or not all(address.strip().split("@"))):
        raise bad_request("email must be an address like name@example.org.")
    return address.strip()


def find_by_email(ctx, address):
    wanted = norm_email(address)
    for member in ctx.store.data["members"].values():
        if norm_email(member["email"]) == wanted:
            return member
    return None


def organisers(ctx):
    return [m for m in ctx.store.data["members"].values() if m["active"] and m["organiser"]]


def add_member(ctx, actor, body):
    unknown = sorted(set(body) - MEMBER_FIELDS)
    if unknown:
        raise bad_request("Unknown field: %s." % ", ".join(unknown))
    email = _clean_email(body)
    name = _clean_text(body, "name", True, 200)
    phone = _clean_text(body, "phone", False, 50)
    is_organiser = body.get("organiser", False)
    if not isinstance(is_organiser, bool):
        raise bad_request("organiser must be true or false.")
    existing = find_by_email(ctx, email)
    if existing and existing["active"]:
        raise conflict("A member with that email address already exists.")
    if existing:  # a removed member comes back as the same person, history intact
        existing.update(name=name, phone=phone, organiser=is_organiser, active=True, email=email)
        member = existing
    else:
        member_id = ctx.store.next_id("member")
        member = {"id": member_id, "email": email, "name": name, "phone": phone,
                  "organiser": is_organiser, "active": True}
        ctx.store.data["members"][str(member_id)] = member
    ctx.audit(actor, "member_added", member_id=member["id"],
              detail="organiser" if is_organiser else "")
    return member


def seed_first_organiser(ctx):
    """On the very first start, create the club's first organiser from ORGANISER_EMAIL."""
    with ctx.store.transaction():
        if ctx.store.data["members"]:
            return
        name = ctx.first_organiser_email.split("@")[0]
        add_member(ctx, None, {"email": ctx.first_organiser_email, "name": name,
                               "phone": "", "organiser": True})


def remove_member(ctx, actor, member):
    from . import trips
    if not member["active"]:
        return
    if member["organiser"] and len(organisers(ctx)) == 1:
        raise conflict("This is the only organiser left; add another organiser first.")
    member["active"] = False
    state = ctx.store.data
    for table in ("sessions", "tokens"):
        for key in [k for k, v in state[table].items() if v["member_id"] == member["id"]]:
            del state[table][key]
    ctx.audit(actor, "member_removed", member_id=member["id"])
    for trip in state["trips"].values():
        if member["id"] in trip["contacts"]:
            trip["contacts"].remove(member["id"])
    trips.release_member(ctx, actor, member)


def public_member(member):
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "phone": member["phone"], "organiser": member["organiser"], "active": member["active"]}


# -- login links and sessions ----------------------------------------------------------------

def request_login(ctx, body):
    """Always looks the same from outside; mails only active members, at most N per hour."""
    address = body.get("email")
    if not isinstance(address, str) or not address.strip():
        raise bad_request("email is required.")
    key = norm_email(address)
    now = ctx.clock.now()
    attempts = ctx.store.data["login_attempts"]
    recent = [t for t in attempts.get(key, []) if now - parse_time(t) < timedelta(hours=1)]
    if len(recent) < ctx.config.get("login_links_per_hour"):
        recent.append(format_time(now))
        member = find_by_email(ctx, key)
        if member and member["active"]:
            days = ctx.config.get("login_link_days")
            token = secrets.token_urlsafe(24)
            ctx.store.data["tokens"][token] = {
                "member_id": member["id"], "expires_at": format_time(now + timedelta(days=days))}
            link = "%s?token=%s" % (ctx.config.get("login_url"), token)
            ctx.mailer.queue("login", member, link=link, valid_days=days)
    if recent:
        attempts[key] = recent
    else:
        attempts.pop(key, None)
    for other in [k for k, v in attempts.items()
                  if all(now - parse_time(t) >= timedelta(hours=1) for t in v)]:
        del attempts[other]


def _live(ctx, table, key):
    entry = ctx.store.data[table].get(key) if isinstance(key, str) else None
    if not entry or parse_time(entry["expires_at"]) <= ctx.clock.now():
        return None
    member = ctx.member(entry["member_id"])
    return member if member and member["active"] else None


def login(ctx, body):
    token = body.get("token")
    member = _live(ctx, "tokens", token)
    if member is None:
        raise unauthorised("That login link is not valid any more. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    expires = ctx.clock.now() + timedelta(days=ctx.config.get("session_days"))
    ctx.store.data["sessions"][session] = {"member_id": member["id"],
                                           "expires_at": format_time(expires)}
    return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}


def authenticate(ctx, header):
    """The member behind an `Authorization: Bearer <session>` header, or 401."""
    if not header or not header.startswith("Bearer "):
        raise unauthorised("Please log in.")
    member = _live(ctx, "sessions", header[len("Bearer "):].strip())
    if member is None:
        raise unauthorised("Your session has ended. Please log in again.")
    return member


def logout(ctx, header):
    ctx.store.data["sessions"].pop(header[len("Bearer "):].strip(), None)


def require_organiser(member):
    if not member["organiser"]:
        raise forbidden()
    return member


def target_member(ctx, actor, body):
    """Who an action is for: the caller, or (organisers only) the member named by member_id."""
    if "member_id" not in body or body["member_id"] == actor["id"]:
        return actor
    require_organiser(actor)
    member = ctx.member(body["member_id"]) if isinstance(body["member_id"], int) else None
    if member is None or not member["active"]:
        raise not_found("No such member.")
    return member
