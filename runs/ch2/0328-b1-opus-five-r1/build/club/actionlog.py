"""The organisers' action log: who did what, to whom, and when.

Append-only.  Entries are added with ``record()`` inside the transaction of
the action they describe, so an action and its log entry are saved together
or not at all.  Nothing ever edits or removes an entry.

Stored in ``state["log"]``, oldest first, as

    {"at": "2027-05-01T08:00:00Z", "action": "signup",
     "by_id": 4, "member_id": 7, "trip_id": 2}

with None for an id that does not apply (``by_id`` is None for things the
service does by itself, such as creating the first organiser).  Ids are
stored rather than addresses so that erasing a member also takes their
address out of the log; ``entries()`` turns ids into addresses when the log
is read, and an erased member reads as "Former member".

The agreed reply shape for ``GET /log`` is
``{"at", "by", "action", "member", "trip_id"}`` with ``by`` and ``member`` as
email addresses.
"""

from . import members
from .clock import format_utc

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

ACTIONS = frozenset({
    MEMBER_ADDED, MEMBER_CHANGED, MEMBER_SWITCHED_OFF, MEMBER_ERASED,
    TRIP_CREATED, TRIP_CHANGED, TRIP_CANCELLED,
    SIGNUP, DROPOUT, ACCEPT, GUEST_ADDED, GUEST_REMOVED,
})


def record(state, now, action, by=None, member=None, trip=None):
    """Append one entry.  ``by`` and ``member`` are member ids, ``trip`` a trip id."""
    if action not in ACTIONS:
        raise ValueError(f"unknown log action {action!r}")
    state["log"].append({
        "at": format_utc(now),
        "action": action,
        "by_id": by,
        "member_id": member,
        "trip_id": trip,
    })


def _address(state, member_id):
    if member_id is None:
        return None
    member = members.get(state, member_id)
    if member is None:
        return None
    return members.FORMER_MEMBER if member.get("erased") else member["email"]


def entries(state, member_id=None, trip_id=None):
    """The log in its reply shape, oldest first, optionally only about one member or trip.

    Filtering by member matches entries where they acted or were acted on.
    """
    chosen = state["log"]
    if member_id is not None:
        chosen = [e for e in chosen if member_id in (e["member_id"], e["by_id"])]
    if trip_id is not None:
        chosen = [e for e in chosen if e["trip_id"] == trip_id]
    return [{
        "at": entry["at"],
        "by": _address(state, entry["by_id"]),
        "action": entry["action"],
        "member": _address(state, entry["member_id"]),
        "trip_id": entry["trip_id"],
    } for entry in chosen]
