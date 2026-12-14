"""Adding, changing and removing members.

All functions run inside the caller's transaction and can raise sqlite3.Error.
"""
from __future__ import annotations

from . import auth, bookings, clock
from .context import Context
from .errors import Conflict, NotAllowed
from .inputs import MemberChanges, NewMember, email_key
from .models import Action, Member, Page
from .store import Value

RECOVERY_NAME = "Organiser"
_RECOVERY_KEY = "organiser_email"


def ensure_recovery_organiser(ctx: Context, address: str) -> None:
    """At start-up, make sure the club cannot be locked out. `address` is
    ORGANISER_EMAIL, already checked.

    It is made a current organiser if it is new since the last start, or if no
    organiser has ever logged in at their present address (as after a typing
    mistake). Otherwise it is left alone, so someone removed stays removed.
    """
    key = email_key(address)
    unchanged = ctx.store.meta(_RECOVERY_KEY) == key
    ctx.store.set_meta(_RECOVERY_KEY, key)
    if unchanged and any(m.verified for m in ctx.store.organisers()):
        return
    member = ctx.store.member_by_key(key)
    if member and member.active and member.organiser:
        return
    new_club = ctx.store.member_count() == 0
    if member:
        ctx.store.update_member(member.id, {"active": True, "organiser": True})
        member_id = member.id
    else:
        member_id = ctx.store.add_member(address, key, RECOVERY_NAME, "", True)
    if not new_club:
        ctx.record(None, Action.RECOVERED_ORGANISER, member_id=member_id)


def listing(ctx: Context, page: Page) -> dict[str, object]:
    """One page of members by name, removed ones included. The caller must
    have checked that an organiser is asking."""
    return {
        "members": [{
            "id": m.id, "email": m.email, "name": m.name, "phone": m.phone,
            "organiser": m.organiser, "hidden": m.hidden, "active": m.active,
        } for m in ctx.store.members(page)],
        "total": ctx.store.member_count(), "limit": page.limit, "offset": page.offset,
    }


def add(ctx: Context, actor: Member, request: NewMember) -> int:
    """Add a member and return their id. `actor` must be an organiser.

    Adding the address of a removed member switches their old record on again,
    keeping their choice about appearing on trip lists.

    Raises Conflict if a current member has the address.
    """
    key = email_key(request.email)
    old = ctx.store.member_by_key(key)
    if old and old.active:
        raise Conflict("There is already a member with that email address.")
    if old:
        member_id = old.id
        ctx.store.update_member(member_id, {
            "email": request.email, "name": request.name, "phone": request.phone,
            "organiser": request.organiser, "active": True})
    else:
        member_id = ctx.store.add_member(
            request.email, key, request.name, request.phone, request.organiser)
    ctx.record(actor, Action.READDED_MEMBER if old else Action.ADDED_MEMBER,
               member_id=member_id, organiser=request.organiser)
    return member_id


def _keep_an_organiser(ctx: Context, member: Member) -> None:
    if member.organiser and all(m.id == member.id for m in ctx.store.organisers()):
        raise Conflict("The club must have at least one organiser.")


def _check_may_change(actor: Member, member: Member, request: MemberChanges) -> None:
    if actor.organiser:
        return
    if actor.id != member.id:
        raise NotAllowed("Only an organiser can change another member.")
    if request.email is not None or request.organiser is not None:
        raise NotAllowed("Please ask an organiser to change that.")


def _new_values(ctx: Context, member: Member, request: MemberChanges) -> dict[str, Value]:
    """The columns that would actually change, once checked."""
    if request.organiser is False:
        _keep_an_organiser(ctx, member)
    proposed: list[tuple[str, Value, Value]] = [
        ("name", member.name, request.name),
        ("phone", member.phone, request.phone),
        ("hidden", member.hidden, request.hidden),
        ("organiser", member.organiser, request.organiser),
        ("email", member.email, request.email),
    ]
    values: dict[str, Value] = {
        name: new for name, old, new in proposed if new is not None and new != old}
    if request.email is not None and "email" in values:
        key = email_key(request.email)
        holder = ctx.store.member_by_key(key)
        if holder and holder.id != member.id:
            raise Conflict("A current or former member already has that email address.")
        if key != member.email_key:
            values["email_key"] = key
    return values


def _after_new_address(ctx: Context, member_id: int) -> None:
    """Cut off links sent to the old address, and try undelivered mail again."""
    auth.forget(ctx, member_id)
    ctx.store.update_member(member_id, {"verified": False})
    for mail in ctx.store.unsent_member_mail(member_id):
        if mail.expires_at is None or mail.expires_at > ctx.now:
            ctx.store.revive_mail(mail.id, ctx.now)


def update(ctx: Context, actor: Member, member: Member, request: MemberChanges) -> None:
    """Change a member. Organisers may change anyone; members their own name,
    phone and whether others see them on a trip.

    Raises NotAllowed, or Conflict (address taken, or last organiser demoted).
    """
    _check_may_change(actor, member, request)
    values = _new_values(ctx, member, request)
    if not values:
        return
    ctx.store.update_member(member.id, values)
    if "email_key" in values:
        _after_new_address(ctx, member.id)
    if values.get("organiser") is False:
        ctx.store.drop_contact(member.id)
    ctx.record(actor, Action.CHANGED_MEMBER, member_id=member.id,
               fields=[name for name in values if name != "email_key"])


def removal_effects(ctx: Context, member: Member) -> list[dict[str, object]]:
    """The places and queue positions that removing a member would give up."""
    return [{
        "trip_id": trip.id, "title": trip.title, "starts_at": clock.iso(trip.starts_at),
        "status": booking.status.value, "position": bookings.position(ctx, booking),
        "guests": list(booking.guests),
    } for trip, booking in ctx.store.future_bookings(member.id, ctx.now)]


def remove(ctx: Context, actor: Member, member: Member) -> list[dict[str, object]]:
    """Switch a member off and return what they gave up. `actor` must be an
    organiser. History is kept and future places are passed on; an organiser
    can restore them (see bookings.restore_booking).

    Raises Conflict if they are the last organiser.
    """
    _keep_an_organiser(ctx, member)
    effects = removal_effects(ctx, member)
    ctx.store.update_member(member.id, {"active": False})
    auth.forget(ctx, member.id)
    ctx.store.drop_contact(member.id)
    ctx.record(actor, Action.REMOVED_MEMBER, member_id=member.id)
    for trip, booking in ctx.store.future_bookings(member.id, ctx.now):
        free_before = bookings.free_places(ctx, trip)
        bookings.remove_booking(ctx, actor, trip, booking, member_removed=True)
        bookings.settle(ctx, trip, free_before)
    ctx.store.delete_member_mail(member.id)  # they are not emailed about it
    return effects
