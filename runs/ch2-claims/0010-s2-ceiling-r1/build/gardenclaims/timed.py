"""Work that happens at set times: the daily digest and the overdue reminder.

`run_due` is safe to call at any moment; what has been done is recorded in the
state, so nothing is sent twice, and anything missed while the server was off is
done when it starts.
"""
from datetime import timedelta

from . import notices
from .claims import in_order
from .clock import DIGEST_TIME, format_time, latest_uk_time, parse_time

OVERDUE_AFTER = timedelta(days=10)


def digest_mark(now):
    """Identifies the latest 18:00 that has been reached."""
    return format_time(latest_uk_time(now, DIGEST_TIME))


def _is_overdue(claim, now):
    return (claim["status"] == "approved" and not claim["overdue_sent"]
            and now >= parse_time(claim["approved_at"]) + OVERDUE_AFTER)


def run_due(store, now):
    with store.lock:
        mark = digest_mark(now)
        state = store.state
        if mark <= state["digest_done"] and not any(
                _is_overdue(c, now) for c in state["claims"].values()):
            return
        with store.transaction() as state:
            if mark > state["digest_done"]:
                waiting = [c for c in in_order(state) if c["status"] == "submitted"]
                if waiting:
                    notices.digest(state, waiting)
                state["digest_done"] = mark
            for claim in in_order(state):
                if _is_overdue(claim, now):
                    notices.overdue(state, claim)
                    claim["overdue_sent"] = True
