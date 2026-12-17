"""Start the club's sign-up service: python3 server.py  (see README.md)."""
import logging
import os
import signal
import sys

from club import api, scheduler, settings, startup
from club.app import App


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        app = App(settings.load(os.environ))
        startup.prepare(app)
    except settings.BadSetting as problem:
        sys.exit(f"Not starting: {problem}")
    server = api.Server(app)
    scheduler.start(app)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("Listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
