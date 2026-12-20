#!/usr/bin/env python3
"""Start the walking club's trip service. See README.md."""
import http.server
import os
import signal
import sys

from club.app import App
from club.http import make_handler


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
        app = App(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
        server = Server(("127.0.0.1", port), make_handler(app))
    except KeyError as e:
        sys.exit(f"Cannot start: the environment variable {e.args[0]} is not set.")
    except Exception as e:
        sys.exit(f"Cannot start: {e}")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    app.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop()
        server.server_close()


if __name__ == "__main__":
    main()
