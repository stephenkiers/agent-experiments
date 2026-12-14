#!/usr/bin/env python3
"""Starts the claims service. See README.md."""

import logging
import os
import sys

from garden.app import App
from garden.errors import Refusal
from garden.web import Server

HERE = os.path.dirname(os.path.abspath(__file__))


def setting(name):
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Cannot start: please set the {name} environment variable.")
    return value


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
    treasurer_email = setting("TREASURER_EMAIL")
    port, data_dir = setting("PORT"), setting("DATA_DIR")
    if not port.isdigit():
        sys.exit("Cannot start: PORT must be a number.")
    try:
        app = App(data_dir, treasurer_email,
                  categories_file=os.path.join(HERE, "categories.txt"),
                  mail_command=os.environ.get("MAIL_COMMAND", "").strip() or None)
    except Refusal:
        sys.exit("Cannot start: TREASURER_EMAIL is not an email address.")
    try:
        server = Server(int(port), app)
    except (OSError, OverflowError) as error:
        sys.exit(f"Cannot start: unable to listen on port {port} ({error}).")
    app.start_background_work()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
