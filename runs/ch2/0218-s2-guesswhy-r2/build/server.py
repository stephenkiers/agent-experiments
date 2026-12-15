"""Entry point: PORT, DATA_DIR, ORGANISER_EMAIL (and optionally MAIL_SENDER) come from the
environment. See README.md."""
import os
import sys

from club import api, members
from club.app import App


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
        organiser_email = os.environ["ORGANISER_EMAIL"].strip()
    except (KeyError, ValueError) as error:
        sys.exit("Set PORT (a number), DATA_DIR and ORGANISER_EMAIL. Problem: %r" % (error,))
    os.makedirs(data_dir, exist_ok=True)
    ctx = App(data_dir, organiser_email, os.environ.get("MAIL_SENDER", "outbox"))
    members.seed_first_organiser(ctx)
    api.serve(ctx, port)


if __name__ == "__main__":
    main()
