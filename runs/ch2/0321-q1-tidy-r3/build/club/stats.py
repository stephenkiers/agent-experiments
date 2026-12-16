"""Counts for the committee."""

from . import bookings, members, trips


def summary(app, now):
    upcoming = trips.upcoming(app, now)
    return {
        "members": members.count_active(app),
        "upcoming_trips": len(upcoming),
        "places": sum(t["places"] for t in upcoming),
        "places_taken": sum(bookings.places_taken(app, t["id"]) for t in upcoming),
        "waiting": sum(len(bookings.waiting(app, t["id"])) for t in upcoming),
    }
