"""Start the walking club service. See README.md."""

import logging
import os
import sys
import threading
from http.server import ThreadingHTTPServer

from club.app import App
from club.http import Handler


class Server(ThreadingHTTPServer):
    request_queue_size = 64  # members may all sign up at once


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR before starting.")

    Handler.app = App(data_dir, os.environ.get("ORGANISER_EMAIL"))
    server = Server(("127.0.0.1", port), Handler)
    threading.Thread(
        target=Handler.app.run_timed_work, args=(threading.Event(),), daemon=True
    ).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
