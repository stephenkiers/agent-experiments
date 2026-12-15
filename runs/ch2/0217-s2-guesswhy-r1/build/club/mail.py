"""Outgoing mail: queued with the change that caused it, then handed to a sender.

A sender is any callable taking one message dict (to, subject, body, kind, reply_to) and
raising if it cannot send. Choose one with the MAIL_SENDER setting:
  outbox (default)      one JSON file per mail in DATA_DIR/outbox/
  package.module:name   `name(data_dir)` must return a sender callable
A mail that cannot be sent stays queued, is retried, and is listed at GET /mail/failures.
"""
import importlib
import json
import logging
import os
import time
import uuid
from datetime import timedelta

from . import templates
from .timeutil import format_time, parse_time

log = logging.getLogger("club.mail")


def outbox_sender(data_dir):
    folder = os.path.join(data_dir, "outbox")
    os.makedirs(folder, exist_ok=True)

    def send(message):
        name = f"{time.time_ns()}-{uuid.uuid4().hex[:8]}.json"
        tmp = os.path.join(folder, "." + name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(message, handle, indent=2)
        os.replace(tmp, os.path.join(folder, name))
    return send


def load_sender(spec, data_dir):
    if spec in (None, "", "outbox"):
        return outbox_sender(data_dir)
    module_name, _, factory = spec.partition(":")
    if not factory:
        raise ValueError(f"MAIL_SENDER must be 'outbox' or 'module:function', got {spec!r}")
    return getattr(importlib.import_module(module_name), factory)(data_dir)


def enqueue(ctx, to, kind, variables, reply_to=None):
    """Write a mail into the queue (it is sent after the current change is saved)."""
    subject, body = templates.render(ctx.templates_dir, kind, variables)
    state = ctx.state
    mail_id = state["counters"]["mail"]
    state["counters"]["mail"] = mail_id + 1
    now = format_time(ctx.now())
    state["mail_queue"].append({
        "id": mail_id, "to": to, "subject": subject, "body": body, "kind": kind,
        "reply_to": list(reply_to or []), "created": now, "attempts": 0,
        "next_try": now, "gave_up": False, "last_error": None,
    })


def _message(item):
    message = {"to": item["to"], "subject": item["subject"], "body": item["body"],
               "kind": item["kind"]}
    if item["reply_to"]:
        message["reply_to"] = item["reply_to"]
    return message


def deliver_due(ctx):
    """Try every queued mail that is due. Sent mail leaves the queue; failures are retried."""
    config = ctx.config
    for item in list(ctx.state["mail_queue"]):
        now = ctx.now()
        if item["gave_up"] or parse_time(item["next_try"]) > now:
            continue
        try:
            ctx.sender(_message(item))
        except Exception as exc:  # any sender failure must leave the action intact
            item["attempts"] += 1
            item["last_error"] = f"{type(exc).__name__}: {exc}"
            log.warning("mail %s to %s failed (attempt %s): %s",
                        item["id"], item["to"], item["attempts"], item["last_error"])
            if now - parse_time(item["created"]) >= timedelta(hours=config.mail_give_up_hours):
                item["gave_up"] = True
            else:
                item["next_try"] = format_time(now + timedelta(minutes=config.mail_retry_minutes))
        else:
            ctx.state["mail_queue"].remove(item)
        ctx.store.commit()


def failures(ctx):
    return [{"id": m["id"], "to": m["to"], "subject": m["subject"], "kind": m["kind"],
             "created": m["created"], "attempts": m["attempts"], "last_error": m["last_error"],
             "gave_up": m["gave_up"], "next_try": None if m["gave_up"] else m["next_try"]}
            for m in ctx.state["mail_queue"] if m["attempts"] > 0]
