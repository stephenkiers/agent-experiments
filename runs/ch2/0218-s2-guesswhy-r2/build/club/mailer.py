"""Outgoing mail: templates, a persistent queue, retries, and swappable senders.

Mail is queued inside the same transaction as the action that caused it, so an action is never
lost because mail is down. Delivery is then attempted; failures are retried (see config) and stay
visible in `failures()`.

Swapping the sender: set MAIL_SENDER to "outbox" (default, JSON files in DATA_DIR/outbox) or to
"package.module:function". The function receives one dict (id, to, subject, body, kind, reply_to,
created_at) and must raise an exception if the mail could not be sent.
"""
import importlib
import os
import re
from datetime import timedelta

from .clock import format_time, parse_time
from .store import write_json_atomic

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

# Fallback wording, used only when templates/<kind>.txt is missing or broken.
BUILTIN = {
    "login": "Your club login link\n\nHello {name},\n\nLog in here: {link}\n",
    "signup": "You are going on {title}\n\nHello {name}, you have a place on {title} ({time}). {actor_note}\n",
    "waiting": "You are on the waiting list for {title}\n\nHello {name}, you are number {position} "
    "on the waiting list for {title} ({time}). {actor_note}\n",
    "promoted": "You have a place on {title}\n\nHello {name}, you now have a place on {title} ({time}).\n",
    "dropout": "You have dropped out of {title}\n\nHello {name}, you are no longer on {title} ({time}).\n",
    "guest_removed": "Your guest is off {title}\n\nHello {name}, your guest is no longer booked on "
    "{title} ({time}). {actor_note}\n",
    "removed_by_organiser": "You have been taken off {title}\n\nHello {name}, {by} took you off {title} "
    "({time}) on {when}.\n",
    "changed": "{title} has changed\n\nHello {name}, {title} has changed: {changes}\n"
    "It now starts {time}.\n",
    "cancelled": "{title} is cancelled\n\nHello {name}, {title} ({time}) has been cancelled.\n",
    "late_place": "A place is free on {title}\n\nHello {name}, a place has come free on {title} ({time}). "
    "The first person to accept gets it.\n",
    "reminder": "Reminder: {title}\n\nHello {name}, {title} starts {time}. To drop out, log in "
    "and drop out, or contact an organiser.\n",
    "contact_notice": "News on {title}\n\nHello {name}, {message} ({title}, {time}).\n",
}


def make_sender(spec, data_dir):
    if spec in ("", "outbox"):
        outbox = os.path.join(data_dir, "outbox")
        os.makedirs(outbox, exist_ok=True)

        def write_to_outbox(message):
            name = "%08d-%s.json" % (message["id"], message["kind"])
            write_json_atomic(os.path.join(outbox, name), {
                "to": message["to"], "subject": message["subject"], "body": message["body"],
                "kind": message["kind"], "reply_to": message["reply_to"],
                "created_at": message["created_at"],
            })

        return write_to_outbox
    module_name, _, function_name = spec.partition(":")
    return getattr(importlib.import_module(module_name), function_name)


class Mailer:
    def __init__(self, ctx, sender):
        self._ctx = ctx
        self._sender = sender

    # -- composing ---------------------------------------------------------------------------

    def render(self, kind, variables):
        """Return (subject, body) from templates/<kind>.txt, falling back to built-in wording."""
        path = os.path.join(TEMPLATE_DIR, kind + ".txt")
        try:
            with open(path, encoding="utf-8") as handle:
                return self._fill(handle.read(), variables)
        except (OSError, KeyError, ValueError) as error:
            self._ctx.log("template %s is unusable (%r); using built-in wording" % (kind, error))
        return self._fill(BUILTIN.get(kind, "Club news\n\n{name}\n"), variables)

    @staticmethod
    def _fill(text, variables):
        def substitute(match):
            return str(variables[match.group(1)])  # KeyError => unknown placeholder

        subject, separator, body = text.partition("\n")
        if not subject.strip():
            raise ValueError("first line must be the subject")
        body = body.lstrip("\n") if separator else ""
        pattern = re.compile(r"\{(\w+)\}")
        return pattern.sub(substitute, subject).strip(), pattern.sub(substitute, body)

    def queue(self, kind, member, trip=None, **extra):
        """Queue a mail to a member (a member dict). Must be called inside a transaction."""
        self.queue_to(kind, member["email"], member["name"], trip, **extra)

    def queue_to(self, kind, address, name, trip=None, **extra):
        ctx = self._ctx
        variables = {"name": name, "title": "", "time": "", "actor_note": "", "position": ""}
        if trip is not None:
            variables.update(title=trip["title"], time=ctx.local_time_text(trip["starts_at"]))
            reply_to = ctx.trip_reply_to(trip)
        else:
            reply_to = [ctx.config.get("club_contact")]
        variables.update(extra)
        subject, body = self.render(kind, variables)
        state = ctx.store.data
        mail_id = ctx.store.next_id("mail")
        state["mail"][str(mail_id)] = {
            "id": mail_id, "to": address, "subject": subject, "body": body, "kind": kind,
            "reply_to": reply_to, "created_at": format_time(ctx.clock.now()),
            "attempts": 0, "next_try": format_time(ctx.clock.now()), "last_error": None,
            "gave_up": False,
        }

    # -- delivering --------------------------------------------------------------------------

    def _due(self):
        now = self._ctx.clock.now()
        return [m for m in self._ctx.store.data["mail"].values()
                if not m["gave_up"] and parse_time(m["next_try"]) <= now]

    def has_due(self):
        return bool(self._due())

    def deliver_due(self):
        """Try every mail that is due. Call inside a transaction."""
        ctx = self._ctx
        now = ctx.clock.now()
        for message in self._due():
            try:
                self._sender(message)
            except Exception as error:  # a sender may fail in any way; the mail is kept
                message["attempts"] += 1
                message["last_error"] = str(error)
                retry = timedelta(minutes=ctx.config.get("mail_retry_minutes"))
                message["next_try"] = format_time(now + retry)
                give_up = timedelta(days=ctx.config.get("mail_give_up_days"))
                if now - parse_time(message["created_at"]) >= give_up:
                    message["gave_up"] = True
                ctx.log("mail %s to %s failed: %s" % (message["id"], message["to"], error))
            else:
                del ctx.store.data["mail"][str(message["id"])]

    def failures(self):
        return [{"id": m["id"], "to": m["to"], "subject": m["subject"], "kind": m["kind"],
                 "created_at": m["created_at"], "attempts": m["attempts"],
                 "last_error": m["last_error"], "gave_up": m["gave_up"]}
                for m in self._ctx.store.data["mail"].values() if m["attempts"] > 0]
