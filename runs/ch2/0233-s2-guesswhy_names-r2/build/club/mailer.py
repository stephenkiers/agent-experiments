"""Outgoing mail: templates, a persistent queue, retries and a swappable sender.

The sender is a function taking one dict {to, subject, body, kind, reply_to}. By default it
writes a JSON file into DATA_DIR/outbox/. Set MAIL_SENDER to the name of a Python module with a
`send(message)` function to use something else.
"""

import importlib
import json
import logging
import os
import re
import time
import uuid

from .timeutil import to_iso

log = logging.getLogger("club")

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


class FileSender:
    """Writes each message as its own file, atomically, in the outbox folder."""

    def __init__(self, data_dir):
        self.outbox = os.path.join(data_dir, "outbox")
        self.scratch = os.path.join(data_dir, "outbox-tmp")
        os.makedirs(self.outbox, exist_ok=True)
        os.makedirs(self.scratch, exist_ok=True)

    def send(self, message):
        name = "%019d-%s.json" % (time.time_ns(), uuid.uuid4().hex[:8])
        tmp = os.path.join(self.scratch, name)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(message, f, indent=2)
        os.replace(tmp, os.path.join(self.outbox, name))


def load_sender(data_dir, module_name):
    """The send function to use. Raises RuntimeError with a clear message if unusable."""
    if not module_name:
        return FileSender(data_dir).send
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:
        raise RuntimeError("MAIL_SENDER is set to '%s' but that module cannot be imported: %s." % (module_name, exc))
    if not callable(getattr(module, "send", None)):
        raise RuntimeError("MAIL_SENDER module '%s' has no send(message) function." % module_name)
    return module.send


FALLBACK = "Message from the walking club\n{changes}\n{trip_title} {trip_start}"


class Mailer:
    def __init__(self, ctx, sender):
        self.ctx = ctx
        self.sender = sender

    # ---- composing ----------------------------------------------------
    def render(self, kind, fields):
        path = os.path.join(TEMPLATE_DIR, kind + ".txt")
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except OSError:
            log.error("Mail template %s is missing; using a plain fallback.", path)
            text = FALLBACK
        text = PLACEHOLDER.sub(lambda m: str(fields.get(m.group(1), "")), text)
        subject, _, body = text.partition("\n")
        return subject.strip(), body.strip("\n")

    def reply_to(self, trip):
        ctx = self.ctx
        if trip:
            addresses = []
            for mid in trip["contacts"]:
                m = ctx.member(mid)
                if m and m["active"] and m["email"] not in addresses:
                    addresses.append(m["email"])
            if addresses:
                return addresses
        return [ctx.cfg["club_contact"]]

    def send(self, kind, member, trip=None, **extra):
        """Queue one mail to `member` (a member record) using templates/<kind>.txt."""
        ctx = self.ctx
        fields = {
            "member_name": member["name"],
            "trip_title": trip["title"] if trip else "",
            "trip_start": self.trip_start(trip) if trip else "",
            "guest_name": "", "position": "", "reason": "", "changes": "", "link": "",
        }
        fields.update({k: v for k, v in extra.items() if v is not None})
        if fields.get("guest_name"):
            fields["guest_line"] = "Your guest: %s." % fields["guest_name"]
        if fields.get("reason"):
            fields["reason_line"] = "Reason: %s" % fields["reason"]
        subject, body = self.render(kind, fields)
        message = {
            "to": member["email"],
            "subject": subject,
            "body": body,
            "kind": kind,
            "reply_to": self.reply_to(trip),
        }
        ctx.state["queue"].append({"message": message, "attempts": 0, "next_at": 0})

    def trip_start(self, trip):
        from .timeutil import parse_time
        return self.ctx.local_text(parse_time(trip["starts_at"]))

    # ---- delivering ---------------------------------------------------
    def deliver_due(self):
        ctx = self.ctx
        st = ctx.state
        stamp = ctx.now.timestamp()
        retries = ctx.cfg["mail_retries"]
        gap = ctx.cfg["mail_retry_minutes"] * 60
        remaining = []
        for item in st["queue"]:
            if item["next_at"] > stamp:
                remaining.append(item)
                continue
            try:
                self.sender(dict(item["message"]))
            except Exception as exc:
                item["attempts"] += 1
                log.error("Sending mail to %s failed (attempt %d): %s", item["message"]["to"], item["attempts"], exc)
                if item["attempts"] > retries:
                    failed = dict(item["message"])
                    st["failures"].append({
                        "to": failed["to"], "subject": failed["subject"], "body": failed["body"],
                        "kind": failed["kind"], "failed_at": to_iso(ctx.now), "attempts": item["attempts"],
                    })
                else:
                    item["next_at"] = stamp + gap
                    remaining.append(item)
        st["queue"] = remaining
