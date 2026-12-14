"""Every email the service sends: who it goes to, what it says, and delivery.

Messages are queued in the database inside the same transaction as the change
they report, then written to DATA_DIR/outbox/ once that has been committed.  So
a crash can neither lose a message nor report something that did not happen,
and rewriting one after a crash reuses its file name rather than duplicating it.
"""

import json
import logging
import os

from .clock import parse_time

LOGIN_URL = "https://club.example/login?token="

HOW_TO_DROP_OUT = (
    "If you can't make it, please drop out so someone else can go: sign in to the "
    "club's trip pages, open this trip and choose to drop out. Or just reply to "
    "this email."
)


class Mailer:
    def __init__(self, db, data_dir, config):
        self.db = db
        self.config = config
        self.data_dir = data_dir
        self.outbox = os.path.join(data_dir, "outbox")
        os.makedirs(self.outbox, exist_ok=True)

    # -- delivery ---------------------------------------------------------

    def flush(self):
        """Write queued messages out.  Call only after the change is committed.

        A message that cannot be written stays queued for the next attempt; the
        change it reports has already happened, so the caller is not failed.
        """
        try:
            self._write_queued()
        except OSError:
            logging.exception("Could not write to the outbox; will try again")

    def _write_queued(self):
        rows = self.db.execute("SELECT id, message FROM mail_queue ORDER BY id").fetchall()
        for row in rows:
            name = f"{row['id']:010d}.json"
            temporary = os.path.join(self.data_dir, f".{name}.tmp")
            with open(temporary, "w", encoding="utf-8") as handle:
                handle.write(row["message"])
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, os.path.join(self.outbox, name))
            with self.db:
                self.db.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))

    def _queue(self, to, kind, subject, paragraphs, reply_to):
        message = {
            "to": to,
            "subject": subject,
            "body": "\n\n".join(p for p in paragraphs if p) + f"\n\n{self.config.club_name}\n",
            "kind": kind,
            "reply_to": reply_to,
        }
        self.db.execute("INSERT INTO mail_queue (message) VALUES (?)", (json.dumps(message),))

    # -- addresses and wording --------------------------------------------

    def contacts(self, trip_id):
        return self.db.execute(
            "SELECT m.id, m.name, m.email FROM trip_contacts c"
            " JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? AND m.active ORDER BY m.id",
            (trip_id,),
        ).fetchall()

    def _reply_to(self, trip_id):
        named = [_address(c["name"], c["email"]) for c in self.contacts(trip_id)]
        return named or list(self.config.club_contact)

    def when(self, starts_at):
        local = parse_time(starts_at).astimezone(self.config.timezone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def _summary(self, trip):
        lines = [f"Trip: {trip['title']}", f"Starts: {self.when(trip['starts_at'])}"]
        if trip["details"]:
            lines.append(trip["details"])
        return "\n".join(lines)

    def _to_member(self, member, trip, kind, subject, *paragraphs):
        self._queue(
            member["email"], kind, f"{subject}: {trip['title']}",
            [f"Hello {member['name']},", *paragraphs, self._summary(trip)],
            self._reply_to(trip["id"]),
        )

    # -- the messages ------------------------------------------------------

    def login_link(self, member, token):
        self._queue(
            member["email"], "login", "Your login link",
            [f"Hello {member['name']},",
             "Use this link to log in. It works for seven days.",
             LOGIN_URL + token],
            list(self.config.club_contact),
        )

    def going(self, member, trip, guest, by_organiser):
        who = f"You and your guest {guest} have places" if guest else "You have a place"
        self._to_member(member, trip, "signup", "You're going",
                        _on_behalf(by_organiser), f"{who} on this trip.", HOW_TO_DROP_OUT)

    def waiting(self, member, trip, guest, position, by_organiser):
        who = f"You and your guest {guest} are" if guest else "You are"
        self._to_member(
            member, trip, "waiting", "You're on the waiting list", _on_behalf(by_organiser),
            f"{who} number {position} on the waiting list. We'll email you if a place opens.")

    def promoted(self, member, trip, guest):
        who = f"you and your guest {guest}" if guest else "you"
        self._to_member(member, trip, "promoted", "You have a place",
                        f"A place has opened up and {who} are now going.", HOW_TO_DROP_OUT)

    def offer(self, member, trip, guest, free):
        if guest and free < 2:
            how = (f"Only one place is free, and you are waiting with your guest {guest}. "
                   "You can accept once two are free, or remove your guest and accept "
                   "this one for yourself.")
        else:
            how = ("The first person to accept gets it: sign in to the club's trip pages, "
                   "open this trip and accept the place.")
        self._to_member(
            member, trip, "offer", "A place is free",
            "A place has opened up close to the start, so it is being offered to everyone "
            "on the waiting list.", how,
            "You keep your spot on the waiting list whether or not you reply.")

    def dropped_out(self, member, trip, by_organiser):
        self._to_member(member, trip, "dropout", "You've dropped out", _on_behalf(by_organiser),
                        "You are no longer signed up for this trip.")

    def guest_changed(self, member, trip, guest, by_organiser):
        now = f"Your guest is now {guest}." if guest else "Your guest has been removed."
        self._to_member(member, trip, "guest", "Your booking has changed",
                        _on_behalf(by_organiser), now)

    def trip_changed(self, member, trip, old_trip, status):
        changes = []
        if old_trip["title"] != trip["title"]:
            changes.append(f"The name was \"{old_trip['title']}\".")
        if old_trip["starts_at"] != trip["starts_at"]:
            changes.append(f"It was due to start {self.when(old_trip['starts_at'])}.")
        if old_trip["details"] != trip["details"]:
            changes.append("The trip information has been updated.")
        keep = ("You still have your place." if status == "going"
                else "You are still on the waiting list.")
        self._to_member(member, trip, "changed", "Trip changed",
                        "This trip has changed. " + " ".join(changes), keep,
                        HOW_TO_DROP_OUT if status == "going" else "")

    def cancelled(self, member, trip):
        self._to_member(member, trip, "cancelled", "Trip cancelled",
                        "We're sorry, this trip has been cancelled.")

    def reminder(self, member, trip, guest):
        self._to_member(
            member, trip, "reminder", "Reminder",
            "This is a reminder that you have a place on this trip"
            + (f", with your guest {guest}." if guest else "."),
            HOW_TO_DROP_OUT)

    def late_dropout(self, trip, member, actor_id):
        """Tell the trip's contacts that someone pulled out close to the start."""
        contacts = self.contacts(trip["id"])
        recipients = [c["email"] for c in contacts if c["id"] != actor_id]
        if not contacts:
            recipients = list(self.config.club_contact)
        for address in recipients:
            self._queue(
                address, "late_dropout", f"Late dropout: {trip['title']}",
                [f"{member['name']} is no longer going, close to the start.",
                 self._summary(trip)],
                self._reply_to(trip["id"]))


def _on_behalf(by_organiser):
    return "An organiser has made this change for you." if by_organiser else ""


def _address(name, address):
    if any(c in name for c in '()<>[]:;@\\,."'):
        name = '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return f"{name} <{address}>"
