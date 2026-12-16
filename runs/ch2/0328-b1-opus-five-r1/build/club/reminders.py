"""Reminders before a trip.

Everyone with a place gets one reminder (``reminder`` mail, with how to drop
out), ``reminder_days`` days before the trip's start date at ``reminder_hour``
club time.  Only people going are reminded, never those waiting.

**Exactly once.**  Each trip records whom it has reminded, and for which start
time, in ``trip["reminded"]`` (``{"<member id>": "<starts_at>"}``).  A
reminder is queued and recorded in the same transaction, so it is sent once
whatever restarts happen.  So:

* someone who drops out and rejoins for the same start time is not reminded
  again;
* when the start time changes, those going get a fresh reminder for the new
  time (any undelivered reminder for the old time is withdrawn).

**When.**  Each open trip has one timed job (``reminder:<trip id>``) at its
reminder time, which reminds everyone going who has not yet been reminded for
the current start time.  Someone who gets a place after that time is reminded
at once.  Jobs are stored, so a reminder that fell due while the server was
down goes out on restart; at every start the jobs are worked out afresh from
the trips, so a changed ``reminder_days`` or ``reminder_hour`` applies too.

**Never late.**  Nothing is sent once a trip has started or for a cancelled
trip: the mail expires at the start (an undelivered or failing reminder is
then given up, see mail.py), and cancelling withdraws undelivered reminders
and offers.  If the reminder time works out at or after the start (say
``reminder_days`` is 0 and the trip starts before ``reminder_hour``), that
trip gets no reminder.
"""

from datetime import datetime, timedelta, timezone

from . import members, trips

JOB_KIND = "reminder"


def job_key(trip):
    return f"reminder:{trip['id']}"


def reminder_at(trip, config):
    """When the trip's reminder is due (aware UTC), or None if that is not before the start."""
    start = trips.starts_at(trip)
    zone = config.zone
    day = start.astimezone(zone).date() - timedelta(days=config.reminder_days)
    due = datetime(day.year, day.month, day.day, config.reminder_hour,
                   tzinfo=zone).astimezone(timezone.utc)
    return due if due < start else None


def plan(app, state, trip, now):
    """Bring the trip's reminders up to date: send what is due, schedule the rest."""
    key = job_key(trip)
    due = reminder_at(trip, app.config) if trips.is_open(trip, now) else None
    if due is None:
        app.runner.cancel(state, key)
    elif due <= now:
        app.runner.cancel(state, key)
        _remind_everyone_going(app, state, trip)
    else:
        app.runner.schedule(state, JOB_KIND, due, {"trip_id": trip["id"]}, key=key)


def _remind_everyone_going(app, state, trip):
    reminded = trip.setdefault("reminded", {})
    reply_to = trips.reply_to(state, trip)
    for booking in trip["going"]:
        member_key = str(booking["member_id"])
        if reminded.get(member_key) == trip["starts_at"]:
            continue
        member = members.get(state, booking["member_id"])
        if member is None or not member["active"] or not member["email"]:
            continue
        values = trips.mail_values(app, trip, member,
                                   status=trips.status_sentence(trips.GOING, None),
                                   guest_name=booking.get("guest_name"),
                                   dropout_instructions=trips.DROPOUT_INSTRUCTIONS)
        app.mailer.queue(state, "reminder", member["email"], values, reply_to=reply_to,
                         expires_at=trips.starts_at(trip), trip_id=trip["id"])
        reminded[member_key] = trip["starts_at"]


def _withdraw(app, state, trip, kinds, reason, keep_current_time=False):
    def should_stop(entry):
        if entry.get("trip_id") != trip["id"] or entry["message"]["kind"] not in kinds:
            return False
        return not (keep_current_time and entry["expires_at"] == trip["starts_at"])
    app.mailer.withdraw(state, should_stop, reason)


def setup(app):
    def run_job(state, payload, now):
        trip = trips.get(state, payload["trip_id"])
        if trip is not None:
            plan(app, state, trip, now)

    def time_changed(state, trip, now):
        # Reminders still undelivered for the old time would give the wrong time.
        _withdraw(app, state, trip, {"reminder"}, "the trip's start time changed",
                  keep_current_time=True)
        plan(app, state, trip, now)

    def cancelled(state, trip, now):
        _withdraw(app, state, trip, {"reminder", "offer"}, "the trip was cancelled")
        plan(app, state, trip, now)

    app.runner.on(JOB_KIND, run_job)
    app.booking_hooks.placed.append(lambda state, trip, member_id, now: plan(app, state, trip, now))
    app.trip_hooks.time_changed.append(time_changed)
    app.trip_hooks.cancelled.append(cancelled)
    app.startup.append(_plan_all)


def _plan_all(app):
    """At start-up: schedule every open trip's reminder and send any that fell due."""
    with app.store.transaction() as state:
        now = app.clock.now()
        for trip in state["trips"].values():
            plan(app, state, trip, now)
