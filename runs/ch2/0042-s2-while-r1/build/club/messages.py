"""The wording of every email. Each function queues one message.

`kind` is "login" or "reminder" as the contract requires; the others are our own.
"""
from . import clock, mail


def when(ctx, trip):
    local = clock.parse(trip["starts_at"]).astimezone(ctx.config.zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _trip_mail(ctx, conn, trip, member, kind, subject, text):
    """A message about a trip: adds the trip details and sends replies to its contacts."""
    contacts = conn.execute(
        "SELECT name, email FROM members JOIN contacts ON member_id = id "
        "WHERE trip_id = ? AND active ORDER BY id", (trip["id"],)).fetchall()
    details = [f"Trip: {trip['title']}", f"When: {when(ctx, trip)}"]
    if trip["meeting_point"]:
        details.append(f"Meet: {trip['meeting_point']}")
    if contacts:
        details.append("Questions? Reply to this email to reach "
                       + " and ".join(c["name"] for c in contacts) + ".")
    body = f"Hello {member['name']},\n\n{text}\n\n" + "\n".join(details) + "\n"
    mail.queue(conn, member["email"], kind, f"{subject}: {trip['title']}", body,
               [c["email"] for c in contacts])


def login(ctx, conn, member, token):
    mail.queue(conn, member["email"], "login", "Your login link",
               f"Hello {member['name']},\n\nUse this link to log in:\n\n"
               f"{ctx.config.site_url}/login?token={token}\n\n"
               "It works for seven days. If you didn't ask for it, you can ignore this email.\n")


def _how_to(ctx, action):
    return f"To {action}, log in at {ctx.config.site_url}/login and open the trip."


def _party(booking):
    return f"you and your guest {booking['guest_name']}" if booking["guest_name"] else "you"


def going(ctx, conn, trip, booking):
    _trip_mail(ctx, conn, trip, booking, "going", "You have a place",
               f"There is a place for {_party(booking)} on this trip.\n\n"
               + _how_to(ctx, "drop out"))


def waiting(ctx, conn, trip, booking, position):
    _trip_mail(ctx, conn, trip, booking, "waiting", "You are on the waiting list",
               f"We've put {_party(booking)} on the waiting list, at number {position}. "
               "We'll email you if a place comes up.")


def place_offered(ctx, conn, trip, booking, free):
    text = (f"A place has come free close to the start ({free} available). "
            "The first person waiting to accept gets it.\n\n" + _how_to(ctx, "accept"))
    if booking["guest_name"] and free < 2:
        text += ("\n\nYou are booked with a guest, so you need two places. "
                 "To take one place on your own, remove your guest first.")
    _trip_mail(ctx, conn, trip, booking, "offer", "A place is free", text)


def guest_removed(ctx, conn, trip, booking):
    _trip_mail(ctx, conn, trip, booking, "guest", "Guest removed",
               "Your guest has been removed from your booking. You keep your own "
               + ("place." if booking["going"] else "spot on the waiting list."))


def dropped_out(ctx, conn, trip, booking):
    _trip_mail(ctx, conn, trip, booking, "dropout", "You have dropped out",
               f"We've taken {_party(booking)} off this trip.")


def late_dropout(ctx, conn, trip, organiser, booking):
    was = "had a place" if booking["going"] else "was waiting"
    guest = f" (with guest {booking['guest_name']})" if booking["guest_name"] else ""
    _trip_mail(ctx, conn, trip, organiser, "late-dropout", "Late drop-out",
               f"{booking['name']}{guest} {was} and has dropped out close to the start. "
               f"Phone: {booking['phone'] or 'not recorded'}.")


def changed(ctx, conn, trip, booking, changes):
    _trip_mail(ctx, conn, trip, booking, "changed", "Trip changed",
               "This trip has changed:\n" + "\n".join(f"- {c}" for c in changes)
               + "\n\n" + _how_to(ctx, "drop out"))


def cancelled(ctx, conn, trip, booking):
    _trip_mail(ctx, conn, trip, booking, "cancelled", "Trip cancelled",
               "Sorry, this trip has been cancelled.")


def reminder(ctx, conn, trip, booking):
    _trip_mail(ctx, conn, trip, booking, "reminder", "Reminder",
               f"This is a reminder that {_party(booking)} "
               f"{'have places' if booking['guest_name'] else 'have a place'} on this trip.\n\n"
               "If you can't make it, please drop out so someone else can go. "
               + _how_to(ctx, "drop out"))
