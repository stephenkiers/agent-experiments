"""Who gets a free place, and when reminders are due.

`settle` brings every upcoming trip up to date with the clock. It is safe to
call at any moment and as often as you like.

More than `late_window_hours` before the start:
  * free places go to the waiting list in order; a member with a guest is
    passed over while only one place is free;
  * if one place is free and only member-plus-guest bookings are waiting, each
    in turn is offered it (without the guest) for `claim_hours`.
Inside that window nothing is handed out: those waiting are told, and the
first to accept gets the place.
"""
import datetime as dt

from . import notices
from .clock import format_time, parse_time


def size(booking):
    return 2 if booking["guest_name"] is not None else 1


def taken(ctx, trip_id):
    return ctx.one("SELECT COUNT(*) + COUNT(guest_name) FROM bookings"
                   " WHERE trip_id=? AND status='going'", trip_id)[0]


def free(ctx, trip):
    """Places not taken. Negative if the trip is over-full."""
    return trip["places"] - taken(ctx, trip["id"])


def waiting(ctx, trip_id):
    return ctx.all("SELECT * FROM bookings WHERE trip_id=? AND status='waiting' ORDER BY id",
                   trip_id)


def has_started(ctx, trip):
    return ctx.now >= trip["starts_at"]


def late_from(ctx, trip):
    hours = ctx.settings["late_window_hours"]
    return format_time(parse_time(trip["starts_at"]) - dt.timedelta(hours=hours))


def is_late(ctx, trip):
    return ctx.now >= late_from(ctx, trip)


def signups_closed(ctx, trip):
    """True once it is too close to the start to sign up. 0 hours means never."""
    left = parse_time(trip["starts_at"]) - ctx.moment
    # Compared as seconds, so that a huge setting can't overflow a date.
    return left.total_seconds() < ctx.settings["signup_closes_hours"] * 3600


def withdraw_offer(ctx, booking, passed=False):
    ctx.run("UPDATE bookings SET offer_kind=NULL, offer_expires_at=NULL, passed=? WHERE id=?",
            int(passed), booking["id"])
    notices.discard(ctx, booking["trip_id"], booking["member_id"], ("offer", "place_free"))


def give_place(ctx, booking, guest_name):
    ctx.run("UPDATE bookings SET status='going', guest_name=?, offer_kind=NULL,"
            " offer_expires_at=NULL, passed=0 WHERE id=?", guest_name, booking["id"])
    notices.discard(ctx, booking["trip_id"], booking["member_id"], ("offer", "place_free"))


def _offer(ctx, trip, booking, kind, expires_at):
    ctx.run("UPDATE bookings SET offer_kind=?, offer_expires_at=? WHERE id=?",
            kind, expires_at, booking["id"])
    if kind == "claim":
        notices.about_trip(ctx, "offer", trip, booking["member_id"], booking["guest_name"],
                           deadline=notices.when(ctx, expires_at))
    else:
        notices.about_trip(ctx, "place_free", trip, booking["member_id"], booking["guest_name"])


def _refresh_offers(ctx, trip, late):
    """Lapse, shorten or withdraw offers that no longer fit the time."""
    for booking in waiting(ctx, trip["id"]):
        kind = booking["offer_kind"]
        if kind is None:
            continue
        if kind != ("late" if late else "claim"):
            withdraw_offer(ctx, booking)
            continue
        limit = trip["starts_at"] if late else late_from(ctx, trip)
        expires = limit if late else min(booking["offer_expires_at"], limit)
        if expires <= ctx.now:
            withdraw_offer(ctx, booking, passed=True)
        else:
            ctx.run("UPDATE bookings SET offer_expires_at=? WHERE id=?", expires, booking["id"])


def _invite_late(ctx, trip):
    spare = free(ctx, trip)
    queue = waiting(ctx, trip["id"])
    # If nobody fits, they all have guests and may come alone.
    for booking in [b for b in queue if size(b) <= spare] or queue:
        if booking["offer_kind"] is None:
            _offer(ctx, trip, booking, "late", trip["starts_at"])


def _hand_out(ctx, trip, quiet):
    while True:
        spare = free(ctx, trip)
        queue = waiting(ctx, trip["id"])
        held = any(b["offer_kind"] for b in queue)
        if not queue or (held and spare < 2):
            return  # A place on offer can't be taken by anyone else.
        fitting = next((b for b in queue if size(b) <= spare), None)
        if spare < 2 and (held or any(b["passed"] for b in queue)):
            # Offers are going round: carry on down the queue.
            pick = next((b for b in queue if not b["passed"]), fitting)
        else:
            pick = fitting or queue[0]
        if pick is None:
            return  # Everyone has had a turn; the place stays open.
        if size(pick) > spare:
            expires = min(ctx.later(hours=ctx.settings["claim_hours"]), late_from(ctx, trip))
            _offer(ctx, trip, pick, "claim", expires)
            return
        give_place(ctx, pick, pick["guest_name"])
        if pick["id"] != quiet:
            notices.about_trip(ctx, "promoted", trip, pick["member_id"], pick["guest_name"])


def allocate(ctx, trip, quiet=None):
    """Deal with free places on one trip.

    `quiet` is a booking that gets its own confirmation, so no "you've moved
    up" email is needed for it.
    """
    if trip["cancelled"] or has_started(ctx, trip):
        for booking in waiting(ctx, trip["id"]):
            if booking["offer_kind"]:
                withdraw_offer(ctx, booking)
        return
    late = is_late(ctx, trip)
    _refresh_offers(ctx, trip, late)
    if free(ctx, trip) <= 0:
        # No place left: end any offers, and the next one starts afresh.
        for booking in waiting(ctx, trip["id"]):
            if booking["offer_kind"] or booking["passed"]:
                withdraw_offer(ctx, booking)
    elif late:
        _invite_late(ctx, trip)
    else:
        _hand_out(ctx, trip, quiet)


def reminder_due_at(ctx, trip):
    day = parse_time(trip["starts_at"]).astimezone(ctx.zone).date()
    day -= dt.timedelta(days=ctx.settings["reminder_days"])
    due = dt.datetime.combine(day, dt.time(ctx.settings["reminder_hour"]), tzinfo=ctx.zone)
    return format_time(due)


def send_reminders(ctx, trip):
    """Queue any reminder that is due and has not been queued before."""
    if trip["cancelled"] or has_started(ctx, trip) or ctx.now < reminder_due_at(ctx, trip):
        return
    unreminded = ctx.all(
        "SELECT * FROM bookings b WHERE trip_id=? AND status='going' AND NOT EXISTS"
        " (SELECT 1 FROM reminders r WHERE r.trip_id=b.trip_id AND r.member_id=b.member_id"
        " AND r.schedule_version=?)", trip["id"], trip["schedule_version"])
    for booking in unreminded:
        ctx.run("INSERT INTO reminders VALUES (?,?,?)",
                trip["id"], booking["member_id"], trip["schedule_version"])
        notices.about_trip(ctx, "reminder", trip, booking["member_id"], booking["guest_name"])


def settle(ctx):
    trips = ctx.all(
        "SELECT * FROM trips WHERE starts_at > ? OR id IN"
        " (SELECT trip_id FROM bookings WHERE offer_kind IS NOT NULL)", ctx.now)
    for trip in trips:
        allocate(ctx, trip)
        send_reminders(ctx, trip)
