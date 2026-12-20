"""The committee's monthly numbers."""
from . import clock

# A trip that has not started and is not cancelled.
UPCOMING = "cancelled = 0 AND starts_at > ?"


def summary(ctx):
    now = clock.stamp(ctx.now)
    trips = ctx.one("SELECT COUNT(*), COALESCE(SUM(places), 0) FROM trips WHERE " + UPCOMING, now)
    booked = ctx.one(
        "SELECT COALESCE(SUM(CASE WHEN status = 'going'"
        " THEN 1 + (guest_name IS NOT NULL) END), 0),"
        " COUNT(CASE WHEN status = 'waiting' THEN 1 END)"
        " FROM bookings WHERE trip_id IN (SELECT id FROM trips WHERE " + UPCOMING + ")", now)
    return {"members": ctx.one("SELECT COUNT(*) FROM members WHERE active = 1")[0],
            "upcoming_trips": trips[0], "places": trips[1],
            "places_taken": booked[0], "waiting": booked[1]}
