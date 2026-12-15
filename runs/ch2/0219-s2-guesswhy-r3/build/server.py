#!/usr/bin/env python3
"""Start the walking-club service. Settings come from the environment: see README.md."""
import logging
import os
import sys

from club.core import Club
from club.http import make_server, start_scheduler
from club.members import create_first_organiser

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    data_dir = os.environ.get("DATA_DIR")
    if not data_dir:
        sys.exit("DATA_DIR must be set.")
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(os.path.join(data_dir, "error.log")), logging.StreamHandler()])

    organiser = os.environ.get("ORGANISER_EMAIL", "")
    club = Club(data_dir, organiser, os.path.join(HERE, "templates"), os.environ.get("MAIL_SENDER"))
    with club.lock:
        create_first_organiser(club, organiser)
        club.mark()
        club.commit()  # also delivers any email left over from before a restart
    start_scheduler(club)
    server = make_server(club, int(os.environ.get("PORT", "8000")))
    logging.info("listening on 127.0.0.1:%s", server.server_address[1])
    server.serve_forever()


if __name__ == "__main__":
    main()
