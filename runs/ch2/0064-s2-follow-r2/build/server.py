"""Start the club trips service: PORT and DATA_DIR from the environment."""

import os
import sys

from club import web
from club.app import App


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
        organiser_email = os.environ["ORGANISER_EMAIL"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number), DATA_DIR and ORGANISER_EMAIL.")
    web.serve(App(data_dir, organiser_email), port)


if __name__ == "__main__":
    main()
