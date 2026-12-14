"""The wording of every email.

Times are shown in the club's own time zone, as 24-hour HH:MM.
"""

from . import clock, mail


def when(ctx, trip):
    local = clock.parse(trip["starts_at"]).astimezone(ctx.config.zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _send(ctx, member, kind, subject, *lines):
    body = f"Hello {member['name']},\n\n" + "\n".join(lines) + "\n"
    mail.send(ctx, member["email"], kind, subject, body)


def _with_guest(booking):
    return f" with your guest {booking['guest_name']}" if booking["guest_name"] else ""


def login_link(ctx, member, token):
    _send(ctx, member, "login", "Your login link",
          "Use this link to log in. It works for seven days.", "",
          f"https://club.example/login?token={token}")


def signed_up(ctx, member, trip, booking, by_organiser):
    who = "An organiser has signed you up" if by_organiser else "You are signed up"
    _send(ctx, member, "confirmation", f"You have a place: {trip['title']}",
          f"{who}{_with_guest(booking)} for {trip['title']} on {when(ctx, trip)}.")


def waiting(ctx, member, trip, booking, position, by_organiser):
    who = "An organiser has put you" if by_organiser else "You are"
    _send(ctx, member, "waiting", f"Waiting list: {trip['title']}",
          f"{who} on the waiting list{_with_guest(booking)} for {trip['title']} "
          f"on {when(ctx, trip)}.",
          f"Your position is {position}.")


def guest_changed(ctx, member, trip, booking, by_organiser):
    who = "An organiser has changed" if by_organiser else "You have changed"
    guest = booking["guest_name"]
    now = f"Your guest is now {guest}." if guest else "You no longer have a guest."
    _send(ctx, member, "guest", f"Your guest: {trip['title']}",
          f"{who} your booking for {trip['title']} on {when(ctx, trip)}.", now)


def dropped_out(ctx, member, trip, by_organiser):
    who = "An organiser has taken you off" if by_organiser else "You have dropped out of"
    _send(ctx, member, "dropout", f"No longer signed up: {trip['title']}",
          f"{who} {trip['title']} on {when(ctx, trip)}.")


def moved_up(ctx, member, trip, booking):
    _send(ctx, member, "promoted", f"You now have a place: {trip['title']}",
          f"A place came free, and it is yours{_with_guest(booking)}: "
          f"{trip['title']} on {when(ctx, trip)}.",
          "If you can't come, please drop out so someone else can.")


def accepted(ctx, member, trip, booking, by_organiser):
    who = "An organiser has taken the place for you" if by_organiser else "You took the place"
    _send(ctx, member, "confirmation", f"You have a place: {trip['title']}",
          f"{who}{_with_guest(booking)} on {trip['title']}, {when(ctx, trip)}.")


def place_offered(ctx, member, trip, fits=True):
    """`fits` is false for a member and guest when only one place is free."""
    how = (["Log in and accept to take it."] if fits else
           ["Your booking is for you and your guest, so you can accept only when two",
            "places are free. You keep your turn on the waiting list."])
    _send(ctx, member, "offer", f"A place is free: {trip['title']}",
          f"There is a free place on {trip['title']} on {when(ctx, trip)}.",
          "As the trip is soon, nobody is moved up automatically. The first person on",
          "the waiting list to accept gets it.", *how)


def time_changed(ctx, member, trip, old_trip):
    _send(ctx, member, "changed", f"New time: {trip['title']}",
          f"{trip['title']} now starts on {when(ctx, trip)}.",
          f"It was {when(ctx, old_trip)}.",
          "If you can no longer come, please drop out.")


def cancelled(ctx, member, trip):
    _send(ctx, member, "cancelled", f"Cancelled: {trip['title']}",
          f"{trip['title']} on {when(ctx, trip)} has been cancelled.")


def reminder(ctx, member, trip, booking):
    _send(ctx, member, "reminder", f"Reminder: {trip['title']}",
          f"You have a place{_with_guest(booking)} on {trip['title']} on {when(ctx, trip)}.",
          "If you can't come, please drop out so someone else can.")


def empty_places(ctx, address, trip, free, waiting_count):
    mail.send(ctx, address, "empty_place", f"Unfilled places: {trip['title']}",
              f"{trip['title']} on {when(ctx, trip)} still has {free} empty place(s).\n"
              f"Bookings on the waiting list: {waiting_count}.\n")


def membership_ended(ctx, member, trips):
    _send(ctx, member, "removed", "Your club membership has ended",
          "You are no longer signed up for:",
          *[f"- {trip['title']} on {when(ctx, trip)}" for trip in trips])
