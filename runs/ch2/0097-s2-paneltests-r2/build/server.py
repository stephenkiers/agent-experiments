"""Start the walking club service:  PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@... python3 server.py"""
import os
import signal
import sys
import threading
from http.server import ThreadingHTTPServer

from club.api import make_handler
from club.app import App
from club.config import ConfigError


def main():
    try:
        port = int(os.environ.get("PORT", ""))
    except ValueError:
        sys.exit("Set PORT to the port number to listen on")
    try:
        app = App(os.environ)
    except ConfigError as error:
        sys.exit(f"Cannot start: {error}")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    except (OSError, OverflowError) as error:
        sys.exit(f"Cannot listen on port {port}: {error}")
    signal.signal(signal.SIGTERM,
                  lambda *_: threading.Thread(target=server.shutdown).start())
    app.start()
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.stop()


if __name__ == "__main__":
    main()
