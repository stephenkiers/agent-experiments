"""A few numbers for the committee."""

from . import bookings


def summary(app, now):
    """Members now, and totals over trips that have not started and are not cancelled."""
    members = app.store.one("SELECT COUNT(*) AS n FROM members WHERE active")["n"]
    trips = app.store.all(
        "SELECT id, places FROM trips WHERE starts_at > ? AND NOT cancelled", now
    )
    return {
        "members": members,
        "upcoming_trips": len(trips),
        "places": sum(t["places"] for t in trips),
        "places_taken": sum(bookings.places_taken(app, t["id"]) for t in trips),
        "waiting": sum(len(bookings.waiting(app, t["id"])) for t in trips),
    }
