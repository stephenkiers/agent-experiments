"""The one reminder per person per trip, sent at `reminder_hour` club time, `reminder_days` earlier.

A reminder is recorded per member against the trip's start time, so it is sent exactly once, also
across restarts; if a trip is moved, going members get a fresh one at the new time. Someone who gets
a place after the reminder time is reminded straight away (the next tick).
"""
from datetime import datetime, timedelta

from . import trips
from .clock import UTC


def reminder_time(ctx, trip):
    zone = ctx.config.zone()
    local_start = trips.starts(trip).astimezone(zone)
    day = local_start.date() - timedelta(days=ctx.config.get("reminder_days"))
    local = datetime(day.year, day.month, day.day, ctx.config.get("reminder_hour"), tzinfo=zone)
    return local.astimezone(UTC)


def _due(ctx):
    now = ctx.clock.now()
    members = ctx.store.data["members"]
    for trip in ctx.store.data["trips"].values():
        if trip["cancelled"] or now >= trips.starts(trip) or now < reminder_time(ctx, trip):
            continue
        for entry in trips.going(trip):
            member = members[str(entry["member_id"])]
            if member["active"] and trip["reminded"].get(str(member["id"])) != trip["starts_at"]:
                yield trip, member


def has_due(ctx):
    return next(_due(ctx), None) is not None


def queue_due(ctx):
    for trip, member in list(_due(ctx)):
        trip["reminded"][str(member["id"])] = trip["starts_at"]
        ctx.mailer.queue("reminder", member, trip)
