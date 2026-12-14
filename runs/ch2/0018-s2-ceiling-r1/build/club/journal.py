"""The organisers' record of who did what, so disputes can be checked."""

from . import clock


def record(state, now, actor, action, member=None, trip=None):
    state["log"].append({
        "at": clock.stamp(now),
        "by": actor["email"],
        "action": action,
        "member": member["email"] if member else None,
        "trip_id": trip["id"] if trip else None,
    })
