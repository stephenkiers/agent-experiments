"""The organiser log: an append-only record of who did what, and when.

Client answer Q30 and plan item 7: every member change, trip change, sign-up,
drop-out, guest change and acceptance is recorded, including those members
make themselves. Only organisers can read it (``GET /log``) and nothing edits
or deletes entries.

Feature code records an action inside the transaction that makes the change,
so the entry is saved with it or not at all::

    actionlog.record(state, now, "dropout", by=caller, member=walker, trip_id=4)

Entries are stored with member ids, and shown in the agreed shape::

    {"at": "2027-05-01T08:00:00Z", "by": "boss@example.org",
     "action": "dropout", "member": "walker@example.org", "trip_id": 4}

``by`` and ``member`` are shown as the person's current email address, so the
log still identifies someone who has since changed address. A member whose
details were erased shows as "Former member". ``by`` is null for something the
service did itself (creating the first organiser at first start); ``member``
and ``trip_id`` are null where they do not apply.
"""

from . import clock, members
from .store import register_section

# Agreed ``action`` values (names item 31).
MEMBER_ADDED = "member_added"
MEMBER_CHANGED = "member_changed"
MEMBER_SWITCHED_OFF = "member_switched_off"
MEMBER_ERASED = "member_erased"
TRIP_CREATED = "trip_created"
TRIP_CHANGED = "trip_changed"
TRIP_CANCELLED = "trip_cancelled"
SIGNUP = "signup"
DROPOUT = "dropout"
ACCEPT = "accept"
GUEST_ADDED = "guest_added"
GUEST_REMOVED = "guest_removed"

ACTIONS = (
    MEMBER_ADDED, MEMBER_CHANGED, MEMBER_SWITCHED_OFF, MEMBER_ERASED,
    TRIP_CREATED, TRIP_CHANGED, TRIP_CANCELLED,
    SIGNUP, DROPOUT, ACCEPT, GUEST_ADDED, GUEST_REMOVED,
)

# Stored entries, oldest first: {"at", "by_id", "action", "member_id", "trip_id"}.
register_section("log", [])


def _id_of(member):
    if member is None:
        return None
    return int(member["id"]) if isinstance(member, dict) else int(member)


def record(state, now, action, by=None, member=None, trip_id=None):
    """Append one entry. ``by`` and ``member`` are member records or ids."""
    if action not in ACTIONS:
        raise ValueError(f"unknown log action {action!r}")
    state["log"].append({
        "at": clock.to_iso(now),
        "by_id": _id_of(by),
        "action": action,
        "member_id": _id_of(member),
        "trip_id": trip_id,
    })


def _who(state, member_id):
    if member_id is None:
        return None
    member = members.get_member(state, member_id)
    if member is None:
        return None
    return members.log_name(member)


def show(state, entry):
    """One stored entry in the agreed public shape."""
    return {
        "at": entry["at"],
        "by": _who(state, entry["by_id"]),
        "action": entry["action"],
        "member": _who(state, entry["member_id"]),
        "trip_id": entry["trip_id"],
    }


def entries(state):
    """Every entry in the agreed shape, oldest first."""
    return [show(state, e) for e in state["log"]]
