"""Members. They are switched off rather than deleted, to keep the trip history.

Every function runs in the caller's transaction and may raise sqlite3.Error, plus
the Refused statuses given. Callers check that `actor` may make the call, except
where a function says it does so itself.
"""

from __future__ import annotations

from dataclasses import replace
from typing import List

from . import bookings, history, limits, lookups, mail, validate
from .context import Work
from .errors import conflict, forbidden
from .models import Action, Member
from .requests import MemberChanges, NewMember
from .store import Store

_OWN_FIELDS = frozenset({"name", "phone"})


def ensure_organiser(store: Store, address: str) -> None:
    """If no organiser is left (as on first start), make `address` one."""
    if store.has_organiser():
        return
    key = validate.email_key(address)
    old = store.member_by_key(key)
    if old:
        store.save_member(replace(old, organiser=True, active=True), key)
    else:
        store.insert_member(address, key, "Organiser", "", True)


def add(work: Work, actor: Member, new: NewMember) -> int:
    """Add a member, or bring back a removed one with the same address. Returns the id.

    Raises Refused 409 (address in use, or the register is full).
    """
    key = validate.email_key(new.email)
    old = work.store.member_by_key(key)
    if old and old.active:
        raise conflict("There is already a member with that email address.")
    if old:  # someone coming back keeps their record and history
        member_id = old.id
        work.store.save_member(
            Member(old.id, new.email, new.name, new.phone, new.organiser, True), key)
    else:
        if work.store.member_count() >= limits.MAX_MEMBERS:
            raise conflict("The member register is full.")
        member_id = work.store.insert_member(new.email, key, new.name, new.phone, new.organiser)
    history.record(work, actor, Action.ADDED_MEMBER, member_id=member_id,
                   details="as organiser" if new.organiser else "")
    return member_id


def update(work: Work, actor: Member, member_id: int, changes: MemberChanges) -> None:
    """Organisers can change anything; members their own name and phone (checked here).

    Raises Refused 403, 404, or 409 (address in use, or the last organiser).
    """
    if not actor.organiser and (member_id != actor.id or changes.fields - _OWN_FIELDS):
        raise forbidden("You can only change your own name and phone number.")
    old = lookups.member(work.store, member_id)
    new = replace(
        old,
        name=old.name if changes.name is None else changes.name,
        phone=old.phone if changes.phone is None else changes.phone,
        organiser=old.organiser if changes.organiser is None else changes.organiser,
        email=old.email if changes.email is None else changes.email,
    )
    key = validate.email_key(new.email)
    holder = work.store.member_by_key(key)
    if holder and holder.id != member_id:
        raise conflict("That email address is already in use.")
    if old.organiser and not new.organiser:
        _keep_one_organiser(work, member_id)
        work.store.stop_being_contact(member_id)
    work.store.save_member(new, key)
    if key != validate.email_key(old.email):
        work.store.delete_logins(member_id)
    changed = _fields_sent(changes)
    if changed:
        history.record(work, actor, Action.CHANGED_MEMBER, member_id=member_id, details=", ".join(changed))


def _fields_sent(changes: MemberChanges) -> List[str]:
    return [field for field in ("name", "phone", "organiser", "email") if field in changes.fields]


def remove(work: Work, actor: Member, member_id: int) -> None:
    """Switch a member off and pass on their places on future trips.

    Raises Refused 404, or 409 (the last organiser).
    """
    member = lookups.member(work.store, member_id)
    if member.organiser:
        _keep_one_organiser(work, member_id)
    work.store.save_member(replace(member, active=False), validate.email_key(member.email))
    work.store.delete_logins(member_id)
    mail.withdraw(work.store, member_id=member_id)
    work.store.stop_being_contact(member_id)
    history.record(work, actor, Action.REMOVED_MEMBER, member_id=member_id)

    for trip in work.store.open_trips(work.now):
        if work.store.booking(trip.id, member_id) is None:
            continue
        free_before = bookings.free_places(work.store, trip)
        work.store.delete_booking(trip.id, member_id)
        history.record(work, actor, Action.TAKEN_OFF, trip.id, member_id, "member removed")
        bookings.rebalance(work, trip, free_before)


def _keep_one_organiser(work: Work, member_id: int) -> None:
    if not work.store.has_organiser(besides=member_id):
        raise conflict("The club must have at least one organiser.")
