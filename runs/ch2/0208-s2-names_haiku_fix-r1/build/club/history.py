"""The history of who did what, read at GET /log.

Each entry stores the email addresses of the people involved as they were at
the time. Erasing a member clears their address from every entry (`scrub_member`).
"""

from .timeutil import fmt_utc


def audit(state, ctx, action, member=None, trip_id=None, by=None):
    """Record an action. `by` is the organiser or member who did it (None for the system).
    `member` is the person it was done to or about (None if not applicable).
    """
    state["log"].append(
        {
            "at": fmt_utc(ctx.now),
            "by_id": by["id"] if by else None,
            "by": by["email"] if by else None,
            "action": action,
            "member_id": member["id"] if member else None,
            "member": member["email"] if member else None,
            "trip_id": trip_id,
        }
    )


def scrub_member(state, member_id):
    """Remove a member's identity from the history. Trip and action details stay."""
    for entry in state["log"]:
        if entry["by_id"] == member_id:
            entry["by_id"] = None
            entry["by"] = None
        if entry["member_id"] == member_id:
            entry["member_id"] = None
            entry["member"] = None


def read_log(state):
    return [
        {
            "at": entry["at"],
            "by": entry["by"],
            "action": entry["action"],
            "member": entry["member"],
            "trip_id": entry["trip_id"],
        }
        for entry in state["log"]
    ]
