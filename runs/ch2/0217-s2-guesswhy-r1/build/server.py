#!/usr/bin/env python3
"""Start the walking-club service. See README.md.

Environment: PORT, DATA_DIR, ORGANISER_EMAIL (all required); MAIL_SENDER (optional).
"""
import logging
import os
import sys

from club import api, mail, members, scheduler
from club.clock import Clock
from club.config import Config, ConfigError
from club.context import Context
from club.model import normalise_email
from club.store import Store

HERE = os.path.dirname(os.path.abspath(__file__))


def fail(message):
    sys.stderr.write(f"Cannot start: {message}\n")
    sys.exit(1)


def main():
    port_text = os.environ.get("PORT", "")
    data_dir = os.environ.get("DATA_DIR", "")
    organiser = normalise_email(os.environ.get("ORGANISER_EMAIL", ""))
    if not port_text.isdigit():
        fail("PORT must be set to a port number.")
    if not data_dir:
        fail("DATA_DIR must be set to the folder for the club's data.")
    if organiser is None:
        fail("ORGANISER_EMAIL must be set to the first organiser's email address, "
             "otherwise nobody could log in to manage the club.")

    os.makedirs(os.path.join(data_dir, "outbox"), exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(os.path.join(data_dir, "server.log"), encoding="utf-8"),
                  logging.StreamHandler()])
    try:
        config = Config.load(data_dir)
        sender = mail.load_sender(os.environ.get("MAIL_SENDER"), data_dir)
    except (ConfigError, ValueError, ImportError, AttributeError) as exc:
        fail(str(exc))

    ctx = Context(data_dir, config, Store(data_dir), Clock(data_dir), sender,
                  os.path.join(HERE, "templates"))
    with ctx.lock:
        members.ensure_first_organiser(ctx, organiser)
        ctx.store.commit()
    scheduler.tick(ctx)  # anything that fell due while the server was down
    scheduler.start(ctx)

    server = api.make_server(ctx, int(port_text))
    logging.getLogger("club").info("listening on 127.0.0.1:%s", port_text)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
