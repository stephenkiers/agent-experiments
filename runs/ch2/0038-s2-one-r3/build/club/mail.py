"""The wording of every email. Times are shown in the club's time zone."""

from . import clock


def when(work, starts_at):
    local = clock.parse(starts_at).astimezone(work.config.tz)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _send(work, member, kind, subject, *paragraphs):
    body = "\n\n".join((f"Hello {member['name']},",) + paragraphs) + "\n"
    work.send(member["email"], kind, subject, body)


def _trip(work, trip):
    return f"{trip['title']}, {when(work, trip['starts_at'])}"


def _guest(booking):
    return f" with your guest {booking['guest_name']}" if booking["guest_name"] else ""


def login(work, member, token):
    _send(work, member, "login", "Your login link",
          f"Use this link to log in:\nhttps://club.example/login?token={token}",
          "It works for seven days. If you did not ask for it, you can ignore this email.")


def booked(work, member, trip, booking, position, by_organiser):
    """Sent when a booking is made or its guest changes."""
    where = f"{_guest(booking)} on {_trip(work, trip)}"
    if booking["status"] == "going":
        subject = f"You're going: {trip['title']}"
        state = (f"An organiser has booked you a place{where}." if by_organiser
                 else f"You have a place{where}.")
    else:
        subject = f"Waiting list: {trip['title']}"
        who = "An organiser has put you" if by_organiser else "You are"
        state = (f"{who} on the waiting list{_guest(booking)} for {_trip(work, trip)}. "
                 f"You are number {position}.")
    _send(work, member, "booking", subject, state)


def dropped(work, member, trip, booking, by_organiser):
    _send(work, member, "dropout", f"Booking cancelled: {trip['title']}",
          f"An organiser has taken you{_guest(booking)} off {_trip(work, trip)}." if by_organiser
          else f"Your booking{_guest(booking)} on {_trip(work, trip)}, is cancelled.")


def moved_up(work, member, trip, booking):
    _send(work, member, "promoted", f"A place is yours: {trip['title']}",
          f"A place came free, so you{_guest(booking)} are now going on {_trip(work, trip)}.",
          "If you can no longer come, please drop out so that someone else can.")


def offer(work, member, trip, booking):
    _send(work, member, "offer", f"A place is free: {trip['title']}",
          f"There is now room for you{_guest(booking)} on {_trip(work, trip)}.",
          "It goes to the first person on the waiting list to accept it. "
          "Log in to the club site to accept.")


def time_changed(work, member, trip, old_starts_at):
    _send(work, member, "changed", f"New time: {trip['title']}",
          f"{trip['title']} has moved.",
          f"Was: {when(work, old_starts_at)}\nNow: {when(work, trip['starts_at'])}",
          "If you can't make the new time, please drop out.")


def cancelled(work, member, trip):
    _send(work, member, "cancelled", f"Cancelled: {trip['title']}",
          f"{_trip(work, trip)} has been cancelled.")


def reminder(work, member, trip, booking):
    _send(work, member, "reminder", f"Reminder: {trip['title']}",
          f"You{_guest(booking)} are booked on {_trip(work, trip)}.",
          "If you can't come, please drop out so that someone else can.")


def empty_places(work, address, name, trip, free, waiting):
    _send(work, {"email": address, "name": name}, "empty_places",
          f"Empty places: {trip['title']}",
          f"{_trip(work, trip)} still has empty places: {free} of {trip['places']}.",
          f"Bookings on the waiting list: {waiting}.")


def membership_ended(work, member, trips):
    lines = "\n".join(_trip(work, trip) for trip in trips)
    _send(work, member, "removed", "Your club bookings have been cancelled",
          "Your club membership has been switched off, and these bookings are cancelled:",
          lines)
