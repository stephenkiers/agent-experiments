"""Outgoing mail: templates, a persistent queue with retries, and swappable senders.

Mails are put on a queue inside the same transaction as the change that caused
them, then delivered. A sender is anything with send(message); message is a dict
with to, subject, body, kind, reply_to and created_at. A sender that raises has
failed; the mail is retried and appears in failures().
"""

import importlib
import json
import logging
import os
import re
import time
import uuid
from datetime import timedelta
from pathlib import Path

from .clock import format_time, parse_time
from .default_templates import DEFAULT_TEMPLATES

log = logging.getLogger("club")
FIELD = re.compile(r"\{(\w+)\}")


class FileSender:
    """The default sender: one JSON file per mail in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.outbox = data_dir / "outbox"
        self.scratch = data_dir / "tmp"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.scratch.mkdir(parents=True, exist_ok=True)

    def send(self, message):
        name = f"{time.time_ns()}-{uuid.uuid4().hex[:6]}-{message['kind']}.json"
        temp = self.scratch / name
        temp.write_text(json.dumps(message, indent=2))
        os.replace(temp, self.outbox / name)


def load_sender(data_dir, module_name):
    if not module_name:
        return FileSender(data_dir)
    module = importlib.import_module(module_name)
    if not callable(getattr(module, "send", None)):
        raise ImportError(f"MAIL_SENDER module {module_name!r} has no send(message)")
    return module


def _parse_template(text):
    first, _, rest = text.partition("\n")
    if not first.startswith("Subject:"):
        raise ValueError("first line must start with 'Subject:'")
    subject = first[len("Subject:"):].strip()
    if not subject:
        raise ValueError("the subject is empty")
    body = rest[1:] if rest.startswith("\n") else rest
    return subject, body


def _fill(text, fields):
    def replace(match):
        return str(fields[match.group(1)])  # KeyError: a field we don't have
    return FIELD.sub(replace, text)


class Mailer:
    def __init__(self, sender, templates_dir, clock, config, store):
        self.sender = sender
        self.templates_dir = Path(templates_dir)
        self.clock = clock
        self.config = config
        self.store = store

    def render(self, kind, fields):
        """Subject and body for a mail. A broken template falls back to the built-in wording."""
        try:
            template = _parse_template((self.templates_dir / f"{kind}.txt").read_text())
            return _fill(template[0], fields), _fill(template[1], fields)
        except (OSError, ValueError, KeyError) as problem:
            log.warning("template %s.txt is unusable (%r); using built-in wording", kind, problem)
        subject, body = DEFAULT_TEMPLATES[kind]
        return _fill(subject, fields), _fill(body, fields)

    def queue(self, kind, to, fields, reply_to):
        subject, body = self.render(kind, fields)
        message = {
            "to": to,
            "subject": subject,
            "body": body,
            "kind": kind,
            "reply_to": list(reply_to),
            "created_at": format_time(self.clock.now()),
        }
        self.store.data["mail_queue"].append({
            "message": message, "attempts": 0, "first_failed_at": None,
            "last_error": None, "next_attempt_at": message["created_at"], "abandoned": False,
        })

    def deliver_due(self):
        """Try every queued mail that is due. Returns True if the queue changed."""
        now = self.clock.now()
        queue = self.store.data["mail_queue"]
        changed = False
        for entry in list(queue):
            if entry["abandoned"] or parse_time(entry["next_attempt_at"]) > now:
                continue
            changed = True
            try:
                self.sender.send(entry["message"])
            except Exception as problem:  # any sender failure means "try again later"
                self._record_failure(entry, now, problem)
            else:
                queue.remove(entry)
        return changed

    def _record_failure(self, entry, now, problem):
        entry["attempts"] += 1
        entry["last_error"] = str(problem) or type(problem).__name__
        entry["first_failed_at"] = entry["first_failed_at"] or format_time(now)
        give_up = parse_time(entry["first_failed_at"]) + timedelta(days=self.config.mail_retry_days)
        if now >= give_up:
            entry["abandoned"] = True
        else:
            entry["next_attempt_at"] = format_time(now + timedelta(minutes=self.config.mail_retry_minutes))
        log.error("mail %s to %s failed: %s", entry["message"]["kind"], entry["message"]["to"], problem)

    def failures(self):
        return [
            {
                "to": entry["message"]["to"], "subject": entry["message"]["subject"],
                "kind": entry["message"]["kind"], "first_failed_at": entry["first_failed_at"],
                "attempts": entry["attempts"], "last_error": entry["last_error"],
            }
            for entry in self.store.data["mail_queue"] if entry["attempts"] > 0
        ]
