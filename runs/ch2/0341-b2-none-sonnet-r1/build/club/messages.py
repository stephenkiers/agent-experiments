"""The wording of every email. Each function returns (subject, body)."""
from .clock import describe_time


def _email(name, subject, *paragraphs):
    return subject, "\n\n".join([f"Hello {name},", *paragraphs, "The walking club"]) + "\n"


def _trip(trip):
    return f"{trip['title']}, {describe_time(trip['starts_at'])}"


def login(name, link):
    return _email(name, "Your login link",
                  f"Use this link to log in. It works once, for one hour:\n{link}",
                  "If you did not ask for it, you can ignore this email.")


def welcome(name):
    return _email(name, "Welcome to the walking club",
                  "You have been added as a member. To log in, ask for a login link "
                  "with this email address.")


def removed(name, trips):
    paragraphs = ["You have been removed from the club's member list."]
    if trips:
        paragraphs.append("You are no longer signed up for:\n" + "\n".join(map(_trip, trips)))
    return _email(name, "You have been removed from the walking club", *paragraphs)


def signed_up(name, trip, position):
    if position is None:
        return _email(name, f"You have a place: {trip['title']}",
                      f"You have a place on {_trip(trip)}.")
    return _email(name, f"You are on the waiting list: {trip['title']}",
                  f"{_trip(trip)} is full. You are number {position} on the waiting list. "
                  "We will email you if a place comes up.")


def promoted(name, trip):
    return _email(name, f"A place is yours: {trip['title']}",
                  f"A place has come up and you are now going on {_trip(trip)}.",
                  "If you can no longer come, please drop out so someone else can.")


def dropped_out(name, trip):
    return _email(name, f"You have dropped out: {trip['title']}",
                  f"You are no longer signed up for {_trip(trip)}.")


def trip_changed(name, old, new, was_going, going, position):
    """`position` is the place on the waiting list, used only if not going."""
    paragraphs = [f"There is a change to {_trip(old)}."]
    if (old["title"], old["starts_at"]) != (new["title"], new["starts_at"]):
        paragraphs.append(f"It is now: {_trip(new)}.")
    if going and not was_going:
        paragraphs.append("More places have opened and you now have one.")
    elif was_going and not going:
        paragraphs.append("Sorry: there are now fewer places, and you have moved to the "
                          f"waiting list, at number {position}.")
    elif going:
        paragraphs.append("You still have a place.")
    else:
        paragraphs.append(f"You are number {position} on the waiting list.")
    return _email(name, f"Change to your trip: {new['title']}", *paragraphs)


def cancelled(name, trip):
    return _email(name, f"Cancelled: {trip['title']}",
                  f"Sorry, {_trip(trip)} has been cancelled.")


def reminder(name, trip):
    return _email(name, f"Reminder: {trip['title']}",
                  f"You are going on {_trip(trip)}.",
                  "If you can no longer come, please drop out so someone else can.")
