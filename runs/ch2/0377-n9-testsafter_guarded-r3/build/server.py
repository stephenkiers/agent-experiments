"""Start the walking club trip service: `python3 server.py` (see README.md)."""
import os
import sys

from club.api import make_server
from club.app import App
from club.errors import StartupError


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR before starting.")
    try:
        app = App(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
    except StartupError as error:
        sys.exit(f"Not starting: {error}")
    server = make_server(app, port)
    app.start_background_work()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()


if __name__ == "__main__":
    main()
