"""Reminders before a trip (client answers Q12, Q13, Q38; plan items 11, 34, 36).

* **One reminder per person with a place**, ``reminder_days`` before the trip
  at ``reminder_hour`` club time (default two days before at 09:00), with
  drop-out instructions. People waiting get none.
* **Late places.** Someone who gains a place after that time (sign-up, moved
  up, accepted an offer) gets the reminder at once.
* **Once per start time.** ``trip["reminders_sent"]`` maps a member id (as
  text) to the start time their reminder was for. Dropping out and rejoining
  for the same start sends no second one; moving the start sends everyone
  going a fresh one for the new time (at once if its reminder time has
  passed), and any older reminder still unsent is withdrawn.
* **Never late or pointless.** Nothing goes once the trip has started or
  after it is cancelled: the job is dropped, and reminder mail still unsent at
  the start is not sent (see club/mail/mailer.py). If the settings put the
  reminder time at or after the start (e.g. ``reminder_days`` 0 and a trip
  starting before ``reminder_hour``), there is no reminder.
* **Exactly once, restarts included.** Each person's reminder is a saved job
  (``reminder:trip=T:member=M``, see club/jobs.py). Firing it, queuing the
  mail and recording it in ``reminders_sent`` are one transaction. Jobs due
  while the server was down fire when it starts. At start-up every open trip
  is also checked so everyone going has a reminder planned (this covers data
  from an import, which carries ``reminders_sent`` but not jobs).
"""

from datetime import datetime, timedelta, timezone

from .. import events, jobs, members, trips

JOB_KIND = "reminder"
# Mail about a trip that must not go out once the trip is cancelled.
WITHDRAWN_ON_CANCEL = ("reminder", "offer")


def reminder_time(start, zone, days, hour):
    """When the reminder for a trip starting at ``start`` (UTC) goes, in UTC.

    ``days`` calendar days before the start's date in club time, at ``hour``
    o'clock club time, so 9:00 means 9:00 whatever the daylight saving.
    """
    day = start.astimezone(zone).date() - timedelta(days=days)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone).astimezone(timezone.utc)


def job_key(trip_id, member_id):
    return f"reminder:trip={trip_id}:member={member_id}"


def already_reminded(trip, member_id):
    return trip.get("reminders_sent", {}).get(str(member_id)) == trip["starts_at"]


def setup(app):
    settings = app.settings

    def due_at(trip):
        return reminder_time(trips.starts_at(trip), settings.timezone, settings.reminder_days, settings.reminder_hour)

    def is_going(trip, member_id):
        return trips.find_booking(trip, member_id)[0] == "going"

    def plan(state, trip, member_id, now):
        """Make sure someone going gets exactly one reminder for the trip's current start."""
        key = job_key(trip["id"], member_id)
        jobs.cancel(state, key)
        if trip["cancelled"] or trips.has_started(trip, now) or not is_going(trip, member_id):
            return
        if already_reminded(trip, member_id):
            return
        at = due_at(trip)
        if at >= trips.starts_at(trip):
            return  # the settings put the reminder at or after the start
        if at <= now:
            send(state, trip, member_id, now)
        else:
            jobs.schedule(state, key, at, JOB_KIND, {"trip_id": trip["id"], "member_id": member_id})

    def send(state, trip, member_id, now):
        member = members.get_member(state, member_id)
        if member is None or not member["active"] or not member["email"]:
            return
        start = trips.starts_at(trip)
        app.mailer.queue(
            state, "reminder", to=member["email"], now=now,
            values={
                "name": member["name"],
                "title": trip["title"],
                "starts_at": start,
                "status": "going",
                "dropout_instructions": trips.DROPOUT_INSTRUCTIONS,
            },
            reply_to=trips.reply_to(state, trip, app.club_contact(state)),
            trip_id=trip["id"], expires_at=start,
        )
        trip.setdefault("reminders_sent", {})[str(member_id)] = trip["starts_at"]

    # -- the job ---------------------------------------------------------

    def fire(state, job, now):
        trip = trips.get_trip(state, job["data"]["trip_id"])
        if trip is not None:
            plan(state, trip, job["data"]["member_id"], now)

    app.runner.handle(JOB_KIND, fire)

    # -- reacting to bookings and trip changes ---------------------------

    def place_gained(state, trip, member_id, now):
        plan(state, trip, member_id, now)

    def place_lost(state, trip, member_id, now):
        jobs.cancel(state, job_key(trip["id"], member_id))

    def time_changed(state, trip, now):
        # Unsent reminders for the old time are withdrawn (any for the new
        # time, e.g. to someone just moved up, stay); everyone going gets a
        # fresh one. Offers stay open until the new start.
        start = trips.starts_at(trip)
        app.mailer.withdraw(
            state, trip["id"], ("reminder",), "the trip's start time changed", unless_expires_at=start
        )
        app.mailer.set_expiry(state, trip["id"], ("offer",), start)
        jobs.cancel_prefix(state, f"reminder:trip={trip['id']}:")
        for booking in trip["going"]:
            plan(state, trip, booking["member_id"], now)

    def cancelled(state, trip, now):
        jobs.cancel_prefix(state, f"reminder:trip={trip['id']}:")
        app.mailer.withdraw(state, trip["id"], WITHDRAWN_ON_CANCEL, "the trip was cancelled")

    app.events.on(events.PLACE_GAINED, place_gained)
    app.events.on(events.PLACE_LOST, place_lost)
    app.events.on(events.TRIP_TIME_CHANGED, time_changed)
    app.events.on(events.TRIP_CANCELLED, cancelled)

    # -- start-up check --------------------------------------------------

    def plan_missing(state, now):
        """Plan a reminder for anyone going on an open trip who has neither one sent nor one planned."""
        for trip in trips.all_trips(state):
            for booking in trip["going"]:
                if job_key(trip["id"], booking["member_id"]) not in state["jobs"]:
                    plan(state, trip, booking["member_id"], now)

    app.at_start(plan_missing)
