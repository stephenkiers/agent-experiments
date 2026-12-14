"""Reading the log of who did what, and when."""
from __future__ import annotations

from . import clock
from .context import Context


def entries(ctx: Context, limit: int, before: int, trip_id: int | None,
            member_id: int | None) -> dict[str, object]:
    """The latest `limit` entries older than id `before`, oldest first. Pass
    `next_before` back to get the page before. Names are as they are now."""
    found = ctx.store.log_entries(limit, before, trip_id, member_id)
    return {
        "entries": [{
            "id": e.id,
            "at": clock.iso(e.at),
            "at_local": clock.local_short(e.at, ctx.config.zone),
            "action": e.action.value,
            "actor_id": e.actor_id,
            "actor_name": e.actor_name if e.actor_id else "automatic",
            "member_id": e.member_id,
            "member_name": e.member_name,
            "trip_id": e.trip_id,
            "trip_title": e.trip_title,
            "detail": e.detail,
        } for e in found],
        "next_before": found[0].id if len(found) == limit else None,
    }
