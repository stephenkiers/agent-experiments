"""Start the walking club service.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=chair@example.org python3 server.py

Environment:
    PORT             port to listen on (127.0.0.1), default 8000
    DATA_DIR         where everything is saved, default ./data
    ORGANISER_EMAIL  the club's first organiser
    LOGIN_URL        base of login links, default https://club.example/login
"""

import logging
import os
import signal
import sys
import threading

from walkclub.clock import Clock
from walkclub.http_api import make_server
from walkclub.mail import Outbox
from walkclub.service import Club
from walkclub.store import Store

TICK_SECONDS = 0.5  # how often timed work (reminders) is checked

log = logging.getLogger("walkclub")


def run_timed_work(club, stop):
    while not stop.wait(TICK_SECONDS):
        try:
            club.run_due_work()
        except Exception:
            log.exception("timed work failed; will retry")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.path.abspath(os.environ.get("DATA_DIR", "data"))
    os.makedirs(data_dir, exist_ok=True)

    club = Club(
        store=Store(data_dir),
        outbox=Outbox(data_dir),
        clock=Clock(data_dir),
        login_url=os.environ.get("LOGIN_URL", "https://club.example/login"),
    )
    club.ensure_organiser(os.environ.get("ORGANISER_EMAIL", ""))

    stop = threading.Event()
    threading.Thread(target=run_timed_work, args=(club, stop), daemon=True).start()

    server = make_server("127.0.0.1", port, club)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    log.info("listening on 127.0.0.1:%d, data in %s", port, data_dir)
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
