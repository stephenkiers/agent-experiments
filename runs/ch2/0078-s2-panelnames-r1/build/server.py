"""Start the walking club service: PORT, DATA_DIR and ORGANISER_EMAIL come from the environment."""

import os
import sys

from club.app import Club, StartupError
from club.web import make_server


def main():
    try:
        port = int(os.environ["PORT"])
        club = Club.open(os.environ["DATA_DIR"], os.environ.get("MAIL_SENDER"))
        club.ensure_first_organiser(os.environ.get("ORGANISER_EMAIL"))
    except KeyError as missing:
        sys.exit(f"Cannot start: the environment variable {missing} is not set.")
    except (StartupError, ValueError) as problem:
        sys.exit(f"Cannot start: {problem}")

    server = make_server(club, port)
    club.start_background_work()
    print(f"Listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
