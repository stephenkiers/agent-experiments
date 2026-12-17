"""Start the walking club service.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=chair@example.org python3 server.py

See README.md for the API and the club's rules.
"""

import os
import sys
import threading

from club.api import make_server
from club.clock import Clock
from club.config import load_config
from club.outbox import Outbox
from club.service import Club
from club.store import open_database

TICK_SECONDS = 0.5


def run_timed_work_forever(club, stop=None):
    """Send reminders and alerts on time, without waiting for a request."""
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            club.run_timed_work()
        except Exception as e:  # keep going; the next tick will retry
            print(f"timed work failed: {e!r}", file=sys.stderr)
        stop.wait(TICK_SECONDS)


def build_club(data_dir, organiser_email):
    os.makedirs(data_dir, exist_ok=True)
    config = load_config(os.path.dirname(os.path.abspath(__file__)), data_dir, organiser_email)
    club = Club(open_database(data_dir), config, Clock(data_dir), Outbox(data_dir))
    club.ensure_first_organiser(organiser_email)
    return club


def main():
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.path.abspath(os.environ.get("DATA_DIR", "data"))
    organiser_email = os.environ.get("ORGANISER_EMAIL")
    club = build_club(data_dir, organiser_email)

    threading.Thread(target=run_timed_work_forever, args=(club,), daemon=True).start()
    server = make_server(club, port)
    print(f"Walking club service on http://127.0.0.1:{port} (data in {data_dir})", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
