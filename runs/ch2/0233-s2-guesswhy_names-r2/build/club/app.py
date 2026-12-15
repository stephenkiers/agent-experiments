"""Builds the running application from its settings."""

import os

from .config import Config
from .context import Context
from .mailer import Mailer, load_sender
from .members import find_by_email
from .store import Store
from .timeutil import Clock


def build(data_dir, organiser_email, mail_sender=""):
    """Create the context. Raises ConfigError or RuntimeError with a clear message if misconfigured."""
    os.makedirs(data_dir, exist_ok=True)
    config = Config(data_dir, organiser_email)
    config.ensure_file()
    sender = load_sender(data_dir, mail_sender)
    ctx = Context(Store(data_dir), config, Clock(data_dir), lambda c: Mailer(c, sender))
    ensure_first_organiser(ctx, organiser_email)
    return ctx


def ensure_first_organiser(ctx, email):
    with ctx.transaction():
        if find_by_email(ctx, email):
            return
        mid = ctx.state["next_member"]
        ctx.state["next_member"] += 1
        member = {"id": mid, "name": "Club organiser", "email": email, "phone": "",
                  "organiser": True, "active": True}
        ctx.state["members"][str(mid)] = member
        ctx.record("member_added", None, member)
