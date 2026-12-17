"""Wires reminders (see reminders.py) to bookings and the job runner."""
from functools import partial

from .. import reminders


def register(app):
    app.jobs.register(reminders.JOB, partial(reminders.send, app))
    app.on_place_given.append(
        lambda db, trip_id, member_id, now: reminders.schedule(db, app.config, trip_id, member_id))
    with app.store.transaction() as db:
        reminders.schedule_all(db, app.config, app.clock.now())
