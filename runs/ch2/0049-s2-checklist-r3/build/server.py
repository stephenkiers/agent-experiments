#!/usr/bin/env python3
"""Start the club trips service. See README.md."""
import os
import sys

from club.app import App
from club.config import ConfigError
from club.web import make_server


def main():
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(name)]
    if missing:
        sys.exit("Please set the environment variable(s): " + ", ".join(missing))
    try:
        app = App(os.environ["DATA_DIR"], os.environ["ORGANISER_EMAIL"])
    except ConfigError as error:
        sys.exit(f"config.json: {error}")
    server = make_server(app, int(os.environ["PORT"]))
    app.start_timer()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()


if __name__ == "__main__":
    main()
