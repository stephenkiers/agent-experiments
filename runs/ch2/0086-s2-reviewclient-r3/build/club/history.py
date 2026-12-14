"""Who did what, and when. Organisers read it to settle "I never dropped out"."""

from __future__ import annotations

from typing import Optional

from . import clock, limits
from .context import Work
from .models import Action, HistoryEntry, Json, Member


def record(work: Work, actor: Optional[Member], action: Action, trip_id: Optional[int] = None,
           member_id: Optional[int] = None, details: str = "") -> None:
    """Add an entry in the caller's transaction. `actor` is None when the service acts
    by itself. Only the newest MAX_HISTORY entries are kept. Raises sqlite3.Error."""
    work.store.add_history(work.now, actor.id if actor else None, action.value, trip_id, member_id,
                           details, limits.MAX_HISTORY)


def page(work: Work, *, trip_id: Optional[int], member_id: Optional[int], before: Optional[int],
         limit: int) -> Json:
    """The newest `limit` matching entries older than id `before`, oldest first.
    `next_before` fetches the page before this one. Raises sqlite3.Error."""
    newest_first = work.store.history(trip_id, member_id, before, limit)
    return {
        "entries": [_view(work, entry) for entry in reversed(newest_first)],
        "next_before": newest_first[-1].id if len(newest_first) == limit else None,
    }


def _view(work: Work, entry: HistoryEntry) -> Json:
    return {
        "id": entry.id,
        "at": clock.iso(entry.at),
        "at_local": clock.local_short(entry.at, work.config.zone),
        "actor_id": entry.actor_id,
        "actor_name": entry.actor_name or "system",
        "action": entry.action,
        "trip_id": entry.trip_id,
        "trip_title": entry.trip_title,
        "member_id": entry.member_id,
        "member_name": entry.member_name,
        "details": entry.details,
    }
