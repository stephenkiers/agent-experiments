"""Start the trip sign-up service:  python3 server.py

See README.md for the settings (PORT, DATA_DIR, ORGANISER_EMAIL and others).
"""

import logging
import os
import signal
import sys

from club.api import Server
from club.app import App
from club.errors import StartupError


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        try:
            port = int(os.environ.get("PORT", ""))
            if not 0 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise StartupError("Set PORT to the port number to listen on.")
        app = App(os.environ, os.path.dirname(os.path.abspath(__file__)))
        try:
            server = Server(port, app)
        except OSError as error:
            raise StartupError(f"Cannot listen on port {port}: {error}")
    except StartupError as error:
        print("Cannot start: " + " ".join(str(error).split()), file=sys.stderr)
        return 1

    app.tick()  # catch up on anything that fell due while we were stopped
    app.start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("Listening on http://127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
