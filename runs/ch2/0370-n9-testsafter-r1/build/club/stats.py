"""A few numbers for the committee."""
from . import times

# Trips that have not started and are not cancelled.
UPCOMING = "cancelled = 0 AND starts_at > ?"


def summary(ctx):
    now = times.store(ctx.now)
    members = ctx.one("SELECT COUNT(*) FROM members WHERE active = 1")[0]
    trips = ctx.one(
        f"SELECT COUNT(*), COALESCE(SUM(places), 0) FROM trips WHERE {UPCOMING}", now)
    # A booking with a guest takes two places, but is one booking when waiting.
    bookings = ctx.one(
        f"""SELECT COALESCE(SUM(CASE WHEN state = 'going'
                                     THEN 1 + (guest_name IS NOT NULL) END), 0),
                   COUNT(CASE WHEN state = 'waiting' THEN 1 END)
            FROM bookings WHERE trip_id IN (SELECT id FROM trips WHERE {UPCOMING})""", now)
    return {"members": members, "upcoming_trips": trips[0], "places": trips[1],
            "places_taken": bookings[0], "waiting": bookings[1]}
