"""Who is in the club."""
import logging
from dataclasses import replace

from .auth import ORGANISER_HAS_LOGGED_IN
from .bookings import release_places_of_member
from .errors import Conflict, NotFound
from .models import LogAction, MailKind, Member
from .parsing import MemberChanges, NewMember
from .unit import Unit

log = logging.getLogger(__name__)


def set_up_first_organiser(unit: Unit) -> None:
    """Create the organiser named by ORGANISER_EMAIL on an empty database.

    Until some organiser has logged in, a corrected ORGANISER_EMAIL replaces the address,
    since a mistyped one would leave nobody able to fix it. Afterwards the variable is
    not applied again, so removing that person is not undone by a restart.
    """
    if not unit.repo.has_members():
        unit.repo.add_member(unit.organiser_email, "Organiser", "", organiser=True)
        return
    if unit.repo.flag(ORGANISER_HAS_LOGGED_IN) or unit.repo.member_by_email(unit.organiser_email):
        return
    first = unit.repo.first_organiser()
    if first:
        unit.repo.save_member(replace(first, email=unit.organiser_email))
        unit.repo.delete_tokens_of(first.id)
        log.warning("nobody has logged in yet: first organiser's address updated from "
                    "ORGANISER_EMAIL")


def require_active_member(unit: Unit, member_id: int) -> Member:
    """Raises NotFound."""
    member = unit.repo.active_member(member_id)
    if member is None:
        raise NotFound("There is no such member.")
    return member


def add_member(unit: Unit, new: NewMember) -> int:
    """Return the member's id. A removed member keeps their record. Raises Conflict."""
    old = unit.repo.member_by_email(new.email)
    if old and old.active:
        raise Conflict("A member with that email address already exists.")
    if old:
        member_id = old.id
        unit.repo.save_member(Member(old.id, new.email, new.name, new.phone, new.organiser,
                                     active=True))
    else:
        member_id = unit.repo.add_member(new.email, new.name, new.phone, new.organiser)
    unit.record(LogAction.MEMBER_ADDED, member_id=member_id, detail={
        "name": new.name, "organiser": new.organiser, "rejoined": old is not None})
    return member_id


def _require_another_organiser(unit: Unit, member: Member) -> None:
    if member.organiser and not unit.repo.has_other_organiser(member.id):
        raise Conflict("The club must have at least one organiser.")


def change_member(unit: Unit, member_id: int, changes: MemberChanges) -> None:
    """Raises NotFound, or Conflict for a taken address or demoting the last organiser."""
    member = require_active_member(unit, member_id)
    updated = replace(
        member,
        email=member.email if changes.email is None else changes.email,
        name=member.name if changes.name is None else changes.name,
        phone=member.phone if changes.phone is None else changes.phone,
        organiser=member.organiser if changes.organiser is None else changes.organiser)
    if updated == member:
        return
    holder = unit.repo.member_by_email(updated.email)
    if holder and holder.id != member_id:
        raise Conflict("That email address belongs to another member record.")
    if member.organiser and not updated.organiser:
        _require_another_organiser(unit, member)
        unit.repo.remove_as_contact(member_id)
    unit.repo.save_member(updated)
    if updated.email != member.email:
        _move_mail_to_new_address(unit, member_id)
    changed = [name for name in ("email", "name", "phone", "organiser")
               if getattr(member, name) != getattr(updated, name)]
    unit.record(LogAction.MEMBER_CHANGED, member_id=member_id, detail={"changed": changed})


def _move_mail_to_new_address(unit: Unit, member_id: int) -> None:
    # Links for the old address must stop working. Other unsent mail is retried at once,
    # and goes to the new address because recipients are looked up when sending.
    unit.repo.delete_tokens_of(member_id)
    unit.repo.drop_mail_to(member_id, MailKind.LOGIN)
    unit.repo.hurry_mail_to(member_id, unit.now)


def remove_member(unit: Unit, member_id: int) -> None:
    """Switch a member off; their record stays for the club's history.

    Raises NotFound, or Conflict for the last organiser.
    """
    member = require_active_member(unit, member_id)
    _require_another_organiser(unit, member)
    unit.repo.save_member(replace(member, active=False))
    unit.repo.delete_sessions_of(member_id)
    unit.repo.delete_tokens_of(member_id)
    unit.repo.remove_as_contact(member_id)
    unit.repo.drop_mail_to(member_id)
    unit.record(LogAction.MEMBER_REMOVED, member_id=member_id, detail={"name": member.name})
    release_places_of_member(unit, member)
