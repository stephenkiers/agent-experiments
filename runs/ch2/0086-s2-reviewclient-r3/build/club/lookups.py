"""Fetching a record by an id that came from outside."""

from __future__ import annotations

from typing import Optional

from . import limits
from .errors import not_found
from .models import Member, Trip
from .store import Store


def member(store: Store, member_id: int) -> Member:
    """The current member with this id. Raises Refused 404 (also for removed ones)."""
    found: Optional[Member] = store.member(member_id) if 0 < member_id < limits.MAX_ID else None
    if found is None or not found.active:
        raise not_found("No such member.")
    return found


def trip(store: Store, trip_id: int) -> Trip:
    """Raises Refused 404."""
    found: Optional[Trip] = store.trip(trip_id) if 0 < trip_id < limits.MAX_ID else None
    if found is None:
        raise not_found("No such trip.")
    return found
