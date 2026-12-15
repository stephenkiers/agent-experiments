"""Outgoing email: templates, a persistent queue, and swappable senders.

Every email is queued in the saved state together with the change that caused it, then delivered.
A failed email stays in the queue (listed by GET /mail/failures) and is retried until
`mail_retry_days` have passed.

Wording lives in templates/<kind>.txt: a first line `Subject: ...`, a blank line, then the body.
Placeholders look like $name or ${name}. A missing or broken template falls back to DEFAULTS.

Senders: MAIL_SENDER=file (default) writes JSON files to DATA_DIR/outbox. To use something else set
MAIL_SENDER=package.module:ClassName; the class is built with the data directory and must have
`send(mail)` (mail is a dict with to, subject, body, kind, reply_to) that raises on failure.
"""
import importlib
import json
import logging
import os
import string
from datetime import timedelta

log = logging.getLogger("club")

# kind -> (subject, body, placeholders that must survive in a custom template)
DEFAULTS = {
    "login": ("Your login link",
              "Hello $name,\n\nUse this link to log in (it works for $days days):\n$link\n",
              ["link"]),
    "signed_up": ("You are going on $title",
                  "Hello $name,\n\nYou have a place on $title, starting $when.$guest_line\n$note\n", []),
    "waitlisted": ("You are on the waiting list for $title",
                   "Hello $name,\n\n$title ($when) is full. You are number $position on the waiting "
                   "list.$guest_line\nYou will be emailed if a place comes up.\n$note\n", []),
    "promoted": ("You have a place on $title",
                 "Hello $name,\n\nA place has come up and you are now going on $title, "
                 "starting $when.$guest_line\n", []),
    "dropped_out": ("You are no longer on $title",
                    "Hello $name,\n\nYou are no longer signed up for $title ($when).\n$note\n", []),
    "booking_changed": ("Your booking for $title has changed",
                        "Hello $name,\n\nYour booking for $title ($when) has changed. $status_line"
                        "$guest_line\n$note\n", []),
    "place_free": ("$free place(s) free on $title",
                   "Hello $name,\n\n$title starts soon ($when) and $free place(s) are free. "
                   "Places are not handed out automatically now: the first person to accept gets "
                   "one. You need $needed place(s). To accept, use POST /trips/$trip_id/accept.\n",
                   []),
    "trip_changed": ("$title has changed",
                     "Hello $name,\n\nThe trip is now called $title and starts $when. "
                     "Your place is unchanged.\nIf you can no longer come, please drop out.\n", []),
    "cancelled": ("$title is cancelled",
                  "Hello $name,\n\n$title ($when) has been cancelled.$reason_line\n", []),
    "reminder": ("Reminder: $title on $when",
                 "Hello $name,\n\nA reminder that you are going on $title, starting $when.$guest_line\n"
                 "If you can no longer come, please drop out as soon as you can so that someone "
                 "waiting can have your place: log in and drop out of trip $trip_id, or reply to "
                 "this email.\n", []),
    "contact_dropout": ("$who dropped out of $title",
                        "$who ($phone) has dropped out of $title ($when), less than $hours hours "
                        "before it starts.$guest_line\n", []),
    "contact_promoted": ("$who has been given a place on $title",
                         "$who ($phone) has been given a place on $title ($when).$guest_line\n", []),
}


class FileSender:
    """Writes each email as one JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.outbox = os.path.join(data_dir, "outbox")

    def send(self, mail):
        os.makedirs(self.outbox, exist_ok=True)
        # The name comes from the mail id, so re-sending after a crash overwrites, not duplicates.
        name = f"{mail['id']:08d}-{mail['kind']}.json"
        tmp = os.path.join(self.outbox, name + ".tmp")
        body = {k: mail[k] for k in ("to", "subject", "body", "kind", "reply_to")}
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(body, f, indent=2)
        os.replace(tmp, os.path.join(self.outbox, name))


def make_sender(spec, data_dir):
    if not spec or spec == "file":
        return FileSender(data_dir)
    module, _, attr = spec.partition(":")
    return getattr(importlib.import_module(module), attr)(data_dir)


class Mailer:
    def __init__(self, club, templates_dir, sender):
        self.club = club
        self.templates_dir = templates_dir
        self.sender = sender

    # -- writing -------------------------------------------------------------------------

    def _render(self, kind, values):
        subject, body, required = DEFAULTS[kind]
        path = os.path.join(self.templates_dir, kind + ".txt")
        try:
            with open(path, encoding="utf-8") as f:
                head, sep, rest = f.read().partition("\n")
            if not head.lower().startswith("subject:") or not sep:
                raise ValueError("first line must be 'Subject: ...'")
            custom_subject, custom_body = head[8:].strip(), rest.lstrip("\n")
            for name in required:
                if f"${name}" not in custom_body and f"${{{name}}}" not in custom_body:
                    raise ValueError(f"must contain ${name}")
            if custom_subject:
                subject, body = custom_subject, custom_body
        except Exception as exc:
            log.error("template %s unusable (%s); using built-in wording", path, exc)
        return (string.Template(subject).safe_substitute(values).replace("\n", " "),
                string.Template(body).safe_substitute(values))

    def queue(self, kind, to, values, reply_to=None):
        """Queue one email. `values` are the placeholders; they must not hold other people's details."""
        if not to:
            return
        subject, body = self._render(kind, values)
        data = self.club.data
        data["mail_queue"].append({
            "id": self.club.store.next_id("mail"),
            "kind": kind, "to": to, "subject": subject, "body": body,
            "reply_to": reply_to or [], "attempts": 0, "status": "pending",
            "error": None, "first_failed": None, "next_attempt": None, "gave_up": False,
        })

    # -- delivering ----------------------------------------------------------------------

    def deliver(self):
        """Try every email that is due. Returns True if the queue changed."""
        now = self.club.now()
        cfg = self.club.config
        queue = self.club.data["mail_queue"]
        changed = False
        for mail in list(queue):
            if mail["gave_up"]:
                continue
            if mail["next_attempt"] and now.timestamp() < mail["next_attempt"]:
                continue
            changed = True
            mail["attempts"] += 1
            try:
                self.sender.send(mail)
                queue.remove(mail)
            except Exception as exc:
                log.error("email %s to %s failed: %s", mail["id"], mail["to"], exc)
                mail["status"] = "failed"
                mail["error"] = str(exc)
                mail["first_failed"] = mail["first_failed"] or now.timestamp()
                if now.timestamp() - mail["first_failed"] >= timedelta(days=cfg.mail_retry_days).total_seconds():
                    mail["gave_up"] = True
                mail["next_attempt"] = now.timestamp() + cfg.mail_retry_minutes * 60
        return changed

    def failures(self):
        return [{k: m[k] for k in ("id", "kind", "to", "subject", "body", "error", "attempts", "gave_up")}
                for m in self.club.data["mail_queue"] if m["status"] == "failed"]
