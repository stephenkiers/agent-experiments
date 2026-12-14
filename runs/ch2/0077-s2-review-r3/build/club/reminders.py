"""What goes out before a trip: by default at 09:00, two days ahead.

People with a place get a reminder, people waiting are told they have no place,
and organisers get the list of who is coming.
"""
from . import clock, mail, trips


def due_at(ctx, trip):
    s = ctx.settings
    return clock.days_before_at(trip["starts_at"], s.reminder_days, s.reminder_hour, s.zone)


def covered_if_due(ctx, trip, member_id):
    """Skip the reminder for someone who has just been emailed about their place
    when the reminder was already due."""
    if ctx.now >= due_at(ctx, trip):
        _mark(ctx, trip, member_id)


def _mark(ctx, trip, member_id):
    ctx.db.execute(
        "UPDATE signups SET reminded_for = ? WHERE trip_id = ? AND member_id = ?",
        (trip["starts_at"], trip["id"], member_id),
    )


def due_trips(ctx):
    """Trips not yet started whose reminder time has come."""
    horizon = ctx.now + (ctx.settings.reminder_days + 2) * 24 * 3600
    rows = ctx.db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ? AND starts_at <= ?",
        (ctx.now, horizon),
    ).fetchall()
    return [trip for trip in rows if ctx.now >= due_at(ctx, trip)]


def _roster(ctx, trip, going, waiting):
    def numbered(people):
        lines = [f"{n}. {trips.contact_line(p)}" for n, p in enumerate(people, start=1)]
        return "\n".join(lines) or "Nobody"

    for organiser in ctx.organisers():
        mail.about_trip(ctx, organiser, "roster", trip,
                        f"Going ({len(going)} of {trip['places']}):\n{numbered(going)}",
                        f"Waiting:\n{numbered(waiting)}")


def send_for(ctx, trip):
    """Send whatever is still owed for one due trip."""
    done = {
        row[0]
        for row in ctx.db.execute(
            "SELECT member_id FROM signups WHERE trip_id = ? AND reminded_for = ?",
            (trip["id"], trip["starts_at"]),
        )
    }
    going, waiting = trips.signed_up(ctx, trip["id"])
    for template, people in (("reminder", going), ("no_place", waiting)):
        for person in people:
            if person["id"] not in done:
                mail.about_trip(ctx, person, template, trip)
                _mark(ctx, trip, person["id"])
    # An empty list is not worth sending; wait until somebody is on it.
    if trip["roster_for"] != trip["starts_at"] and (going or waiting):
        _roster(ctx, trip, going, waiting)
        ctx.db.execute("UPDATE trips SET roster_for = starts_at WHERE id = ?", (trip["id"],))


def treat_due_as_sent(ctx):
    """After a restore: what was due has very likely gone out already."""
    for trip in due_trips(ctx):
        ctx.db.execute("UPDATE trips SET roster_for = starts_at WHERE id = ?", (trip["id"],))
        ctx.db.execute(
            "UPDATE signups SET reminded_for = ? WHERE trip_id = ?",
            (trip["starts_at"], trip["id"]),
        )
