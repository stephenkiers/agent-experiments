"""Club members: added, changed and switched off by organisers (never deleted)."""
import logging

from . import auth, mail, trips
from .errors import bad_request, conflict
from .model import (active_organisers, find_by_email, next_id, normalise_email, record,
                    require_member, require_text)
from .timeutil import format_time

log = logging.getLogger("club.members")


def _clean_fields(data, partial):
    """Validate the member fields present in `data`; returns the cleaned ones."""
    out = {}
    if not partial or "email" in data:
        out["email"] = normalise_email(data.get("email"))
        if out["email"] is None:
            raise bad_request("email must be a valid email address.")
    if not partial or "name" in data:
        out["name"] = require_text(data, "name")
    if "phone" in data or not partial:
        phone = data.get("phone", "")
        if not isinstance(phone, str) or len(phone) > 50:
            raise bad_request("phone must be text.")
        out["phone"] = phone.strip()
    if "organiser" in data:
        if not isinstance(data["organiser"], bool):
            raise bad_request("organiser must be true or false.")
        out["organiser"] = data["organiser"]
    return out


def serialise(member):
    return {k: member[k] for k in ("id", "email", "name", "phone", "organiser", "active")}


def add_member(ctx, actor, data, welcome=True):
    fields = _clean_fields(data, partial=False)
    fields.setdefault("organiser", False)
    existing = find_by_email(ctx, fields["email"])
    if existing and existing["active"]:
        raise conflict("A member with that email address already exists.")
    if existing:  # same person coming back: switch the old record on, keep its history
        existing.update(fields, active=True)
        member = existing
    else:
        member_id = next_id(ctx.state, "member")
        member = {"id": member_id, "active": True, "created": format_time(ctx.now()), **fields}
        ctx.state["members"][str(member_id)] = member
    record(ctx, actor, "member_added", member=member,
           detail="re-added" if existing else "added")
    if welcome:
        mail.enqueue(ctx, member["email"], "welcome", {"name": member["name"]},
                     reply_to=[ctx.config.club_contact] if ctx.config.club_contact else [])
    return member


def update_member(ctx, actor, member_id, data):
    member = require_member(ctx, member_id)
    fields = _clean_fields(data, partial=True)
    if not fields:
        raise bad_request("Nothing to change: give name, phone, email or organiser.")
    if "email" in fields:
        other = find_by_email(ctx, fields["email"])
        if other and other["id"] != member["id"]:
            raise conflict("A member with that email address already exists.")
    if fields.get("organiser") is False and member["organiser"] and member["active"]:
        _require_another_organiser(ctx, member)
    member.update(fields)
    if not member["organiser"]:
        trips.drop_contact(ctx, member["id"])
    record(ctx, actor, "member_changed", member=member,
           detail="changed " + ", ".join(sorted(fields)))
    return member


def _require_another_organiser(ctx, member):
    if not [m for m in active_organisers(ctx) if m["id"] != member["id"]]:
        raise conflict("The club must always have an organiser, so the last one "
                       "cannot be removed or demoted.")


def remove_member(ctx, actor, member_id):
    member = require_member(ctx, member_id)
    if not member["active"]:
        return
    if member["organiser"]:
        _require_another_organiser(ctx, member)
    member["active"] = False
    auth.end_all_for(ctx, member["id"])
    trips.drop_contact(ctx, member["id"])
    trips.remove_from_future_trips(ctx, member)
    record(ctx, actor, "member_removed", member=member)


def ensure_first_organiser(ctx, email):
    """Make sure the club's first organiser exists (called at every start)."""
    if find_by_email(ctx, email):
        return
    local = email.split("@")[0]
    add_member(ctx, None, {"email": email, "name": local, "phone": "", "organiser": True},
               welcome=False)
    log.info("created the first organiser %s", email)
