"""The one reminder each person with a place gets before a trip."""
from __future__ import annotations

import datetime as dt
import logging

from . import clock, notices
from .context import Context
from .models import BookingStatus, MailKind, Trip

log = logging.getLogger(__name__)


def due_at(ctx: Context, trip: Trip) -> dt.datetime:
    """reminder_hour, club time, reminder_days before the day of the trip. If
    that would not be before the start (an early walk with reminder_days 0),
    the same hour a day earlier."""
    zone = ctx.config.zone
    day = trip.starts_at.astimezone(zone).date() - dt.timedelta(days=ctx.config.reminder_days)
    hour = dt.time(ctx.config.reminder_hour)
    moment = dt.datetime.combine(day, hour, tzinfo=zone).astimezone(clock.UTC)
    if moment >= trip.starts_at:
        earlier = day - dt.timedelta(days=1)
        moment = dt.datetime.combine(earlier, hour, tzinfo=zone).astimezone(clock.UTC)
    return moment


def queue_due(ctx: Context) -> None:
    """Queue every reminder that is due and has not been queued.

    This also covers places given out after the reminder time, and reminders
    missed while the server was down. Can raise sqlite3.Error.
    """
    for trip in ctx.store.open_trips(ctx.now):
        if ctx.now < due_at(ctx, trip):
            continue
        for booking in ctx.store.bookings(trip.id, BookingStatus.GOING):
            member = ctx.store.member(booking.member_id)
            if member and member.active and not ctx.store.reminded(trip.id, member.id):
                ctx.store.mark_reminded(trip.id, member.id)
                notices.queue(ctx, MailKind.REMINDER, member, trip,
                              guest_line=notices.guest_line(booking.guests))
                log.info("queued mail kind=reminder member=%s trip=%s", member.id, trip.id)
