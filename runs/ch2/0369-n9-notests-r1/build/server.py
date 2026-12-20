#!/usr/bin/env python3
"""Starts the trip sign-up service. See README.md."""
import logging
import os
import sys
import threading
import time

from club import mail, members, places, web
from club.clock import Clock
from club.config import Config, ConfigError
from club.context import ContextFactory
from club.db import Database
from club.errors import Refused

TICK_SECONDS = 0.25


def keep_time(contexts, mailer):
    """Do whatever the clock has made due: reminders, lapsed offers, retries."""
    while True:
        try:
            with contexts() as ctx:
                places.settle(ctx)
            mailer.wake()
        except Exception:
            logging.exception("timed work failed")
        time.sleep(TICK_SECONDS)


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.path.abspath(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR (a folder) before starting.")
    os.environ["DATA_DIR"] = data_dir
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(os.path.join(data_dir, "errors.log"), encoding="utf-8"),
                  logging.StreamHandler()])

    config = Config(data_dir)
    try:
        config.load()
    except ConfigError as error:
        logging.error("not starting, config.json is wrong: %s", error)
        sys.exit(1)
    sender_name = os.environ.get("MAIL_SENDER")
    try:
        send = mail.load_sender(sender_name)
    except Exception as error:
        logging.error("not starting, MAIL_SENDER can't be used: %s", error)
        sys.exit(1)

    contexts = ContextFactory(Database(data_dir), Clock(data_dir), config)
    try:
        with contexts() as ctx:
            members.ensure_first_organiser(ctx, os.environ.get("ORGANISER_EMAIL"))
    except Refused as error:
        logging.error("not starting: %s", error.message)
        sys.exit(1)

    mailer = mail.Mailer(contexts, send)
    server = web.Server(("127.0.0.1", port), contexts, mailer,
                        wait_for_login_mail=not sender_name)
    mailer.start()
    threading.Thread(target=keep_time, args=(contexts, mailer), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
