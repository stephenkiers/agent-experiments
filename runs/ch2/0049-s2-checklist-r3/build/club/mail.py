"""Every email the club sends, and writing them to the outbox."""
import json
import os

from . import clock

LOGIN_URL = "https://club.example/login"


def _queue(tx, to, subject, body, kind, **extra):
    message = {"to": to, "subject": subject, "body": body, "kind": kind, **extra}
    tx.run("INSERT INTO outbox (message) VALUES (?)", json.dumps(message))


def deliver(tx, folder):
    """Write queued mail to files. Safe to repeat after a crash."""
    for row in tx.all("SELECT id, message FROM outbox ORDER BY id"):
        path = os.path.join(folder, f"{row['id']:08d}.json")
        with open(path + ".part", "w", encoding="utf-8") as file:
            file.write(row["message"])
        os.replace(path + ".part", path)
        tx.run("DELETE FROM outbox WHERE id = ?", row["id"])


def when(tx, trip):
    return clock.spoken(clock.parse(trip["starts_at"]), tx.config.zone)


def _about_trip(tx, member, trip, subject, text, kind):
    """Mail about a trip. Replies go to the trip's contacts."""
    contacts = tx.all(
        "SELECT m.name, m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? ORDER BY m.id", trip["id"])
    body = f"Hello {member['name']},\n\n{text}\n\nTrip: {trip['title']}\nWhen: {when(tx, trip)}\n"
    if contacts:
        body += "\nQuestions? Reply to this email to reach " + ", ".join(c["name"] for c in contacts) + ".\n"
    _queue(tx, member["email"], f"{subject}: {trip['title']}", body, kind,
           reply_to=[c["email"] for c in contacts])


def login_link(tx, member, token, days):
    _queue(tx, member["email"], "Your login link",
           f"Hello {member['name']},\n\nUse this link to log in:\n\n{LOGIN_URL}?token={token}\n\n"
           f"It works for {days} days. If you didn't ask for it, you can ignore this email.\n",
           "login")


def _with_guest(guest_name):
    return f" with your guest {guest_name}" if guest_name else ""


def booked(tx, member, trip, status, position, guest_name):
    if status == "going":
        _about_trip(tx, member, trip, "You're going",
                    f"You have a place on this trip{_with_guest(guest_name)}.", "booking")
    else:
        _about_trip(tx, member, trip, "You're on the waiting list",
                    f"You are number {position} on the waiting list{_with_guest(guest_name)}.", "booking")


def dropped_out(tx, member, trip):
    _about_trip(tx, member, trip, "You've dropped out", "You are no longer signed up for this trip.", "booking")


def guest_removed(tx, member, trip, guest_name):
    _about_trip(tx, member, trip, "Guest removed",
                f"{guest_name} is no longer booked as your guest. Your own booking is unchanged.", "booking")


def moved_up(tx, member, trip, guest_name):
    _about_trip(tx, member, trip, "You have a place",
                f"A place came free and you have moved off the waiting list{_with_guest(guest_name)}.", "place")


def place_offered(tx, member, trip, guest_name, free):
    if guest_name and free < 2:
        text = (f"A place has come free, but you need two (you and {guest_name}). "
                "If you want to come on your own, remove your guest and then accept the place.")
    else:
        text = ("A place has come free close to the trip, so it isn't being given out automatically. "
                "The first person on the waiting list to accept gets it: log in and accept the place "
                "on this trip.")
    _about_trip(tx, member, trip, "A place is free", text, "offer")


def reminder(tx, member, trip, guest_name):
    _about_trip(tx, member, trip, "Reminder",
                f"This is a reminder that you have a place{_with_guest(guest_name)}.\n\n"
                "If you can't come, please drop out so someone else can have the place: log in at "
                f"{LOGIN_URL} (ask for a link with this email address), open the trip and choose "
                "to drop out. You can do this until the trip starts.", "reminder")


def trip_changed(tx, member, trip, old_title, old_when):
    changes = []
    if old_title != trip["title"]:
        changes.append(f'The title was "{old_title}".')
    if old_when != when(tx, trip):
        changes.append(f"It was on {old_when}; please note the new time.")
    _about_trip(tx, member, trip, "Trip changed",
                "A trip you signed up for has changed. " + " ".join(changes), "change")


def trip_cancelled(tx, member, trip):
    _about_trip(tx, member, trip, "Cancelled", "Sorry, this trip has been cancelled.", "cancellation")


def late_dropout(tx, contact, trip, member, guest_name):
    who = member["name"] + (f" (and guest {guest_name})" if guest_name else "")
    _about_trip(tx, contact, trip, "Late drop-out",
                f"{who} has dropped out close to the trip. Phone: {member['phone'] or 'not recorded'}.",
                "organiser")
