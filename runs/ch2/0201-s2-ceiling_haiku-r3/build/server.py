"""Start the walking club's back end: `python3 server.py`.

Settings come from environment variables (PORT, DATA_DIR, ORGANISER_EMAIL, AUTH, MAIL_SENDER,
IMPORT_FILE) and from DATA_DIR/config.json. See README.md. Standard library only.
"""

import os
import sys
import threading
import time
import traceback

from walkclub.app import build_club, read_settings
from walkclub.errors import StartupError
from walkclub.web import make_server

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TICK_SECONDS = 0.5  # timed work (reminders, alerts, expiry) runs within this of coming due


def _start_timed_work(club):
    def run():
        while True:
            try:
                club.tick()
            except Exception:
                traceback.print_exc()
            time.sleep(TICK_SECONDS)

    threading.Thread(target=run, name="timed-work", daemon=True).start()


def main():
    try:
        settings = read_settings(os.environ, BASE_DIR)
        club, warnings = build_club(settings, BASE_DIR)
    except StartupError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)

    try:
        server = make_server(settings.port, club, settings.auth_mode)
    except OSError as error:
        print(f"error: the server cannot listen on port {settings.port}: {error.strerror}.", file=sys.stderr)
        return 1

    _start_timed_work(club)
    print(f"Listening on 127.0.0.1:{settings.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
