"""Outgoing mail: templates, a persistent queue, and swappable delivery.

Mail is queued inside the same save as the change that caused it, then
delivered. A mail that fails stays queued and is retried (see config). Each
queued mail has a fixed sequence number, so if the server dies between writing
the outbox file and saving, the retry rewrites the same file rather than
sending a second copy.

Delivery goes to the module named by the MAIL_SENDER environment variable
(it needs `send(message)`), or to JSON files in DATA_DIR/outbox/ if unset.
"""
import importlib
import json
import os
import re

from .clock import format_utc, local_text, parse_utc
import datetime as dt

_PLACEHOLDER = re.compile(r"\{(\w+)\}")


class TemplateError(Exception):
    pass


def load_templates(directory):
    """Each templates/<name>.txt: 'Subject: ...', a blank line, then the body."""
    templates = {}
    try:
        names = sorted(os.listdir(directory))
    except OSError as exc:
        raise TemplateError(f"Cannot read the templates folder {directory}: {exc}")
    for filename in names:
        if not filename.endswith(".txt"):
            continue
        with open(os.path.join(directory, filename), encoding="utf-8") as handle:
            text = handle.read()
        head, _, body = text.partition("\n")
        if not head.startswith("Subject:"):
            raise TemplateError(f"Template {filename} must start with 'Subject: ...'")
        templates[filename[:-4]] = (head[len("Subject:"):].strip(), body.lstrip("\n"))
    return templates


def fill(text, values):
    """Replace {placeholders}; unknown ones are left as written."""
    return _PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), m.group(0))), text)


def make_sender(name, outbox_dir):
    """Returns send(message, seq). A custom module only ever sees the message."""
    if name:
        module = importlib.import_module(name)
        if not callable(getattr(module, "send", None)):
            raise TemplateError(f"MAIL_SENDER module '{name}' has no send(message) function")
        return lambda message, seq: module.send(message)

    def write_file(message, seq):
        os.makedirs(outbox_dir, exist_ok=True)
        stamp = message["created_at"].replace("-", "").replace(":", "")
        final = os.path.join(outbox_dir, f"{stamp}-{seq:06d}.json")
        temp = final + ".tmp"   # not *.json, so readers never see half a file
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(message, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, final)
    return write_file


class Mailer:
    def __init__(self, ctx, templates, sender):
        self.ctx = ctx
        self.templates = templates
        self.sender = sender

    def queue(self, kind, to, template, values, reply_to=()):
        """Render `template` and add it to the queue. `kind` is what the mail is
        labelled in the outbox; several templates can share a kind."""
        ctx = self.ctx
        subject, body = self.templates[template]
        data = ctx.store.data
        data["mail_seq"] += 1
        message = {
            "to": to,
            "subject": fill(subject, values),
            "body": fill(body, values),
            "kind": kind,
            "reply_to": list(reply_to),
            "created_at": format_utc(ctx.now()),
        }
        data["mail_queue"].append({
            "seq": data["mail_seq"], "message": message, "attempts": 0,
            "first_failed_at": None, "last_attempt_at": None,
            "last_error": None, "gave_up": False,
        })

    def values(self, member=None, trip=None, link=""):
        cfg = self.ctx.config
        values = {"link": link, "claim_hours": cfg.claim_hours}
        if member:
            values["name"] = member["name"]
        if trip:
            values["title"] = trip["title"]
            values["starts_at"] = local_text(parse_utc(trip["starts_at"]), cfg.tz)
        return values

    def deliver(self):
        """Try new mail, and failed mail whose retry time has come."""
        cfg = self.ctx.config
        now = self.ctx.now()
        retry = dt.timedelta(minutes=cfg.mail_retry_minutes)
        give_up = dt.timedelta(days=cfg.mail_retry_days)
        remaining = []
        for entry in self.ctx.store.data["mail_queue"]:
            if entry["gave_up"]:
                remaining.append(entry)
                continue
            if entry["attempts"]:
                if now - parse_utc(entry["first_failed_at"]) >= give_up:
                    entry["gave_up"] = True
                    remaining.append(entry)
                    continue
                if now - parse_utc(entry["last_attempt_at"]) < retry:
                    remaining.append(entry)
                    continue
            try:
                self.sender(dict(entry["message"]), entry["seq"])
            except Exception as exc:  # any sender failure must not lose the action
                entry["attempts"] += 1
                entry["first_failed_at"] = entry["first_failed_at"] or format_utc(now)
                entry["last_attempt_at"] = format_utc(now)
                entry["last_error"] = f"{type(exc).__name__}: {exc}"
                remaining.append(entry)
        self.ctx.store.data["mail_queue"] = remaining

    def failures(self):
        return [{"to": e["message"]["to"], "subject": e["message"]["subject"],
                 "kind": e["message"]["kind"], "first_failed_at": e["first_failed_at"],
                 "attempts": e["attempts"], "last_error": e["last_error"],
                 "gave_up": e["gave_up"]}
                for e in self.ctx.store.data["mail_queue"] if e["attempts"]]
