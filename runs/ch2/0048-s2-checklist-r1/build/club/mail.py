"""Every email the service sends. Messages are queued in the database with the change
that caused them, then written to DATA_DIR/outbox by `deliver`."""
import json
import os
from pathlib import Path

from . import clock

LINK_BASE = "https://club.example"


def short_name(name: str) -> str:
    """'Mary Oliver' -> 'Mary O.', the only form of a name other members see."""
    parts = name.split()
    if len(parts) < 2:
        return name
    return f"{parts[0]} {parts[-1][0].upper()}."


def _queue(ctx, to, kind, subject, paragraphs, reply_to=None):
    message = {"to": to, "subject": subject, "body": "\n\n".join(paragraphs) + "\n",
               "kind": kind}
    if reply_to:
        message["reply_to"] = reply_to
    ctx.db.execute("INSERT INTO mail (message) VALUES (?)", (json.dumps(message),))


def contacts(ctx, trip_id):
    """The organisers who look after a trip; all organisers if none is left."""
    rows = ctx.db.execute(
        "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", (trip_id,)).fetchall()
    return rows or ctx.db.execute(
        "SELECT * FROM members WHERE active AND organiser ORDER BY id").fetchall()


def _about_trip(ctx, member, trip, kind, subject, paragraphs):
    """A message about one trip: replies go to the trip's contacts."""
    people = contacts(ctx, trip["id"])
    details = f"{trip['title']}\n{clock.spoken(trip['starts_at'], ctx.config.timezone)}"
    if trip["meeting_point"]:
        details += f"\nMeeting point: {trip['meeting_point']}"
    names = ", ".join(short_name(p["name"]) for p in people)
    _queue(ctx, member["email"], kind, f"{subject}: {trip['title']}",
           [f"Hello {member['name']},", *paragraphs, details,
            f"Questions? Reply to this email to reach {names}."],
           reply_to=[p["email"] for p in people])


def _drop_out_help(trip):
    return (f"If you can't come, please drop out so that someone else can have your place: "
            f"log in at {LINK_BASE}/login and choose this trip, or reply to this email.")


def _guest(guest_name):
    return f" Your guest, {guest_name}, is included." if guest_name else ""


def login_link(ctx, member, token, expires):
    _queue(ctx, member["email"], "login", "Your walking club login link",
           [f"Hello {member['name']},",
            f"{LINK_BASE}/login?token={token}",
            f"The link works until {clock.spoken(expires, ctx.config.timezone)}. "
            "If you didn't ask for it, you can ignore this email."])


def signed_up(ctx, member, trip, guest_name, by_organiser):
    who = "An organiser has signed you up." if by_organiser else "You're signed up."
    _about_trip(ctx, member, trip, "signup", "You have a place",
                [who + _guest(guest_name), _drop_out_help(trip)])


def joined_waiting_list(ctx, member, trip, position, guest_name, by_organiser):
    who = "An organiser has put you" if by_organiser else "You're"
    guest = f" with your guest, {guest_name}" if guest_name else ""
    _about_trip(ctx, member, trip, "waiting", "You're on the waiting list",
                [f"{who} on the waiting list{guest}, at number {position}. "
                 "We'll email you if a place comes free."])


def guest_added(ctx, member, trip, guest_name, by_organiser):
    who = "An organiser has added" if by_organiser else "You've added"
    _about_trip(ctx, member, trip, "guest", "Guest added",
                [f"{who} {guest_name} as your guest."])


def guest_removed(ctx, member, trip, guest_name, by_organiser):
    who = "An organiser has removed" if by_organiser else "You've removed"
    _about_trip(ctx, member, trip, "guest", "Guest removed",
                [f"{who} your guest, {guest_name}. Your own booking has not changed."])


def dropped_out(ctx, member, trip, by_organiser):
    who = "An organiser has taken you off" if by_organiser else "You've dropped out of"
    _about_trip(ctx, member, trip, "dropout", "You're no longer signed up",
                [f"{who} this trip."])


def moved_up(ctx, member, trip, guest_name):
    _about_trip(ctx, member, trip, "place", "You now have a place",
                ["A place has come free and it's yours." + _guest(guest_name),
                 _drop_out_help(trip)])


def place_offered(ctx, member, trip):
    _about_trip(ctx, member, trip, "offer", "A place is free - first to accept gets it",
                ["A place has come free close to the trip, so we have told everyone waiting. "
                 "The first to accept gets it.",
                 f"To accept, log in at {LINK_BASE}/login and accept the place on this trip."])


def reminder(ctx, member, trip, guest_name):
    _about_trip(ctx, member, trip, "reminder", "Reminder",
                ["This is a reminder that you have a place on this trip." + _guest(guest_name),
                 _drop_out_help(trip)])


def trip_changed(ctx, member, trip, changes):
    _about_trip(ctx, member, trip, "changed", "Trip changed",
                ["This trip has changed:", "\n".join(changes), "It is now:"])


def trip_cancelled(ctx, member, trip):
    _about_trip(ctx, member, trip, "cancelled", "Trip cancelled",
                ["We're sorry, this trip has been cancelled."])


def late_dropout(ctx, contact, trip, member, guest_name):
    guest = f" and their guest, {guest_name}," if guest_name else ""
    _about_trip(ctx, contact, trip, "organiser", "Late drop-out",
                [f"{member['name']} ({member['phone'] or 'no phone number'}){guest} "
                 "has dropped out close to the trip."])


def membership_ended(ctx, member, trips):
    lines = "\n".join(f"- {t['title']}, {clock.spoken(t['starts_at'], ctx.config.timezone)}"
                      for t in trips)
    _queue(ctx, member["email"], "removed", "You've been taken off upcoming trips",
           [f"Hello {member['name']},",
            "Your club membership has been closed, so you are no longer signed up for:", lines])


def deliver(store):
    """Write queued mail to the outbox. Each file appears complete or not at all."""
    outbox = Path(store.data_dir) / "outbox"
    with store.lock:
        outbox.mkdir(exist_ok=True)
        for row in store.db.execute("SELECT * FROM mail ORDER BY id").fetchall():
            partial = store.data_dir / "outgoing.tmp"
            partial.write_text(row["message"], encoding="utf-8")
            os.replace(partial, outbox / f"{row['id']:08d}.json")
            with store.db:
                store.db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
