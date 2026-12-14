"""Walking club trip bookings. Start with `python3 server.py` (see README.md)."""

import logging
import os
import sys

from club.app import App
from club.errors import StartupError
from club.web import make_server


def create_app(env):
    data_dir = env.get("DATA_DIR")
    if not data_dir:
        raise StartupError("Set DATA_DIR to the folder where the club's data is kept.")
    return App(data_dir, env.get("ORGANISER_EMAIL", ""), env.get("MAIL_SENDER") or "outbox")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        app = create_app(os.environ)
        try:
            port = int(os.environ["PORT"])
        except (KeyError, ValueError):
            raise StartupError("Set PORT to the port number to listen on.") from None
        httpd = make_server(app, port)
    except StartupError as problem:
        sys.exit(f"Not started: {problem}")
    app.start()
    logging.getLogger("club").info("Listening on 127.0.0.1:%s", port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        app.stop()


if __name__ == "__main__":
    main()
