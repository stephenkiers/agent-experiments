"""The membership list. Members are switched off, never deleted.

Every function raises sqlite3.Error if the database fails, which undoes the whole
transaction. `actor` must be the logged-in member; callers check that adding and
removing are done by an organiser. None of them reads or writes files.
"""
from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any

from . import auth, bookings, fields, limits
from .context import Work
from .errors import Refused
from .fields import Body
from .models import Action, Member

FIRST_ORGANISER_NAME = "Organiser"  # never part of their address, which members could see


def view(member: Member) -> dict[str, Any]:
    result = asdict(member)
    del result["email_key"]
    return result


def get(work: Work, member_id: int) -> Member:
    """A current member. Raises Refused(404)."""
    member = work.db.member(member_id)
    if member is None or not member.active:
        raise Refused(404, "There is no such member.")
    return member


def listing(work: Work, include_removed: bool = False) -> list[dict[str, Any]]:
    return [view(member) for member in work.db.members(include_removed)]


def ensure_first_organiser(work: Work, address: str) -> None:
    """Make sure ORGANISER_EMAIL can log in as an organiser. Run at every start.

    This is how a locked-out club gets back in. `address` must be a valid address.
    """
    address = fields.clean_email(address)
    member = work.db.member_by_key(address.casefold())
    if member is None:
        recovering = bool(work.db.members(include_removed=True))
        member_id = work.db.insert_member(
            address, address.casefold(), FIRST_ORGANISER_NAME, "", True)
    elif member.active and member.organiser:
        return
    else:
        recovering, member_id = True, member.id
        work.db.set_member_active(member.id, True)
        work.db.set_member_organiser(member.id, True)
    if recovering:
        logging.warning("ORGANISER_EMAIL: made member %s an organiser", member_id)
        work.log(None, Action.MEMBER_RECOVER, member_id=member_id)


def add(work: Work, actor: Member, body: Body) -> int:
    """Add a member from {email, name[, phone, organiser]} and return their id.

    Someone removed earlier gets their old record back. Raises Refused: 400 a
    missing or wrong field; 409 the address belongs to a current member.
    """
    address = fields.email(body)
    name = fields.text(body, "name", limits.NAME_MAX)
    phone = fields.text(body, "phone", limits.PHONE_MAX, required=False)
    organiser = fields.flag(body, "organiser")
    existing = work.db.member_by_key(address.casefold())
    if existing and existing.active:
        raise Refused(409, "There is already a member with that email address.")
    if existing:
        member_id = existing.id
        work.db.set_member_email(member_id, address, address.casefold())
        work.db.set_member_name(member_id, name)
        work.db.set_member_phone(member_id, phone)
        work.db.set_member_organiser(member_id, organiser)
        work.db.set_member_active(member_id, True)
    else:
        member_id = work.db.insert_member(address, address.casefold(), name, phone, organiser)
    work.log(actor, Action.MEMBER_ADD, member_id=member_id,
             detail={"name": name, "organiser": organiser, "rejoined": bool(existing)})
    return member_id


@dataclass(frozen=True)
class Changes:
    """What a PATCH asks for; None means leave alone."""

    name: str | None
    phone: str | None
    email: str | None
    organiser: bool | None


def update(work: Work, actor: Member, member_id: int, body: Body) -> None:
    """Change a member's details.

    Members may change their own name and phone; organisers anyone's name, phone,
    email and organiser flag. A new address logs the member out, cancels their
    login links and redirects their unsent mail.

    Raises Refused: 404 no such member; 403 not yours to change; 400 nothing to
    change or a wrong value; 409 address taken, or it would leave no organiser.
    """
    member = get(work, member_id)
    changes = _parse_changes(work, actor, member, body)
    _apply_changes(work, actor, member, changes)


def _parse_changes(work: Work, actor: Member, member: Member, body: Body) -> Changes:
    allowed = {"name", "phone"}
    if actor.organiser:
        allowed |= {"email", "organiser"}
    elif actor.id != member.id:
        raise Refused(403, "Only an organiser can change someone else's details.")
    if not body or set(body) - allowed:
        raise Refused(400, "You can change: " + ", ".join(sorted(allowed)) + ".")

    address = fields.email(body) if "email" in body else None
    if address is not None:
        other = work.db.member_by_key(address.casefold())
        if other and other.id != member.id:
            raise Refused(409, "There is already a member with that email address.")
    organiser = fields.flag(body, "organiser") if "organiser" in body else None
    if member.organiser and organiser is False:
        _keep_an_organiser(work, member.id)
    return Changes(
        name=fields.text(body, "name", limits.NAME_MAX) if "name" in body else None,
        phone=(fields.text(body, "phone", limits.PHONE_MAX, required=False)
               if "phone" in body else None),
        email=address,
        organiser=organiser,
    )


def _apply_changes(work: Work, actor: Member, member: Member, changes: Changes) -> None:
    if changes.name is not None:
        work.db.set_member_name(member.id, changes.name)
    if changes.phone is not None:
        work.db.set_member_phone(member.id, changes.phone)
    if changes.organiser is not None:
        work.db.set_member_organiser(member.id, changes.organiser)
        if not changes.organiser:
            work.db.delete_contact_everywhere(member.id)
    if changes.email is not None and changes.email != member.email:
        work.db.set_member_email(member.id, changes.email, changes.email.casefold())
        if changes.email.casefold() != member.email_key:
            work.db.delete_unsent_logins(member.id)
            auth.end_all(work, member.id)
        work.db.redirect_mail(member.id, changes.email)
    work.log(actor, Action.MEMBER_UPDATE, member_id=member.id, detail={
        key: value for key, value in asdict(changes).items() if value is not None})


def remove(work: Work, actor: Member, member_id: int) -> None:
    """Switch a member off and pass their places on. They are not emailed.

    Raises Refused: 404 no such member; 409 they are the only organiser.
    """
    member = get(work, member_id)
    if member.organiser:
        _keep_an_organiser(work, member.id)
    work.db.set_member_active(member.id, False)
    work.db.delete_contact_everywhere(member.id)
    auth.end_all(work, member.id)
    work.log(actor, Action.MEMBER_REMOVE, member_id=member.id, detail={"name": member.name})
    bookings.release_all(work, actor, member)
    work.db.delete_unsent_mail_to(member.id)


def _keep_an_organiser(work: Work, leaving_id: int) -> None:
    if all(member.id == leaving_id for member in work.db.organisers()):
        raise Refused(409, "The club must have at least one organiser. Add another first.")
