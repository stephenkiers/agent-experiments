"""Start the club's trips service: `python3 server.py`.

Environment:
  PORT             port to listen on, on 127.0.0.1 (default 8000)
  DATA_DIR         folder for everything the server saves (default ./data)
  ORGANISER_EMAIL  the first organiser's email; needed only the first time the server starts
  MAIL_SENDER      optional: a Python module with send(message); default writes to DATA_DIR/outbox/

Settings are read from DATA_DIR/config.json (see README.md).
"""

import logging
import os
import sys
import threading
import time
from http.server import ThreadingHTTPServer

from club.clock import Clock
from club.config import load_config
from club.errors import StartupError
from club.mail import load_sender
from club.service import Club
from club.web import make_handler
from club.wording import Wording

ROOT = os.path.dirname(os.path.abspath(__file__))
TICK_SECONDS = 0.5


def _port():
    text = os.environ.get("PORT", "8000")
    try:
        port = int(text)
    except ValueError:
        raise StartupError(f"PORT must be a number, not {text!r}")
    if not 0 <= port <= 65535:
        raise StartupError(f"PORT must be between 0 and 65535, not {port}")
    return port


def _setup_logging(data_dir):
    """Errors go to DATA_DIR/error.log and to the console."""
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.FileHandler(os.path.join(data_dir, "error.log"), encoding="utf-8")
    file_handler.setLevel(logging.WARNING)
    file_handler.setFormatter(formatter)
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(formatter)
    root = logging.getLogger("club")
    root.setLevel(logging.WARNING)
    root.addHandler(file_handler)
    root.addHandler(console)


def _timers(club):
    while True:
        time.sleep(TICK_SECONDS)
        try:
            club.tick()
        except Exception:
            logging.getLogger("club").exception("Timed work failed")


def main():
    data_dir = os.path.abspath(os.environ.get("DATA_DIR", "data"))
    os.makedirs(data_dir, exist_ok=True)
    _setup_logging(data_dir)
    try:
        port = _port()
        config = load_config(data_dir)
        sender = load_sender(os.environ.get("MAIL_SENDER"), os.path.join(data_dir, "outbox"))
        wording = Wording(os.path.join(ROOT, "templates"))
        wording.ensure_files()
        club = Club(data_dir, config, sender, wording, Clock(data_dir),
                    organiser_email=os.environ.get("ORGANISER_EMAIL"))
    except StartupError as exc:
        print(f"The server cannot start: {exc}", file=sys.stderr)
        sys.exit(1)

    threading.Thread(target=_timers, args=(club,), daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(club))
    print(f"Club trips service listening on http://127.0.0.1:{port} (data in {data_dir})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
