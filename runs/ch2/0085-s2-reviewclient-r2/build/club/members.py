"""Who is in the club.

Unless noted, call inside a transaction (`conn`); besides the Refused errors
listed, each function can raise ClockError, OSError and sqlite3.Error.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict
from typing import Dict, List

from . import bookings, fields
from .context import Club, get_member
from .errors import Refused, StartupError
from .models import Json, LogAction, Member, MemberDetails, Page
from .store import auth as auth_store
from .store import members as store
from .store import trips as trip_store
from .store.database import Database


def public(member: Member) -> Json:
    """A member as organisers, and the member themself, see them."""
    return asdict(member)


def list_page(conn: sqlite3.Connection, which: Page) -> List[Json]:
    """One page of members by name, removed ones included."""
    return [public(m) for m in store.page(conn, which)]


def ensure_first_organiser(db: Database, address: str) -> None:
    """On the very first start, create the organiser named in ORGANISER_EMAIL.

    `address` is already checked, or empty. Opens its own transaction. Raises
    StartupError if there are no members and no address, and sqlite3.Error.
    """
    with db.transaction() as conn:
        if store.any_exist(conn):
            return
        if not address:
            raise StartupError("Set ORGANISER_EMAIL to the first organiser's address")
        store.insert(conn, MemberDetails(address, address.split("@")[0], "", True, False))


def add(club: Club, conn: sqlite3.Connection, actor: Member, body: Json) -> int:
    """Add a member, returning the id. Re-adding a removed address revives the old record.

    Raises Refused: 400 bad fields; 409 the address is already a member's.
    """
    details = fields.member_details(body)
    old = store.by_email(conn, details.email)
    if old and old.active:
        raise Refused(409, "There is already a member with that email address.")
    if old:
        member_id = old.id
        store.update(conn, member_id, dict(asdict(details), active=True))
    else:
        member_id = store.insert(conn, details)
    club.record(conn, actor, LogAction.MEMBER_ADDED, member_id=member_id,
                details={"organiser": details.organiser})
    return member_id


def update(club: Club, conn: sqlite3.Connection, actor: Member, member_id: int,
           body: Json) -> None:
    """Members may change their own name and phone; organisers anything about anyone.

    Raises Refused: 403 not allowed; 404 no such member; 400 bad fields; 409 the
    address is taken or the club would be left with no organiser.
    """
    own = member_id == actor.id
    if not actor.organiser and (not own or set(body) - {"name", "phone"}):
        raise Refused(403, "You can only change your own name and phone number.")
    member = get_member(conn, member_id)
    changes = _collect_changes(conn, member, body)
    if member.organiser and changes.get("organiser") is False:
        _keep_one_organiser(conn, member_id)
    if not changes:
        return
    store.update(conn, member_id, changes)
    if "email" in changes:
        store.update(conn, member_id, {"email_key": str(changes["email"]).lower()})
        auth_store.end_login_links(conn, member_id)
    if not own:
        club.record(conn, actor, LogAction.MEMBER_CHANGED, member_id=member_id,
                    details={"changed": sorted(changes)})


def remove(club: Club, conn: sqlite3.Connection, actor: Member, member_id: int) -> None:
    """Switch a member off. Their record stays for the club's trip history.

    Raises Refused: 404 no such member; 409 they are the only organiser.
    """
    member = get_member(conn, member_id)
    if member.organiser:
        _keep_one_organiser(conn, member_id)
    store.update(conn, member_id, {"active": False})
    auth_store.end_everything(conn, member_id)
    trip_store.remove_contact_everywhere(conn, member_id)
    club.record(conn, actor, LogAction.MEMBER_REMOVED, member_id=member_id)
    bookings.release_member(club, conn, actor, member_id)


def _collect_changes(conn: sqlite3.Connection, member: Member, body: Json) -> Dict[str, object]:
    changes: Dict[str, object] = {}
    if "name" in body:
        changes["name"] = fields.name(body)
    if "phone" in body:
        changes["phone"] = fields.phone(body)
    for key in ("organiser", "unlisted"):
        if key in body:
            changes[key] = fields.flag(body, key)
    if "email" in body:
        address = fields.email(body)
        holder = store.by_email(conn, address)
        if holder and holder.id != member.id:
            raise Refused(409, "Another member (possibly a removed one) has that email address.")
        changes["email"] = address
    before = asdict(member)
    return {k: v for k, v in changes.items() if v != before[k]}


def _keep_one_organiser(conn: sqlite3.Connection, leaving_id: int) -> None:
    if not store.other_organiser_exists(conn, leaving_id):
        raise Refused(409, "The club must always have at least one organiser.")
