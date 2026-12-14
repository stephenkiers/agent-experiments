"""The membership list."""

from __future__ import annotations

import dataclasses

from . import bookings, validate
from .app import Unit
from .errors import Refused
from .models import Action, Member

SELF_EDITABLE = {"name", "phone"}


def get(unit: Unit, member_id: int) -> Member:
    """A current member. Raises Refused (404) if there is none with this id."""
    member = unit.store.member(member_id)
    if not member or not member.active:
        raise Refused("There is no such member.", 404)
    return member


def ensure_first_organiser(unit: Unit, address: str) -> None:
    """Make sure the configured person exists, and that the club has an organiser.

    Raises Refused (400) for a bad address, and sqlite3.Error.
    """
    address = validate.email(address)
    key = validate.email_key(address)
    member = unit.store.member_by_email(key)
    if not member:
        unit.store.insert_member(address, key, "Organiser", "", organiser=True)
    elif not unit.store.has_active_organiser():
        unit.store.save_member(dataclasses.replace(member, active=True, organiser=True), key)


def add(unit: Unit, actor: Member, body: dict[str, object]) -> int:
    """Add a member, or restore a removed one with the same address. Returns the id.

    `actor` must be an organiser. Raises Refused: 400 for a bad field, 409 if a current
    member has the address. Also sqlite3.Error.
    """
    address = validate.email(body.get("email"))
    key = validate.email_key(address)
    name = validate.person_name(body.get("name"))
    phone = validate.phone(body.get("phone"))
    organiser = validate.flag(body.get("organiser"), "organiser")
    old = unit.store.member_by_email(key)
    if old and old.active:
        raise Refused("There is already a member with that email address.")
    if old:  # someone coming back keeps their record and history
        member_id = old.id
        unit.store.save_member(Member(old.id, address, name, phone, organiser, True), key)
    else:
        member_id = unit.store.insert_member(address, key, name, phone, organiser)
    unit.log(actor, Action.ADDED_MEMBER, member_id, details={"organiser": organiser})
    return member_id


def _check_not_last_organiser(unit: Unit, member: Member) -> None:
    if member.organiser and not unit.store.has_active_organiser(other_than=member.id):
        raise Refused("The club must have at least one organiser.")


def _apply_member_changes(unit: Unit, member: Member, body: dict[str, object]) -> Member:
    new = member
    if "name" in body:
        new = dataclasses.replace(new, name=validate.person_name(body["name"]))
    if "phone" in body:
        new = dataclasses.replace(new, phone=validate.phone(body["phone"]))
    if "email" in body:
        address = validate.email(body["email"])
        holder = unit.store.member_by_email(validate.email_key(address))
        if holder and holder.id != member.id:
            raise Refused("Another member has, or had, that email address.")
        new = dataclasses.replace(new, email=address)
    if "organiser" in body:
        organiser = validate.flag(body["organiser"], "organiser")
        if not organiser:
            _check_not_last_organiser(unit, member)
        new = dataclasses.replace(new, organiser=organiser)
    return new


def update(unit: Unit, actor: Member, member_id: int, body: dict[str, object]) -> None:
    """Organisers can change anyone; members only their own name and phone.

    Changing the address ends the member's sessions and links. Raises Refused: 404 for no
    such member, 403 if not allowed, 400 for a bad value, 409 for a taken address or the
    last organiser. Also sqlite3.Error.
    """
    member = get(unit, member_id)
    if not actor.organiser and (actor.id != member_id or set(body) - SELF_EDITABLE):
        raise Refused("Only an organiser can do that.", 403)
    new = _apply_member_changes(unit, member, body)
    key = validate.email_key(new.email)
    unit.store.save_member(new, key)
    if key != validate.email_key(member.email):
        unit.store.delete_all_logins(member_id)
    changed = [field for field in ("name", "phone", "email", "organiser")
               if getattr(new, field) != getattr(member, field)]
    if changed:
        unit.log(actor, Action.CHANGED_MEMBER, member_id, details={"fields": changed})


def remove(unit: Unit, actor: Member, member_id: int) -> None:
    """Switch a member off and free their future places. Their record is kept.

    `actor` must be an organiser. Raises Refused: 404 for no such member, 409 for the last
    organiser. Also sqlite3.Error.
    """
    member = get(unit, member_id)
    _check_not_last_organiser(unit, member)
    unit.store.save_member(dataclasses.replace(member, active=False),
                           validate.email_key(member.email))
    unit.store.delete_all_logins(member_id)
    unit.store.withdraw_pending_mail(member.email)
    unit.log(actor, Action.REMOVED_MEMBER, member_id)
    bookings.release_all(unit, actor, member_id)


def listing(unit: Unit, limit: int, offset: int) -> list[dict[str, object]]:
    """Everyone, removed members too, by name. Raises sqlite3.Error."""
    return [dataclasses.asdict(m) for m in unit.store.members_page(limit, offset)]
