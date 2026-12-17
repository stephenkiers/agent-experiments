"""Start the walking club trips service.

    PORT=8080 DATA_DIR=./data ORGANISER_EMAIL=organiser@example.org python3 server.py
"""

import logging
import os
import sys
import threading
import time

from clubtrips.club import Club
from clubtrips.config import load_config
from clubtrips.http_api import make_server
from clubtrips.storage import Outbox, StateStore
from clubtrips.timeutil import Clock

log = logging.getLogger("clubtrips")

TICK_SECONDS = 0.5  # timed mail must go out within 2 seconds of its time


def run_scheduler(club, stop):
    while not stop.is_set():
        try:
            club.tick()
        except Exception:  # noqa: BLE001 - one bad tick must not stop reminders for good
            log.exception("Scheduled work failed")
        stop.wait(TICK_SECONDS)


def main():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    port = int(os.environ.get("PORT", "8080"))
    data_dir = os.path.abspath(os.environ.get("DATA_DIR", "data"))
    organiser_email = os.environ.get("ORGANISER_EMAIL", "").strip() or None
    os.makedirs(data_dir, exist_ok=True)

    config = load_config(data_dir, organiser_email)
    club = Club(config, StateStore(data_dir), Outbox(data_dir), Clock(data_dir), organiser_email)

    stop = threading.Event()
    threading.Thread(target=run_scheduler, args=(club, stop), daemon=True,
                     name="scheduler").start()

    server = make_server(club, "127.0.0.1", port)
    log.info("Listening on http://127.0.0.1:%d, data in %s", port, data_dir)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
