"""The wording of every email. Replies go to a person: the trip's contacts, else the club contact."""

from .clock import parse_time

SITE = "https://club.example"


def when(tx, trip):
    local = parse_time(trip["starts_at"]).astimezone(tx.config.timezone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _active(tx, member_ids):
    members = (tx.state["members"].get(str(i)) for i in member_ids)
    return [m for m in members if m and m["active"]]


def _club_addresses(tx):
    if tx.config.club_contact:
        return list(tx.config.club_contact)
    return [m["email"] for m in tx.state["members"].values() if m["active"] and m["organiser"]]


def _send(tx, to, kind, subject, paragraphs, trip=None):
    contacts = _active(tx, trip["contacts"]) if trip else []
    reply_to = [m["email"] for m in contacts] or _club_addresses(tx)
    who = " and ".join(m["name"] for m in contacts) or f"the {tx.config.club_name} contact"
    body = "\n\n".join([*paragraphs, f"Questions? Reply to this email to reach {who}.",
                        tx.config.club_name])
    tx.queue_mail(to, kind, subject, body, reply_to)


def _about_trip(tx, trip, member_id, kind, subject, paragraphs):
    """Email one member about a trip. Removed members get nothing."""
    for member in _active(tx, [member_id]):
        details = [f"{trip['title']}, {when(tx, trip)}."]
        if trip["details"]:
            details.append(trip["details"])
        _send(tx, member["email"], kind, f"{subject}: {trip['title']}",
              [f"Hello {member['name']},", *paragraphs, "\n".join(details)], trip)


def _guest(booking):
    return f" and your guest {booking['guest_name']}" if booking["guest_name"] else ""


def _by(organiser_acted):
    return " An organiser did this for you." if organiser_acted else ""


def login(tx, member, token):
    _send(tx, member["email"], "login", f"Your {tx.config.club_name} login link",
          [f"Hello {member['name']},", f"Use this link to log in:\n{SITE}/login?token={token}",
           "It works for seven days."])


def signed_up(tx, trip, booking, organiser_acted):
    _about_trip(tx, trip, booking["member_id"], "signup", "You have a place",
                [f"You{_guest(booking)} have a place on this trip.{_by(organiser_acted)}"])


def joined_waiting_list(tx, trip, booking, position, offered, organiser_acted):
    text = [f"You{_guest(booking)} are on the waiting list, number {position}."
            f"{_by(organiser_acted)}"]
    if offered:
        text.append("A place is free right now. The first person on the list to accept it gets it: "
                    "log in and choose 'Accept'.")
    _about_trip(tx, trip, booking["member_id"], "waiting", "You are on the waiting list", text)


def guest_added(tx, trip, booking, organiser_acted):
    state = "have a place" if booking["status"] == "going" else "are on the waiting list together"
    _about_trip(tx, trip, booking["member_id"], "guest", "Guest added",
                [f"You{_guest(booking)} {state}.{_by(organiser_acted)}"])


def guest_removed(tx, trip, booking, guest_name, organiser_acted):
    _about_trip(tx, trip, booking["member_id"], "guest", "Guest removed",
                [f"{guest_name} is no longer booked with you. Your own booking is unchanged."
                 f"{_by(organiser_acted)}"])


def dropped_out(tx, trip, booking, organiser_acted):
    _about_trip(tx, trip, booking["member_id"], "dropout", "You have dropped out",
                [f"You{_guest(booking)} are no longer booked on this trip.{_by(organiser_acted)}"])


def promoted(tx, trip, booking):
    _about_trip(tx, trip, booking["member_id"], "promoted", "You now have a place",
                [f"A place opened up, and you{_guest(booking)} have been moved in from the waiting "
                 "list.", "If you can no longer come, log in and choose 'Drop out'."])


def offer(tx, trip, booking, free):
    if booking["guest_name"] and free < 2:
        text = [f"A place has come free. You are waiting with your guest {booking['guest_name']}, "
                "so you need two, and only one is free. If you would like to come without your "
                "guest, log in, remove the guest, then choose 'Accept'."]
    else:
        text = ["A place has come free close to the trip, so it is not being given out "
                "automatically. The first person on the waiting list to accept gets it.",
                "To take it, log in and choose 'Accept'. If you cannot come, do nothing: you "
                "stay on the list."]
    _about_trip(tx, trip, booking["member_id"], "offer", "A place is free", text)


def accepted(tx, trip, booking, organiser_acted):
    _about_trip(tx, trip, booking["member_id"], "accepted", "You have a place",
                [f"You{_guest(booking)} now have a place on this trip.{_by(organiser_acted)}"])


def reminder(tx, trip, booking):
    _about_trip(tx, trip, booking["member_id"], "reminder", "Reminder",
                [f"This is a reminder that you{_guest(booking)} have a place on this trip.",
                 f"If you cannot come, please drop out so someone else can: log in at {SITE}/login "
                 "with this email address, open the trip and choose 'Drop out'."])


def changed(tx, trip, booking, changes):
    state = "have a place" if booking["status"] == "going" else "are on the waiting list"
    _about_trip(tx, trip, booking["member_id"], "changed", "Trip changed",
                ["This trip has changed:\n" + "\n".join(changes),
                 f"You {state}, as before. If that no longer suits you, log in and drop out."])


def cancelled(tx, trip, booking):
    _about_trip(tx, trip, booking["member_id"], "cancelled", "Trip cancelled",
                ["Sorry, this trip has been cancelled."])


def place_freed_late(tx, trip, member, free):
    """Tell the trip's contacts that a place was given up close to the start."""
    contacts = _active(tx, trip["contacts"])
    addresses = [m["email"] for m in contacts] or _club_addresses(tx)
    for address in addresses:
        _send(tx, address, "organiser_notice", f"Late drop-out: {trip['title']}",
              [f"{member['name']} ({member['phone'] or 'no phone number'}) no longer has a place, "
               f"or has one fewer, on {trip['title']}, {when(tx, trip)}.",
               f"Places now free: {max(free, 0)}."], trip)
