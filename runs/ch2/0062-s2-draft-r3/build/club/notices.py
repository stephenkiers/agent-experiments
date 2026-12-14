"""The wording of every email about a trip."""
import json

from . import mail


def _trip(ctx, trip):
    return f'"{trip["title"]}" on {mail.when(ctx, trip["starts_at"])}'


def _with(guests):
    return f" with your guest {' and '.join(guests)}" if guests else ""


def _to_member(ctx, member, subject, message, kind):
    mail.send(ctx, member["email"], subject, f"Hello {member['name']},\n\n{message}", kind)


def _actor(by_organiser):
    return "An organiser has made this change for you.\n\n" if by_organiser else ""


def signed_up(ctx, trip, member, standing, guests, offered_free, by_organiser):
    if standing["status"] == "going":
        subject = f"you have a place on {trip['title']}"
        message = f"You have a place on {_trip(ctx, trip)}{_with(guests)}."
    else:
        subject = f"you are on the waiting list for {trip['title']}"
        message = (
            f"You are on the waiting list for {_trip(ctx, trip)}{_with(guests)}. "
            f"Your position is {standing['position']}."
        )
    if offered_free:
        message += (
            f"\n\nFree places right now: {offered_free}. The first person waiting to accept "
            "gets a place, so log in and accept if your booking fits."
        )
    _to_member(ctx, member, subject, _actor(by_organiser) + message, "booking")


def guests_changed(ctx, trip, member, standing, guests, by_organiser):
    who = f"Your guest is now {' and '.join(guests)}." if guests else "You no longer have a guest."
    where = (
        "You have a place."
        if standing["status"] == "going"
        else f"You are on the waiting list at position {standing['position']}."
    )
    _to_member(
        ctx, member, f"your booking for {trip['title']} has changed",
        f"{_actor(by_organiser)}Your booking for {_trip(ctx, trip)} has changed. {who} {where}",
        "booking",
    )


def dropped_out(ctx, trip, member, guests, by_organiser):
    also = f" Your guest {' and '.join(guests)} has been taken off too." if guests else ""
    _to_member(
        ctx, member, f"you have dropped out of {trip['title']}",
        f"{_actor(by_organiser)}You are no longer signed up for {_trip(ctx, trip)}.{also}",
        "booking",
    )


def accepted(ctx, trip, member, guests, by_organiser):
    _to_member(
        ctx, member, f"you have a place on {trip['title']}",
        f"{_actor(by_organiser)}A place has been accepted on {_trip(ctx, trip)}{_with(guests)}.",
        "booking",
    )


def moved_up(ctx, trip, booking):
    _to_member(
        ctx, booking, f"you now have a place on {trip['title']}",
        f"A place came free. You have moved off the waiting list and now have a place on "
        f"{_trip(ctx, trip)}{_with(json.loads(booking['guests']))}.\n\n"
        "If you cannot come, please log in and drop out.",
        "promoted",
    )


def offer(ctx, trip, booking, free):
    needed = 1 + len(json.loads(booking["guests"]))
    note = (
        "Log in and accept to take it. The first person to accept gets it."
        if needed <= free
        else f"Your booking needs {needed} places, so you cannot accept yet. You keep your "
        "turn. You could also remove your guest and then accept."
    )
    _to_member(
        ctx, booking, f"a place is free on {trip['title']}",
        f"A place has come free on {_trip(ctx, trip)}. Free places now: {free}.\n\n{note}",
        "offer",
    )


def time_changed(ctx, trip, member, old_start):
    _to_member(
        ctx, member, f"new time for {trip['title']}",
        f"The start of \"{trip['title']}\" has changed.\n\n"
        f"Old time: {mail.when(ctx, old_start)}\nNew time: {mail.when(ctx, trip['starts_at'])}",
        "changed",
    )


def cancelled(ctx, trip, member):
    _to_member(
        ctx, member, f"{trip['title']} is cancelled",
        f"Sorry, {_trip(ctx, trip)} has been cancelled.",
        "cancelled",
    )


def reminder(ctx, trip, booking):
    _to_member(
        ctx, booking, f"reminder for {trip['title']}",
        f"A reminder that you are going on {_trip(ctx, trip)}"
        f"{_with(json.loads(booking['guests']))}.\n\nIf you cannot come, please drop out so "
        "that someone else can have your place.",
        "reminder",
    )


def _to_contacts(ctx, trip, subject, message, kind):
    rows = ctx.db.execute(
        "SELECT m.email FROM trip_contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id",
        (trip["id"],),
    ).fetchall()
    addresses = [row["email"] for row in rows] or [
        ctx.config.club_contact or ctx.fallback_contact
    ]
    for address in addresses:
        mail.send(ctx, address, subject, message, kind)


def late_dropout(ctx, trip, member, freed, free):
    _to_contacts(
        ctx, trip, f"late drop-out from {trip['title']}",
        f"{member['name']} is no longer coming on {_trip(ctx, trip)}. Places they held: "
        f"{freed}. Free places now: {max(free, 0)}.",
        "late_dropout",
    )


def empty_places(ctx, trip, free, waiting):
    _to_contacts(
        ctx, trip, f"empty places on {trip['title']}",
        f"{_trip(ctx, trip)} starts soon. Free places: {free}. Bookings still waiting: "
        f"{waiting}.",
        "empty_place",
    )
